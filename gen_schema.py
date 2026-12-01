#!/usr/bin/env python
"""gen_schema.py — kept for the old way of use. The work is done by the xafs_schema package.

    python gen_schema.py release/20230203/metadata_schema-xafs.xlsx

writes ./schema/xafs-schema.json (loose) and ./schema/xafs-schema-strict.json (strict).
The new way: xafs-schema export-jsonschema <xlsx> -o <folder> (see README_schema.md).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # works without pip install too

from xafs_schema.cli import main  # noqa: E402

if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="generate xafs jsonschema from schema excel file (old interface)")
    ap.add_argument("schema_excel_filename", help="schema excel filename")
    a = ap.parse_args()
    sys.exit(main(["export-jsonschema", a.schema_excel_filename, "-o", "schema"]))
