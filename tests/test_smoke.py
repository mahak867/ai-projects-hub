"""Smoke tests: every project compiles, imports where its deps are installed,
and a few pure helpers behave. No network / API calls are made."""
import importlib.util
import os
import py_compile
import re
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PY_FILES = sorted(
    p for p in ROOT.glob("[0-9][0-9]-*/**/*.py") if "__pycache__" not in p.parts
)
PROJECT_ENTRIES = sorted(
    p for p in PY_FILES if p.parent.name != "examples" and p.parent.parent == ROOT
) + [p for p in PY_FILES if p.parent.name == "examples"]


def _id(p):
    return str(p.relative_to(ROOT))


@pytest.mark.parametrize("path", PY_FILES, ids=_id)
def test_compiles(path):
    py_compile.compile(str(path), doraise=True)


@pytest.mark.parametrize("path", PROJECT_ENTRIES, ids=_id)
def test_imports(path, monkeypatch):
    """Import each entry module. Skipped (not passed) if an optional heavy
    dependency of that project is not installed in the test environment."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "smoke-test-dummy-key")
    monkeypatch.syspath_prepend(str(path.parent))
    spec = importlib.util.spec_from_file_location("_smoke_" + path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ModuleNotFoundError as e:
        pytest.skip(f"missing optional dependency: {e.name}")


def _load_demo(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "smoke-test-dummy-key")
    spec = importlib.util.spec_from_file_location(
        "_demo", ROOT / "10-computer-use-demo" / "demo.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_computer_use_run_bash_allowlist(monkeypatch):
    demo = _load_demo(monkeypatch)
    assert "not in allowlist" in demo.run_bash("rm -rf /")
    assert demo.run_bash("echo hi").strip() == "hi"


def test_computer_use_tool_results_echo_toolset_name(monkeypatch):
    demo = _load_demo(monkeypatch)
    click = types.SimpleNamespace(id="t1", name="left_click", input={"coordinate": [1, 2]})
    res = demo.handle_tool_call(click)
    assert res["tool_use_id"] == "t1"
    assert res["toolset_name"] == "computer"
    bash = types.SimpleNamespace(id="t2", name="bash", input={"command": "echo ok"})
    res = demo.handle_tool_call(bash)
    assert "toolset_name" not in res and res["content"].strip() == "ok"


def test_no_retired_model_or_tool_ids():
    """Guard against reintroducing retired model IDs / computer-use versions."""
    bad = re.compile(
        r"claude-sonnet-4-20250514|claude-sonnet-4-5|claude-3-5|computer-use-2024-10-22|computer_20241022"
    )
    offenders = [
        _id(p) for p in PY_FILES if bad.search(p.read_text(encoding="utf-8"))
        and p.name != "test_smoke.py"
    ]
    assert not offenders, offenders
