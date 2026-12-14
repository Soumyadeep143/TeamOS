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

# .pyc is here on purpose: CPython folds adjacent string literals at compile time, so a fixture built
# as "AI" + "za" leaves the source clean and the bytecode carrying the whole shape. A scan that skips
# bytecode would miss the one file most likely to hold a key.
TEXT_SUFFIXES = {
    ".js", ".mjs", ".cjs", ".html", ".css", ".json", ".map", ".txt", ".svg", ".ts", ".tsx",
    ".py", ".pyc",
}

PATTERNS = {
    "google api key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "openai key": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "anthropic key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    "github token": re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    "aws access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    # A bare `service_role` is a role name, and `VERCEL_OIDC_TOKEN` is a variable name; neither is a
    # credential. What matters is a name bound to a value, which is the shape a leaked env line takes.
    "supabase service key": re.compile(r"service_role[\"']?\s*[:=]\s*[\"']?[A-Za-z0-9_.\-]{20,}"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    "private key block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "slack token": re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    "vercel oidc token": re.compile(r"VERCEL_OIDC_TOKEN\s*=\s*\S{20,}"),
    "postgres uri with a password": re.compile(
        r"postgres(?:ql)?://[^\s\"'`]+:[^\s\"'`@]+@(?!localhost|127\.0\.0\.1|db:|postgres:)"
    ),
    "env-shaped assignment": re.compile(
        r"(?:[A-Z][A-Z0-9_]{2,})\s*[:=]\s*[\"']?[A-Za-z0-9_\-]{24,}[\"']?"
    ),
}

# Only a placeholder marker sitting immediately next to the match excuses it. The window is
# deliberately small: a wide window is how a real key gets swallowed because the line happens to
# mention "example" forty characters away. Twenty characters each side, and nothing more.
PLACEHOLDER = re.compile(
    r"your[_-]?(?:api[_-]?)?key|your[_-][a-z]*[_-]?here|change[-_]?me|placeholder|example\.com|xxx+|"
    r"<[a-z_]+>|\$\{[A-Z_]+\}|process\.env",
    re.IGNORECASE,
)
PLACEHOLDER_WINDOW = 20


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
                window_start = max(0, match.start() - PLACEHOLDER_WINDOW)
                window_end = min(len(text), match.end() + PLACEHOLDER_WINDOW)
                if PLACEHOLDER.search(text[window_start:window_end]):
                    continue
                hits.append((str(path.relative_to(root)), name, text.count("\n", 0, match.start()) + 1))
    return scanned, hits


# Framework prefixes only. A bare "PUBLIC_" was in this list and matched the name of this list, which
# is how a check starts reporting itself.
PUBLIC_PREFIXES = ("VITE_", "REACT_APP_", "NEXT_PUBLIC_", "PLASMO_PUBLIC_")
SOURCE_SUFFIXES = TEXT_SUFFIXES | {".md", ".yml", ".yaml"}


def public_variables(root: Path) -> dict[str, set[str]]:
    """Every build-time-public variable the source names, and every value an env file gives it.

    A public prefix is a promise to the bundler: inline this into client code. So the name is the
    whole risk surface. This lists the names, then reads the env files that supply them and reports
    whether any supplied value is credential-shaped.
    """
    names: dict[str, set[str]] = {}
    name_re = re.compile(r"\b((?:%s)[A-Z0-9_]+)\b" % "|".join(PUBLIC_PREFIXES))
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if any(part in {"node_modules", "dist", "build", ".git"} for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for match in name_re.finditer(text):
            names.setdefault(match.group(1), set()).add(str(path.relative_to(root)))

    values: dict[str, set[str]] = {}
    for env_file in sorted(root.rglob(".env*")):
        if any(part in {"node_modules", "dist", "build", ".git"} for part in env_file.parts):
            continue
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" not in line or line.strip().startswith("#"):
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            if key in names:
                values.setdefault(key, set()).add(val.strip())
    return names, values


def check_public_variables(root: Path) -> int:
    names, values = public_variables(root)
    if not names:
        print("public variables: none named in source (no VITE_, REACT_APP_, NEXT_PUBLIC_, PLASMO_PUBLIC_)")
        return 0
    bad = 0
    for name in sorted(names):
        supplied = values.get(name, set())
        verdict = "no value in any env file"
        for val in supplied:
            if not val:
                verdict = "empty in every env file"
            elif PLACEHOLDER.search(val):
                verdict = "placeholder value"
            elif any(p.search(val) for p in PATTERNS.values()):
                verdict = "CREDENTIAL-SHAPED VALUE"
                bad += 1
            else:
                verdict = "non-empty, not credential-shaped"
        print(f"  {name}: {verdict}  (named in {len(names[name])} files)")
    print(f"public variables: {len(names)} named, {bad} with a credential-shaped value")
    return 1 if bad else 0


def main(roots: list[str]) -> int:
    if roots and roots[0] == "--public-vars":
        return check_public_variables(Path(roots[1] if len(roots) > 1 else "."))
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
