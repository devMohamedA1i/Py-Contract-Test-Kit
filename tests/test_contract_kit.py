import json

from py_contract_test_kit import diff_schemas, validate_response
from py_contract_test_kit.cli import main


def schema(required=None, props=None):
    return {"type": "object", "required": required or [], "properties": props or {}}


def doc(req=None, props=None):
    return {
        "openapi": "3.1.0",
        "info": {"title": "t", "version": "1"},
        "paths": {
            "/items": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "ok",
                            "content": {"application/json": {"schema": schema(req, props)}},
                        }
                    }
                }
            }
        },
    }


def test_detects_breaking_changes():
    old = doc(["id"], {"id": {"type": "integer"}, "name": {"type": "string"}})
    new = doc(["id", "email"], {"id": {"type": "string"}, "email": {"type": "string"}})
    report = diff_schemas(old, new)
    rules = {f.rule for f in report.findings}
    assert not report.ok
    assert "response_required_added" in rules
    assert "response_field_removed" in rules
    assert "response_field_type_changed" in rules


def test_nonbreaking_addition():
    old = doc(["id"], {"id": {"type": "integer"}})
    new = doc(["id"], {"id": {"type": "integer"}, "extra": {"type": "string"}})
    report = diff_schemas(old, new)
    assert report.ok


def test_operation_removed():
    old = doc()
    new = {"openapi": "3.1.0", "paths": {}}
    report = diff_schemas(old, new)
    assert report.findings[0].rule == "operation_removed"


def test_validate_response():
    api = doc(["id"], {"id": {"type": "integer"}})
    assert validate_response(api, "/items", "GET", 200, {"id": 1})["valid"]
    bad = validate_response(api, "/items", "GET", 200, {"id": "x"})
    assert not bad["valid"]


def test_cli_diff_fail_on_breaking(tmp_path, capsys):
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    old.write_text(json.dumps(doc(["id"], {"id": {"type": "integer"}})))
    new.write_text(json.dumps({"openapi": "3.1.0", "paths": {}}))
    assert main(["diff", str(old), str(new), "--fail-on-breaking"]) == 1
    assert '"breaking": 1' in capsys.readouterr().out
