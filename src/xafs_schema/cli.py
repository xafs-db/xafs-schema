"""Command line: xafs-schema check / export-jsonschema / lint (or python -m xafs_schema ...).

  xafs-schema check example/jxs-xafsDB-wg.yml               loose schema (bundled, latest release)
  xafs-schema check --strict example/*.yml                   strict schema
  xafs-schema check --schema my.xlsx --strict data.yml       a schema made on the fly from an Excel
  xafs-schema check --schema https://.../xafs-schema.json x.yml
  xafs-schema export-jsonschema release/20230203/metadata_schema-xafs.xlsx -o schema
  xafs-schema lint release/20230203/metadata_schema-xafs.xlsx

Exit status of check: 0 = no problems, 1 = problems found, 2 = a file could not be read.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

from . import __version__
from . import check as xc
from . import schema as xs


def _expand(patterns: list[str]) -> list[str]:
    out = []
    for p in patterns:        # Windows shells do not expand wildcards
        hits = sorted(glob.glob(p, recursive=True)) if any(c in p for c in "*?[") else []
        out.extend(hits or [p])
    return out


def cmd_check(a) -> int:
    js = xc.load_schema(a.schema, strict=a.strict)
    title = js.get("title", "")
    print(f"... schema: {a.schema or xc.bundled_schema_path(a.strict)}" + (f"  ({title})" if title else ""))
    status, report = 0, {}
    for f in _expand(a.files):
        probs = xc.check_file(f, js)
        report[f] = [p.__dict__ for p in probs]
        print(f"... check {f}: {'OK' if not probs else 'NG'}")
        for p in probs:
            loc = f"line {p.line}" if p.line else "-"
            print(f"    {loc:>9}  [{p.path or '(top)'}] {p.message}")
        if any(p.kind == "read" for p in probs):
            status = 2
        elif probs and status == 0:
            status = 1
    if a.json:
        Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return status


def _print_lint(sd: xs.SchemaDef) -> None:
    warns = xs.lint(sd)
    print(f"... {sd.source}: {sd.version}, {len(sd.items)} items "
          f"(required {sum(it.required for it in sd.items.values())})")
    for w in warns:
        print(f"    warning: {w}")


def cmd_export(a) -> int:
    sd = xs.load_xlsx(a.xlsx)
    _print_lint(sd)
    for p in xs.write_json_schemas(sd, a.out, base_url=a.base_url):
        print(f"... output {p}")
    return 0


def cmd_lint(a) -> int:
    sd = xs.load_xlsx(a.xlsx)
    _print_lint(sd)
    return 1 if xs.lint(sd) else 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="xafs-schema", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="check metadata YAML / JSON files")
    c.add_argument("files", nargs="+", help="metadata files (.yml / .yaml / .json; wildcards are fine)")
    c.add_argument("--schema", help="JSON Schema file or URL, or an Excel definition (.xlsx). "
                                    "Default: the bundled schema of the latest release")
    c.add_argument("--strict", action="store_true",
                   help="use the strict schema (types are checked, empty values are errors)")
    c.add_argument("--json", help="also write the problems to this JSON file")
    c.set_defaults(func=cmd_check)

    e = sub.add_parser("export-jsonschema", help="write xafs-schema.json and xafs-schema-strict.json from the Excel")
    e.add_argument("xlsx", help="metadata_schema-xafs.xlsx")
    e.add_argument("-o", "--out", default="schema", help="output folder (default: ./schema)")
    e.add_argument("--base-url", help="URL of the output folder once published (written as $id)")
    e.set_defaults(func=cmd_export)

    lt = sub.add_parser("lint", help="look over the Excel definition (types, examples, enum, duplicates)")
    lt.add_argument("xlsx")
    lt.set_defaults(func=cmd_lint)

    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
