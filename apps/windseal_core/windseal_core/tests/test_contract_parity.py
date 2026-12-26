"""Contract parity and schema integrity tests (locks OpenAPI, hooks, DocTypes, and fixtures)."""

from __future__ import annotations

import ast
import json
import pathlib
import re

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
APP_ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_openapi_matches_all_whitelisted_endpoints_and_methods():
    spec = yaml.safe_load((REPO_ROOT / "docs" / "api" / "openapi.yaml").read_text())
    spec_paths = spec["paths"]

    code_endpoints: dict[str, set[str]] = {}
    for py_file in sorted((APP_ROOT / "api" / "v1").glob("*.py")):
        if py_file.name.startswith("_"):
            continue
        tree = ast.parse(py_file.read_text())
        module = f"windseal_core.api.v1.{py_file.stem}"
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") == "whitelist":
                    ep = f"/api/method/{module}.{node.name}"
                    methods: set[str] = set()
                    for kw in dec.keywords:
                        if kw.arg == "methods" and isinstance(kw.value, ast.List):
                            methods = {
                                e.value.lower()
                                for e in kw.value.elts
                                if isinstance(e, ast.Constant)
                            }
                    code_endpoints[ep] = methods

    assert set(code_endpoints) == set(spec_paths), (
        f"OpenAPI drift: missing={set(code_endpoints) - set(spec_paths)}, "
        f"extra={set(spec_paths) - set(code_endpoints)}"
    )
    for ep, methods in code_endpoints.items():
        if methods:
            assert set(spec_paths[ep]) == methods, (
                f"Method mismatch for {ep}: code={methods}, spec={set(spec_paths[ep])}"
            )


def test_hooks_dotted_paths_resolve_to_real_functions():
    hooks_text = (APP_ROOT / "hooks.py").read_text()
    paths = sorted(set(re.findall(r'"(windseal_core\.[a-zA-Z0-9_.]+)"', hooks_text)))
    assert paths
    for dotted in paths:
        parts = dotted.split(".")
        py_file = APP_ROOT.joinpath(*parts[1:-1]).with_suffix(".py")
        fn = parts[-1]
        assert py_file.exists(), f"Missing hook file: {py_file}"
        tree = ast.parse(py_file.read_text())
        fn_names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        assert fn in fn_names, f"Missing hook function {fn} in {py_file}"


def test_doctype_schemas_and_workspace_shortcuts_are_valid():
    dt_dir = APP_ROOT / "windseal_core" / "doctype"
    custom_doctypes: set[str] = set()
    for jf in sorted(dt_dir.glob("*/*.json")):
        dt = json.loads(jf.read_text())
        custom_doctypes.add(dt["name"])
        fieldnames = [f["fieldname"] for f in dt["fields"]]
        assert fieldnames == dt["field_order"], f"field_order mismatch in {dt['name']}"
        assert len(fieldnames) == len(set(fieldnames)), f"duplicate fieldname in {dt['name']}"
        if dt.get("title_field"):
            assert dt["title_field"] in fieldnames
        if dt.get("autoname", "").startswith("field:"):
            assert dt["autoname"].split(":", 1)[1] in fieldnames

    assert len(custom_doctypes) == 10

    ws = json.loads(
        (APP_ROOT / "windseal_core" / "workspace" / "windseal_sync" / "windseal_sync.json").read_text()
    )
    for sc in ws["shortcuts"]:
        if sc["type"] == "DocType":
            assert sc["link_to"] in custom_doctypes
