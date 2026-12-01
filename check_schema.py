#!/usr/bin/env python
"""check_schema.py — kept for the old way of use. The work is done by the xafs_schema package.

    python check_schema.py example/jxs-xafsDB-wg.yml

reads schema_path from config.yml (a JSON Schema file or URL) and checks the given metadata file.
The new way: xafs-schema check [--strict] example/jxs-xafsDB-wg.yml (see README_python.md).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # works without pip install too

from xafs_schema.check import Yaml12Loader  # noqa: E402
from xafs_schema.cli import main  # noqa: E402

if __name__ == "__main__":
    import argparse

    import yaml

    ap = argparse.ArgumentParser(description="check schema for metadata with yaml (old interface)")
    ap.add_argument("metadata_filename", nargs="+", help="metadata filename for yaml/json")
    a = ap.parse_args()
    config = Path("config.yml")
    schema_path = None
    if config.exists():
        schema_path = (yaml.load(config.read_text(encoding="utf-8"), Loader=Yaml12Loader) or {}).get("schema_path")
    sys.exit(main(["check", *(["--schema", schema_path] if schema_path else []), *a.metadata_filename]))
