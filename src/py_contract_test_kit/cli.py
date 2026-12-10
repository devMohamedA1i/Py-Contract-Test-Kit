"""CLI for py-contract-test-kit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import diff_schemas, validate_response


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_parser():
    p = argparse.ArgumentParser(
        prog="py-contract-test-kit",
        description="Diff OpenAPI schemas and validate responses against contracts.",
    )
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("diff", help="compare old and new OpenAPI JSON documents")
    d.add_argument("old", type=Path)
    d.add_argument("new", type=Path)
    d.add_argument("--fail-on-breaking", action="store_true")
    v = sub.add_parser("validate-response", help="validate a JSON response body")
    v.add_argument("schema", type=Path, help="OpenAPI JSON file")
    v.add_argument("--path", required=True)
    v.add_argument("--method", default="GET")
    v.add_argument("--status", type=int, default=200)
    v.add_argument("--response", type=Path, required=True, help="JSON response file")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "diff":
            report = diff_schemas(_load(args.old), _load(args.new))
            print(json.dumps(report.to_dict(), indent=2))
            return 1 if args.fail_on_breaking and not report.ok else 0
        result = validate_response(
            _load(args.schema), args.path, args.method, args.status, _load(args.response)
        )
        print(json.dumps(result, indent=2))
        return 0 if result["valid"] else 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
