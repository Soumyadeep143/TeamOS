"""Every third-party module the app imports must be a declared dependency.

This exists because a deployment died on `ModuleNotFoundError: No module named 'jwt'` while the whole
suite was green: pyjwt and cryptography were installed in the development environment by accident, so
nothing local ever noticed they were never declared. A suite proves the code works where the code was
written, which is not the same as working where it runs.

The test reads the imports rather than a hardcoded list, so a new import cannot slip past it.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
APP = BACKEND / "app"

# Import name to the distribution that provides it, only where the two differ.
DISTRIBUTION_NAMES = {
    "jwt": "pyjwt",
    "dotenv": "python-dotenv",
    "PIL": "pillow",
    "yaml": "pyyaml",
}

FIRST_PARTY = {"app"}


def imported_modules() -> set[str]:
    """Module-level imports only.

    An import inside a function is optional at runtime: `app/services/ai_engine_client.py` imports the
    browser-use agent stack lazily, and a base install without that extra is fine as long as nothing
    imports it until it is used. What must be declared is what the app needs in order to start.
    """
    found: set[str] = set()

    def collect(statements) -> None:
        for node in statements:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    found.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    found.add(node.module.split(".")[0])
            elif isinstance(node, ast.Try):
                # An import guarded by `except ImportError` is optional by construction: the module
                # still loads without it. `app/services/ai_engine_client.py` imports the sibling
                # ai-engine that way.
                guarded = any(
                    handler.type is None
                    or (
                        isinstance(handler.type, ast.Name)
                        and handler.type.id in {"ImportError", "ModuleNotFoundError", "Exception"}
                    )
                    or (
                        isinstance(handler.type, ast.Tuple)
                        and any(
                            isinstance(item, ast.Name)
                            and item.id in {"ImportError", "ModuleNotFoundError", "Exception"}
                            for item in handler.type.elts
                        )
                    )
                    for handler in node.handlers
                )
                if not guarded:
                    collect(node.body)
                collect(node.orelse)
            elif isinstance(node, ast.If):
                collect(node.body)
                collect(node.orelse)

    for path in APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        collect(tree.body)
    return found


def _requirement_names(block: str) -> set[str]:
    names: set[str] = set()
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith('"'):
            continue
        requirement = line.strip('",').strip()
        name = requirement.split("[")[0]
        for separator in (">=", "==", "<=", "~=", ">", "<", "!", ";", " "):
            name = name.split(separator)[0]
        names.add(name.strip().lower().replace("_", "-"))
    return names


def declared_dependencies(include_extras: bool = True) -> set[str]:
    """Every declared requirement, from the base list and, by default, the optional extras.

    The base list is read line by line until the closing bracket rather than split on the first `]`,
    because `uvicorn[standard]>=0.23.0` contains one and truncating there made this check report that
    nothing at all was declared.
    """
    text = (BACKEND / "pyproject.toml").read_text(encoding="utf-8")
    blocks = [text.split("dependencies = [", 1)[1].split("\n]", 1)[0]]
    if include_extras:
        for marker in ("test = [", "llm = [", "browser = ["):
            if marker in text:
                blocks.append(text.split(marker, 1)[1].split("\n]", 1)[0])
    names: set[str] = set()
    for block in blocks:
        names |= _requirement_names(block)
    return names


def _undeclared(declared: set[str]) -> list[str]:
    standard_library = set(sys.stdlib_module_names)
    missing = []
    for module in sorted(imported_modules()):
        if module in standard_library or module in FIRST_PARTY:
            continue
        distribution = DISTRIBUTION_NAMES.get(module, module).lower().replace("_", "-")
        if distribution not in declared:
            missing.append(f"{module} (distribution {distribution})")
    return missing


def test_every_third_party_import_is_declared():
    missing = _undeclared(declared_dependencies())
    assert not missing, (
        "these modules are imported but not declared in pyproject.toml, so a clean install would "
        "fail at runtime: " + ", ".join(missing)
    )


def test_the_check_reports_an_undeclared_import():
    """A control: with almost nothing declared, the check must name jwt and cryptography."""
    missing = _undeclared({"fastapi"})
    assert any(entry.startswith("jwt") for entry in missing), missing
    assert any(entry.startswith("cryptography") for entry in missing), missing
