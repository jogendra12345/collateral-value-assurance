"""Tests for specs/platform/spec.md: PLT-006 strict type checking (mypy).

Tests that add code work on a temporary copy, never on the real tree.
"""

import ast
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
STRICT_LAYERS = ("domain", "application", "ports")
OTHER_LAYERS = ("adapters", "interfaces")
STUB_FREE_LAYERS = ("domain", "application")
TYPE_IGNORE = re.compile(r"#\s*type\s*:\s*ignore\b")
MYPY_COMMENT = re.compile(r"#\s*mypy\s*:")


def _mypy(cwd: Path) -> subprocess.CompletedProcess[str]:
    assert shutil.which("mypy") is not None, (
        "mypy must be on PATH (run the tests with `uv run pytest`)"
    )
    return subprocess.run(
        ["mypy", "--no-incremental"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _uses_no_type_check(source: str) -> bool:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name) and node.id == "no_type_check":
            return True
        if isinstance(node, ast.Attribute) and node.attr == "no_type_check":
            return True
        if isinstance(node, ast.alias) and node.name == "no_type_check":
            return True
    return False


def _checked_files(backend: Path) -> list[Path]:
    """The `.py` files of the strict layers and of `tools/`."""
    folders = [backend / "src" / "cva" / layer for layer in STRICT_LAYERS]
    return [p for f in [*folders, backend / "tools"] for p in sorted(f.rglob("*.py"))]


def _checking_turned_off(backend: Path) -> list[str]:
    """Checked files with `type: ignore`, `mypy:` or `no_type_check`."""
    return [
        path.relative_to(backend).as_posix()
        for path in _checked_files(backend)
        if _turns_checking_off(path.read_text(encoding="utf-8"))
    ]


def _turns_checking_off(source: str) -> bool:
    return bool(
        TYPE_IGNORE.search(source)
        or MYPY_COMMENT.search(source)
        or _uses_no_type_check(source)
    )


def _stub_files(backend: Path) -> list[str]:
    """`.pyi` stubs in `domain` and `application` (`ports` is covered by PLT-003)."""
    return [
        path.relative_to(backend).as_posix()
        for layer in STUB_FREE_LAYERS
        for path in sorted((backend / "src" / "cva" / layer).rglob("*.pyi"))
    ]


def _other_mypy_configs(backend: Path) -> list[str]:
    found = [name for name in ("mypy.ini", ".mypy.ini") if (backend / name).is_file()]
    setup_cfg = backend / "setup.cfg"
    if setup_cfg.is_file() and "[mypy" in setup_cfg.read_text(encoding="utf-8"):
        found.append("setup.cfg")
    return found


def test_plt_006_mypy_configuration_matches_the_spec() -> None:
    pyproject = tomllib.loads(
        (BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert pyproject["tool"]["mypy"] == {
        "python_version": "3.12",
        "strict": True,
        "mypy_path": "src,tools",
        "packages": ["cva.domain", "cva.application", "cva.ports"],
        "modules": [
            "security_gate",
            "verified_binary",
            "stack",
            "osv_release",
            "trivy_release",
            "completion_gate",
        ],
        "plugins": ["pydantic.mypy"],
    }
    assert pyproject["tool"]["pydantic-mypy"] == {
        "init_forbid_extra": True,
        "init_typed": True,
        "warn_required_dynamic_aliases": True,
    }


def test_plt_006_mypy_is_pinned_to_one_exact_version() -> None:
    pyproject = tomllib.loads(
        (BACKEND_DIR / "pyproject.toml").read_text(encoding="utf-8")
    )
    mypy = [r for r in pyproject["dependency-groups"]["dev"] if r.startswith("mypy")]
    assert len(mypy) == 1
    assert re.fullmatch(r"mypy==\d+\.\d+(\.\d+)?", mypy[0])


def test_plt_006_mypy_is_configured_only_in_backend_pyproject() -> None:
    assert _other_mypy_configs(BACKEND_DIR) == []


def test_plt_006_strict_layers_do_not_turn_checking_off() -> None:
    assert _checking_turned_off(BACKEND_DIR) == []


def test_plt_006_domain_and_application_have_no_stub_files() -> None:
    assert _stub_files(BACKEND_DIR) == []


def test_plt_006_current_tree_passes_mypy() -> None:
    result = _mypy(BACKEND_DIR)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture
def backend_copy(tmp_path: Path) -> Path:
    """A temporary copy of `pyproject.toml`, `src` and `tools` from `backend/`."""
    shutil.copy(BACKEND_DIR / "pyproject.toml", tmp_path / "pyproject.toml")
    for folder in ("src", "tools"):
        shutil.copytree(
            BACKEND_DIR / folder,
            tmp_path / folder,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return tmp_path


def _add_probe(backend: Path, layer: str, source: str) -> str:
    probe = backend / "src" / "cva" / layer / "probe.py"
    probe.write_text(f'"""Probe."""\n\n{source}', encoding="utf-8")
    return probe.relative_to(backend).as_posix()


PYDANTIC_MISUSE = (
    "from pydantic import BaseModel\n\n\n"
    "class Probe(BaseModel):\n    x: int\n\n\n"
    'def f() -> Probe:\n    return Probe.model_construct(x="z")\n'
)


def test_plt_006_pydantic_model_construct_misuse_is_caught(
    backend_copy: Path,
) -> None:
    """Only the Pydantic plugin types `model_construct` (PLT-006)."""
    probe = _add_probe(backend_copy, "application", PYDANTIC_MISUSE)
    result = _mypy(backend_copy)
    assert result.returncode != 0
    assert f"{probe}:" in result.stdout.replace("\\", "/")
    assert "model_construct" in result.stdout


def test_plt_006_without_the_plugin_the_misuse_is_not_caught(
    backend_copy: Path,
) -> None:
    """The misuse above shows that the plugin is on (PLT-006)."""
    pyproject = backend_copy / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    assert text.count('plugins = ["pydantic.mypy"]\n') == 1
    pyproject.write_text(
        text.replace('plugins = ["pydantic.mypy"]\n', ""), encoding="utf-8"
    )
    _add_probe(backend_copy, "application", PYDANTIC_MISUSE)
    result = _mypy(backend_copy)
    assert result.returncode == 0, result.stdout + result.stderr


def test_plt_006_unchanged_copy_passes_mypy(backend_copy: Path) -> None:
    result = _mypy(backend_copy)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "source",
    ['x: int = "not an int"\n', "def f(x):\n    return x\n"],
    ids=["type-error", "untyped-function"],
)
@pytest.mark.parametrize("layer", STRICT_LAYERS)
def test_plt_006_type_error_in_strict_layer_is_caught(
    backend_copy: Path, layer: str, source: str
) -> None:
    probe = _add_probe(backend_copy, layer, source)
    result = _mypy(backend_copy)
    assert result.returncode != 0
    assert probe in result.stdout.replace("\\", "/")


@pytest.mark.parametrize(
    "source",
    ['x: int = "not an int"\n', "def f(x):\n    return x\n"],
    ids=["type-error", "untyped-function"],
)
@pytest.mark.parametrize(
    "tool",
    [
        "security_gate",
        "verified_binary",
        "stack",
        "osv_release",
        "trivy_release",
        "completion_gate",
    ],
)
def test_plt_006_type_error_in_a_security_tool_is_caught(
    backend_copy: Path, tool: str, source: str
) -> None:
    path = backend_copy / "tools" / f"{tool}.py"
    path.write_text(path.read_text(encoding="utf-8") + "\n\n" + source, "utf-8")
    result = _mypy(backend_copy)
    assert result.returncode != 0
    assert f"tools/{tool}.py" in result.stdout.replace("\\", "/")


@pytest.mark.parametrize("with_init", [True, False], ids=["package", "namespace"])
@pytest.mark.parametrize("layer", ["domain", "application"])
def test_plt_006_type_error_in_feature_subpackage_is_caught(
    backend_copy: Path, layer: str, with_init: bool
) -> None:
    feature = backend_copy / "src" / "cva" / layer / "benchmark"
    feature.mkdir()
    if with_init:
        (feature / "__init__.py").write_text('"""Feature."""\n', encoding="utf-8")
    probe = feature / "probe.py"
    probe.write_text('"""Probe."""\n\nx: int = "not an int"\n', encoding="utf-8")
    result = _mypy(backend_copy)
    assert result.returncode != 0
    assert probe.relative_to(backend_copy).as_posix() in result.stdout.replace(
        "\\", "/"
    )


@pytest.mark.parametrize("layer", OTHER_LAYERS)
def test_plt_006_untyped_function_outside_strict_layers_is_not_reported(
    backend_copy: Path, layer: str
) -> None:
    _add_probe(backend_copy, layer, "def f(x):\n    return x\n")
    result = _mypy(backend_copy)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "source",
    [
        'x: int = "a"  # type: ignore\n',
        'x: int = "a"  # type: ignore[assignment]\n',
        'x: int = "a"  #type:ignore\n',
        "# mypy: ignore-errors\nx = 1\n",
        "# mypy: disable-error-code=assignment\nx = 1\n",
        "import typing\n\n\n@typing.no_type_check\ndef f(x):\n    return x\n",
        "from typing import no_type_check\n",
    ],
    ids=[
        "type-ignore",
        "type-ignore-with-code",
        "type-ignore-no-spaces",
        "mypy-ignore-errors",
        "mypy-disable-error-code",
        "typing-no-type-check",
        "import-no-type-check",
    ],
)
@pytest.mark.parametrize("layer", STRICT_LAYERS)
def test_plt_006_turning_checking_off_is_detected(
    backend_copy: Path, layer: str, source: str
) -> None:
    probe = _add_probe(backend_copy, layer, source)
    assert _checking_turned_off(backend_copy) == [probe]


def test_plt_006_turning_checking_off_in_tools_is_detected(backend_copy: Path) -> None:
    probe = backend_copy / "tools" / "probe.py"
    probe.write_text('x: int = "a"  # type: ignore\n', encoding="utf-8")
    assert _checking_turned_off(backend_copy) == ["tools/probe.py"]


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("mypy.ini", "[mypy]\nstrict = False\n"),
        (".mypy.ini", "[mypy]\nstrict = False\n"),
        ("setup.cfg", "[mypy]\nstrict = False\n"),
    ],
)
def test_plt_006_other_mypy_config_is_detected(
    backend_copy: Path, name: str, content: str
) -> None:
    (backend_copy / name).write_text(content, encoding="utf-8")
    assert _other_mypy_configs(backend_copy) == [name]


@pytest.mark.parametrize("location", ["probe.pyi", "benchmark/probe.pyi"])
@pytest.mark.parametrize("layer", STUB_FREE_LAYERS)
def test_plt_006_stub_file_is_detected(
    backend_copy: Path, layer: str, location: str
) -> None:
    stub = backend_copy / "src" / "cva" / layer / location
    stub.parent.mkdir(exist_ok=True)
    stub.write_text("def f(x: int) -> int: ...\n", encoding="utf-8")
    assert _stub_files(backend_copy) == [stub.relative_to(backend_copy).as_posix()]
