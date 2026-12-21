"""Outside-library import check for PLT-003 and PLT-004 (D-21).

Reads `import` and `from ... import` statements with `ast`, so it needs no library
installed. Imports of `cva` itself and relative imports are left to the import-linter
contracts.
"""

import ast
import sys
from pathlib import Path

STANDARD_LIBRARY = frozenset(sys.stdlib_module_names) | {"__future__"}

# Outside libraries each layer may import besides the standard library (PLT-004
# table). None: any library; that it is a stack.md library is enforced when the
# dependency is added.
LAYERS: dict[str, frozenset[str] | None] = {
    "domain": frozenset(),
    "ports": frozenset(),
    "application": frozenset({"pydantic"}),
    "adapters": None,
    "interfaces": None,
}


def outside_imports(path: Path) -> set[str]:
    """Top-level names of every absolute import in a file.

    The standard library and `cva` are left out.
    """
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names - STANDARD_LIBRARY - {"cva"}


def forbidden_outside_imports(path: Path, layer: str) -> set[str]:
    """Outside libraries a file in `layer` imports but may not."""
    allowed = LAYERS[layer]
    if allowed is None:
        return set()
    return outside_imports(path) - allowed


def forbidden_outside_imports_in_tree(cva_root: Path) -> set[tuple[str, str]]:
    """(file relative to `cva_root`, library) for every forbidden import.

    Covers the `.py` files of the five layers at any depth.
    """
    found: set[tuple[str, str]] = set()
    for layer in LAYERS:
        for path in sorted((cva_root / layer).rglob("*.py")):
            module = path.relative_to(cva_root).as_posix()
            found.update(
                (module, library) for library in forbidden_outside_imports(path, layer)
            )
    return found
