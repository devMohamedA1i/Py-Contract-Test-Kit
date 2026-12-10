# py-contract-test-kit

OpenAPI schema diff and response-contract validator that catches breaking API changes in CI.

Built in Python for FastAPI and modern backend engineering—production-ready, async-friendly, and tested offline without external services.

## Problem

API changes can break clients silently when a field is removed, a type changes, or a new required field appears. This kit compares two OpenAPI documents and validates live payloads against the documented response schema.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Diff two OpenAPI files:

```bash
py-contract-test-kit diff old-openapi.json new-openapi.json --fail-on-breaking
```

3. Validate a response body:

```bash
py-contract-test-kit validate-response openapi.json --path /items --method GET --status 200 --response body.json
```

## Architecture

The differ indexes operations by `(path, method)`, then compares request and response schemas for required-field changes, removed response fields, type changes, and narrowed enums. Response validation resolves the documented media schema and runs JSON Schema validation.

## Usage

```python
from py_contract_test_kit import diff_schemas, validate_response

report = diff_schemas(old_openapi, new_openapi)
print(report.ok, report.to_dict()["breaking"])
```

CLI commands: `diff OLD NEW [--fail-on-breaking]` and `validate-response SCHEMA --path PATH --method METHOD --status CODE --response FILE`.

## License

Apache-2.0. See [LICENSE](LICENSE).
