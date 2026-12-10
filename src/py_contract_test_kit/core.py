"""OpenAPI diffing and response contract validation."""

from __future__ import annotations

from dataclasses import dataclass

import jsonschema


@dataclass(frozen=True, slots=True)
class ContractFinding:
    rule: str
    breaking: bool
    location: str
    message: str

    def to_dict(self):
        return {
            "rule": self.rule,
            "breaking": self.breaking,
            "location": self.location,
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class DiffReport:
    findings: tuple[ContractFinding, ...]

    @property
    def breaking(self):
        return [f for f in self.findings if f.breaking]

    @property
    def ok(self):
        return not self.breaking

    def to_dict(self):
        return {
            "ok": self.ok,
            "breaking": len(self.breaking),
            "findings": [f.to_dict() for f in self.findings],
        }


def _operations(paths):
    result = {}
    for path, item in (paths or {}).items():
        for method, operation in (item or {}).items():
            if method.lower() in {"get", "post", "put", "patch", "delete", "head", "options"}:
                result[(path, method.lower())] = operation or {}
    return result


def _schema_required(schema):
    if not isinstance(schema, dict):
        return set()
    return set(schema.get("required") or [])


def _schema_properties(schema):
    if not isinstance(schema, dict):
        return {}
    return schema.get("properties") or {}


def _response_schema(operation):
    responses = operation.get("responses") or {}
    for status in ("200", "201", "204", "default"):
        response = responses.get(status) or {}
        content = response.get("content") or {}
        for media in content.values():
            if isinstance(media, dict) and "schema" in media:
                return media["schema"]
    return {}


def _request_schema(operation):
    body = operation.get("requestBody") or {}
    content = body.get("content") or {}
    for media in content.values():
        if isinstance(media, dict) and "schema" in media:
            return media["schema"]
    return {}


def diff_schemas(old, new):
    findings = []
    old_ops = _operations(old.get("paths"))
    new_ops = _operations(new.get("paths"))
    for ident in sorted(set(old_ops) - set(new_ops)):
        findings.append(
            ContractFinding(
                "operation_removed", True, f"{ident[1].upper()} {ident[0]}", "operation was removed"
            )
        )
    for ident in sorted(set(new_ops) - set(old_ops)):
        findings.append(
            ContractFinding(
                "operation_added", False, f"{ident[1].upper()} {ident[0]}", "operation was added"
            )
        )
    for ident in sorted(set(old_ops) & set(new_ops)):
        location = f"{ident[1].upper()} {ident[0]}"
        old_op, new_op = old_ops[ident], new_ops[ident]
        for part_name, getter in (("request", _request_schema), ("response", _response_schema)):
            old_schema, new_schema = getter(old_op), getter(new_op)
            old_required, new_required = _schema_required(old_schema), _schema_required(new_schema)
            for field in sorted(new_required - old_required):
                findings.append(
                    ContractFinding(
                        f"{part_name}_required_added",
                        True,
                        f"{location} {field}",
                        "newly required field",
                    )
                )
            for field in sorted(old_required - new_required):
                findings.append(
                    ContractFinding(
                        f"{part_name}_required_removed",
                        False,
                        f"{location} {field}",
                        "required field removed",
                    )
                )
            old_props, new_props = _schema_properties(old_schema), _schema_properties(new_schema)
            if part_name == "response":
                for field in sorted(set(old_props) - set(new_props)):
                    findings.append(
                        ContractFinding(
                            "response_field_removed",
                            True,
                            f"{location} {field}",
                            "response field was removed",
                        )
                    )
            for field in sorted(set(old_props) & set(new_props)):
                old_type = (old_props[field] or {}).get("type")
                new_type = (new_props[field] or {}).get("type")
                if old_type and new_type and old_type != new_type:
                    findings.append(
                        ContractFinding(
                            f"{part_name}_field_type_changed",
                            True,
                            f"{location} {field}",
                            f"type changed from {old_type} to {new_type}",
                        )
                    )
                old_enum = set((old_props[field] or {}).get("enum") or [])
                new_enum = set((new_props[field] or {}).get("enum") or [])
                if old_enum and new_enum and old_enum - new_enum:
                    findings.append(
                        ContractFinding(
                            f"{part_name}_enum_narrowed",
                            True,
                            f"{location} {field}",
                            "enum values were removed",
                        )
                    )
    return DiffReport(tuple(findings))


def validate_response(openapi, path, method, status, payload):
    operation = ((openapi.get("paths") or {}).get(path) or {}).get(method.lower())
    if operation is None:
        raise KeyError(f"operation not found: {method.upper()} {path}")
    responses = operation.get("responses") or {}
    response = responses.get(str(status)) or responses.get("default")
    if response is None:
        raise KeyError(f"response not documented: {status}")
    content = response.get("content") or {}
    schema = None
    for media in content.values():
        if isinstance(media, dict) and "schema" in media:
            schema = media["schema"]
            break
    if schema is None:
        return {"valid": True, "errors": []}
    validator_cls = jsonschema.validators.validator_for(
        schema, default=jsonschema.Draft202012Validator
    )
    validator = validator_cls(schema)
    errors = []
    for err in validator.iter_errors(payload):
        errors.append(f"{'.'.join(str(p) for p in err.absolute_path) or '<root>'}: {err.message}")
    return {"valid": not errors, "errors": errors}
