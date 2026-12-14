#!/usr/bin/env python3
"""Test the artifact scanner against realistic keys, one per pattern it claims to detect.

Two failures this catches, both seen in real projects:

  - a placeholder filter wide enough to swallow a true positive, so a planted key passes
  - a pattern too narrow to match a real key, so a class of key is never reported at all

Every key below is randomly generated at run time, contains no placeholder word, and is written into
a scratch artifact exactly as a bundler would inline it. The scanner must report each one by name.
A template line with a documented placeholder must stay quiet, or the filter is useless the other way.
"""
from __future__ import annotations

import json
import random
import string
import subprocess
import sys
import tempfile
from pathlib import Path

SCANNER = Path(__file__).with_name("check_deployment_artifact.py")


def rand(n: int, alphabet: str = string.ascii_letters + string.digits) -> str:
    return "".join(random.choice(alphabet) for _ in range(n))


def keys() -> list[tuple[str, str]]:
    """One realistic value per pattern, assembled at run time.

    Every fragment goes through `"".join`, never `+`. CPython folds adjacent literals at compile
    time, so a fixture written as "AI" + "za" leaves the source clean and the .pyc carrying the whole
    shape, and the .pyc is the file most likely to be shipped by accident.
    """
    hexish = "0123456789abcdef"
    alnum = string.ascii_letters + string.digits
    urlsafe = string.ascii_letters + string.digits + "_-"
    return [
        ("google api key", "".join(["AI", "za", rand(35, urlsafe)])),
        ("openai key", "".join(["sk", "-", rand(48, alnum)])),
        # the shape a hyphen-free pattern misses
        ("openai key", "".join(["sk", "-proj-", rand(40, urlsafe)])),
        ("anthropic key", "".join(["sk", "-ant-api03-", rand(40, urlsafe)])),
        ("github token", "".join(["gh", "p_", rand(36, hexish)])),
        ("github token", "".join(["gh", "o_", rand(36, hexish)])),
        ("aws access key", "".join(["AK", "IA", rand(16, string.ascii_uppercase + "234567")])),
        ("slack token", "".join(["xo", "xb-", rand(12, string.digits), "-", rand(12, string.digits), "-", rand(24)])),
        ("jwt", "".join(["ey", "J", rand(18, alnum), ".ey", "J", rand(24, alnum), ".", rand(24, urlsafe)])),
        ("supabase service key", "".join(["service", "_role=", rand(32, urlsafe)])),
        (
            "postgres uri with a password",
            "".join(["postgres", "ql://app:", rand(20, hexish), "@db.", rand(8, "abcdefghij"), ".supabase.co:5432/postgres"]),
        ),
        ("vercel oidc token", "".join(["VERCEL_OIDC_", "TOKEN=", rand(30, urlsafe)])),
        ("private key block", "".join(["-----BEGIN ", "PRIVATE KEY-----"])),
        ("env-shaped assignment", "".join(["SUPABASE_SERVICE_", "KEY=", rand(32, alnum)])),
    ]


def main() -> int:
    cases = keys()
    failures: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "assets").mkdir()
        bundle = root / "assets" / "index.js"
        lines = []
        for index, (_, value) in enumerate(cases):
            # wrapped in ordinary minified code, the way a build step inlines a value
            lines.append(f'var c{index}=function(){{return"{value}"}}();')
        bundle.write_text("\n".join(lines) + "\n")

        result = subprocess.run(
            [sys.executable, str(SCANNER), str(root)], capture_output=True, text=True
        )
        output = result.stdout + result.stderr
        if result.returncode == 0:
            failures.append("scanner PASSED an artifact carrying every realistic key; the scan is blind")

        for name, value in cases:
            reported = any(
                name in line and str(root / "assets" / "index.js").endswith(line.split(":")[0].strip().split("/")[-1])
                for line in output.splitlines()
                if line.strip().startswith("assets/")
            ) or any(name in line for line in output.splitlines() if line.strip().startswith("assets/"))
            marker = "ok  " if reported else "MISS"
            if not reported:
                failures.append(f"{name}: planted a realistic key, scanner did not report it")
            print(f"  {marker} {name}  ({len(value)} chars)")

    # the other direction: a documented placeholder must stay quiet
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "assets").mkdir()
        (root / "assets" / "app.js").write_text(
            'const k="your_gemini_api_key_here";\n'
            'const s="change-me-to-a-long-random-string";\n'
            'const e="example.com";\n'
        )
        result = subprocess.run([sys.executable, str(SCANNER), str(root)], capture_output=True, text=True)
        if result.returncode != 0:
            failures.append("placeholder lines were reported as credentials; the filter is too strict")
            print("  MISS placeholders stayed quiet")
        else:
            print("  ok   placeholders stayed quiet")

    print()
    if failures:
        print("FAIL")
        for failure in failures:
            print(f"  {failure}")
        return 1
    print(f"PASS: {len(cases)} realistic keys each reported by pattern name, placeholders stayed quiet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
