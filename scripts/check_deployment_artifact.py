#!/usr/bin/env python3
"""Scan a build artifact for credential-shaped values.

TeamOS deploys the landing as static files and ships the extension as an unpacked build, so the
artifact is what reaches a user. A filename convention is a hope; this is a control: it reads every
text file in the artifact and fails if anything looks like a real credential.

Patterns are matched on the value, not on a variable name, because a key inlined by a build step has
no variable name left to inspect. Placeholder lines are ignored.

Usage:
    python3 scripts/check_deployment_artifact.py landing/dist apps/extension/build/chrome-mv3-prod
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

TEXT_SUFFIXES = {".js", ".mjs", ".cjs", ".html", ".css", ".json", ".map", ".txt", ".svg", ".ts", ".tsx"}

PATTERNS = {
    "google api key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "openai key": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "github token": re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    "aws access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "supabase service key": re.compile(r"service_role"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    "private key block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "slack token": re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    "vercel oidc token": re.compile(r"VERCEL_OIDC_TOKEN"),
}

PLACEHOLDER = re.compile(
    r"your[_-]?(?:api[_-]?)?key|your[_-].*here|change[-_]?me|placeholder|example\.com|xxx+|"
    r"<[a-z_]+>|\$\{[A-Z_]+\}|process\.env",
    re.IGNORECASE,
)


def scan(root: Path) -> tuple[int, list[tuple[str, str, int]]]:
    scanned = 0
    hits: list[tuple[str, str, int]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        scanned += 1
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                line_start = text.rfind("\n", 0, match.start()) + 1
                line_end = text.find("\n", match.start())
                line = text[line_start : line_end if line_end != -1 else len(text)]
                if PLACEHOLDER.search(line):
                    continue
                hits.append((str(path.relative_to(root)), name, text.count("\n", 0, match.start()) + 1))
    return scanned, hits


def main(roots: list[str]) -> int:
    if not roots:
        print("usage: check_deployment_artifact.py <artifact-dir> [...]")
        return 2
    total_scanned = 0
    all_hits: list[tuple[str, str, int]] = []
    for root_name in roots:
        root = Path(root_name)
        if not root.exists():
            print(f"MISSING: {root_name} does not exist; build it first")
            return 2
        scanned, hits = scan(root)
        total_scanned += scanned
        all_hits.extend(hits)
        print(f"{root_name}: {scanned} text files scanned, {len(hits)} credential-shaped")

    if all_hits:
        print("\nFAIL: credential-shaped values in the artifact")
        for path, name, line in all_hits:
            print(f"  {path}:{line}  {name}")
        return 1

    print(f"\nPASS: {total_scanned} files scanned, no credential-shaped value in any artifact")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
