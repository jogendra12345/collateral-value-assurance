"""Tests for specs/platform/spec.md: PLT-003 port interfaces."""

import ast
import typing
from pathlib import Path

import pytest
from import_rules import forbidden_outside_imports

from cva.ports import (
    audit_sink,
    av_scanner,
    clock,
    collateral_system,
    identity_provider,
    job_queue,
    key_provider,
    llm_provider,
    market_data_source,
    object_storage,
    valuer_registry,
)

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


# Literal imports (PLT-014: no import by a computed name); checked against the files.
PORT_MODULES = {
    "market_data_source": market_data_source,
    "collateral_system": collateral_system,
    "valuer_registry": valuer_registry,
    "llm_provider": llm_provider,
    "object_storage": object_storage,
    "job_queue": job_queue,
    "identity_provider": identity_provider,
    "av_scanner": av_scanner,
    "key_provider": key_provider,
    "clock": clock,
    "audit_sink": audit_sink,
}


def _port(module_name: str) -> type:
    port: type = getattr(PORT_MODULES[module_name], PORTS[module_name])
    return port


def test_plt_003_literal_imports_match_the_port_files() -> None:
    files = {p.stem for p in PORTS_DIR.glob("*.py") if p.name != "__init__.py"}
    assert set(PORT_MODULES) == set(PORTS) == files


ALLOWED_ENTRIES = {"README.md", "__init__.py"} | {
    f"{module_name}.py" for module_name in PORTS
}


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


def test_plt_003_ports_folder_holds_only_the_readme_init_and_eleven_ports() -> None:
    assert _entries_in(PORTS_DIR) == ALLOWED_ENTRIES


@pytest.mark.parametrize(
    "extra", ["benchmark/", "helpers.py", "clock.pyi", "notes.txt"]
)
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
    [
        '"""Doc."""\nfrom cva.ports.clock import Clock\n',
        '"""Doc."""\nclass Extra: ...\n',
        "x = 1\n",
    ],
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


# PLT-003: a port's methods come with the first change that uses it.
PORT_MEMBERS = {"clock": ["now"], "audit_sink": ["record"]}


@pytest.mark.parametrize("module_name", sorted(PORTS))
def test_plt_003_port_has_exactly_its_public_members(module_name: str) -> None:
    port = _port(module_name)
    members = [name for name in vars(port) if not name.startswith("_")]
    assert members == PORT_MEMBERS.get(module_name, [])
    assert vars(port).get("__annotations__", {}) == {}


@pytest.mark.parametrize("module_name", sorted(PORTS))
def test_plt_003_port_file_imports_no_outside_library(module_name: str) -> None:
    assert forbidden_outside_imports(PORTS_DIR / f"{module_name}.py", "ports") == set()


def test_plt_003_outside_library_import_is_detected(tmp_path: Path) -> None:
    bad = tmp_path / "bad_port.py"
    bad.write_text("import fastapi\nfrom cva.domain import x\n", encoding="utf-8")
    assert forbidden_outside_imports(bad, "ports") == {"fastapi"}


def test_plt_003_port_may_import_cva_domain(tmp_path: Path) -> None:
    port = tmp_path / "port.py"
    port.write_text(
        "from typing import Protocol\nfrom cva.domain import x\nfrom . import clock\n",
        encoding="utf-8",
    )
    assert forbidden_outside_imports(port, "ports") == set()
