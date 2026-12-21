"""Tests for specs/platform/spec.md: PLT-003 port interfaces."""

import ast
import importlib
import sys
import typing
from pathlib import Path

import pytest

PORTS_DIR = Path(__file__).resolve().parents[1] / "src" / "cva" / "ports"
PORTS = {
    "market_data_source": "MarketDataSource",
    "collateral_system": "CollateralSystem",
    "valuer_registry": "ValuerRegistry",
    "llm_provider": "LLMProvider",
    "object_storage": "ObjectStorage",
    "job_queue": "JobQueue",
    "identity_provider": "IdentityProvider",
    "av_scanner": "AVScanner",
    "key_provider": "KeyProvider",
    "clock": "Clock",
    "audit_sink": "AuditSink",
}


def _port(module_name: str) -> type:
    module = importlib.import_module(f"cva.ports.{module_name}")
    port: type = getattr(module, PORTS[module_name])
    return port


ALLOWED_ENTRIES = {"README.md", "__init__.py"} | {f"{module_name}.py" for module_name in PORTS}


def _entries_in(directory: Path) -> set[str]:
    """Every file and folder in a folder, ignoring `__pycache__`."""
    return {path.name for path in directory.iterdir() if path.name != "__pycache__"}


def _holds_only_a_docstring(path: Path) -> bool:
    body = ast.parse(path.read_text(encoding="utf-8")).body
    return (
        len(body) == 1
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )


def _top_level_imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add("." if node.level else (node.module or "").split(".")[0])
    return names


def test_plt_003_ports_folder_holds_only_the_readme_init_and_eleven_ports() -> None:
    assert _entries_in(PORTS_DIR) == ALLOWED_ENTRIES


@pytest.mark.parametrize("extra", ["benchmark/", "helpers.py", "clock.pyi", "notes.txt"])
def test_plt_003_extra_file_or_folder_is_detected(tmp_path: Path, extra: str) -> None:
    for name in ALLOWED_ENTRIES:
        (tmp_path / name).write_text("", encoding="utf-8")
    if extra.endswith("/"):
        (tmp_path / extra.rstrip("/")).mkdir()
    else:
        (tmp_path / extra).write_text("", encoding="utf-8")
    assert _entries_in(tmp_path) != ALLOWED_ENTRIES


def test_plt_003_ports_init_holds_only_a_docstring() -> None:
    assert _holds_only_a_docstring(PORTS_DIR / "__init__.py")


@pytest.mark.parametrize(
    "content",
    ['"""Doc."""\nfrom cva.ports.clock import Clock\n', '"""Doc."""\nclass Extra: ...\n', "x = 1\n"],
)
def test_plt_003_code_in_ports_init_is_detected(tmp_path: Path, content: str) -> None:
    init = tmp_path / "__init__.py"
    init.write_text(content, encoding="utf-8")
    assert not _holds_only_a_docstring(init)


@pytest.mark.parametrize("module_name", sorted(PORTS))
def test_plt_003_port_is_a_protocol_with_a_docstring(module_name: str) -> None:
    port = _port(module_name)
    assert port.__name__ == PORTS[module_name]
    assert typing.Protocol in port.__bases__
    assert port.__doc__ and port.__doc__.strip()


@pytest.mark.parametrize("module_name", sorted(PORTS))
def test_plt_003_port_cannot_be_instantiated(module_name: str) -> None:
    with pytest.raises(TypeError):
        _port(module_name)()


@pytest.mark.parametrize("module_name", sorted(PORTS))
def test_plt_003_port_has_no_public_members(module_name: str) -> None:
    port = _port(module_name)
    assert [name for name in vars(port) if not name.startswith("_")] == []
    assert vars(port).get("__annotations__", {}) == {}


@pytest.mark.parametrize("module_name", sorted(PORTS))
def test_plt_003_port_file_imports_only_the_standard_library(module_name: str) -> None:
    imports = _top_level_imports(PORTS_DIR / f"{module_name}.py")
    assert imports <= set(sys.stdlib_module_names) | {"__future__"}


def test_plt_003_non_standard_library_import_is_detected(tmp_path: Path) -> None:
    bad = tmp_path / "bad_port.py"
    bad.write_text("import fastapi\nfrom cva.domain import x\n", encoding="utf-8")
    assert not _top_level_imports(bad) <= set(sys.stdlib_module_names) | {"__future__"}
