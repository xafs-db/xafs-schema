"""Read the Excel definition of the XAFS metadata schema and turn it into JSON Schema.

Key names in the Excel look like "@data_info@data_depositor@name": "@" goes into a dict and "." into
the elements of an array. As in the original gen_schema.py, "@" right after a key whose data type is
"array" also goes into the elements ("@files@file" = file of each element of files). Internally the
keys become paths such as "data_info.data_depositor.name" and "files[].file[].name".

    from xafs_schema import schema as xs

    items = xs.load_xlsx("release/20230203/metadata_schema-xafs.xlsx")
    js = xs.to_json_schema(items, strict=True)     # JSON Schema (Draft 2020-12)
    warnings = xs.lint(items)                       # things in the Excel worth a look
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
LOOSE_FILE = "xafs-schema.json"
STRICT_FILE = "xafs-schema-strict.json"

STRING_TYPES = {"string", "text", "keyword"}
NUMBER_TYPES = {"double", "float", "number"}
INTEGER_TYPES = {"integer", "long", "int"}
KNOWN_TYPES = STRING_TYPES | NUMBER_TYPES | INTEGER_TYPES | {"date", "array"}

# 2023-02-03 / 2023-02-03 10:30 / 2023-02-03T10:30:00 / 2023-02-03 10:30:00.5 / ...+09:00 / ...Z
DATE_PATTERN = (r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])"
                r"([ T]([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+)?)?(Z|[+-]([01]\d|2[0-3]):?[0-5]\d)?)?$")
DATE_RE = re.compile(DATE_PATTERN)

LOCAL_DESCRIPTION = ("施設・グループごとの独自項目（スキーマの外。自由に書ける）\n"
                     "facility- or group-specific items (outside the schema, free form)")


@dataclass
class Item:
    key: str                      # Key name as written in the Excel
    path: str                     # data_info.data_depositor.name, files[].file[].name
    sheet: str
    row: int
    option: str = "optional"      # required / optional
    type: str = ""                # string, text, keyword, double, integer, date, array
    description_ja: str = ""
    description: str = ""
    example: Any = None
    supplement: str = ""
    enum: list[str] = field(default_factory=list)

    @property
    def required(self) -> bool:
        return self.option == "required"


@dataclass
class SchemaDef:
    source: str
    version: str                  # XAFS.20230203
    items: dict[str, Item]        # path -> Item
    duplicates: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- Excel
def _tokens(key: str) -> list[tuple[str, str]]:
    return [(sep, name.strip()) for sep, name in re.findall(r"([@.])([^@.]+)", key.strip())]


def key_to_path(key: str, array_keys: set[str] = frozenset()) -> str:
    """'@files@file.name' → 'files[].file[].name' when '@files' and '@files@file' are arrays.

    array_keys: the Key names whose data type is "array" ("@" after them also enters the elements).
    """
    path, prefix = "", ""
    for sep, name in _tokens(key):
        if not path:
            path = name
        elif sep == "." or prefix in array_keys:
            path += "[]." + name
        else:
            path += "." + name
        prefix += sep + name
    return path


def _version_from(wb, xlsx: Path) -> str:
    if "README" in wb.sheetnames:
        for row in wb["README"].iter_rows(max_row=5, values_only=True):
            for v in row:
                if isinstance(v, (dt.date, dt.datetime)):
                    return f"XAFS.{v:%Y%m%d}"
    m = re.search(r"(\d{8})", str(xlsx.resolve()))
    return f"XAFS.{m.group(1)}" if m else "XAFS"


def load_xlsx(xlsx: str | Path) -> SchemaDef:
    """Read metadata_schema-xafs.xlsx. Every sheet except README is a category.

    Columns: Key name, Option, Data type, Description (ja), Description, Example, Supplement, Enum.
    """
    import openpyxl

    xlsx = Path(xlsx)
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    rows = []
    for sheet in wb.sheetnames:
        if sheet.strip().upper() == "README":
            continue
        for i, row in enumerate(wb[sheet].iter_rows(values_only=True), start=1):
            if i == 1 or not row or row[0] is None or not str(row[0]).strip():
                continue
            rows.append((sheet, i, row))

    def text(row, n) -> str:
        return str(row[n]).strip() if len(row) > n and row[n] is not None else ""

    array_keys = {text(r, 0) for _, _, r in rows if text(r, 2).lower() == "array"}
    items: dict[str, Item] = {}
    dups = []
    for sheet, i, row in rows:
        key = text(row, 0)
        path = key_to_path(key, array_keys)
        if path in items:
            dups.append(f"{key} ({sheet}!A{i})")
            continue
        items[path] = Item(
            key=key, path=path, sheet=sheet, row=i,
            option=text(row, 1).lower() or "optional",
            type=text(row, 2).lower(),
            description_ja=text(row, 3), description=text(row, 4),
            example=row[5] if len(row) > 5 else None,
            supplement=text(row, 6),
            enum=[s.strip() for s in text(row, 7).split(",") if s.strip()],
        )
    return SchemaDef(source=xlsx.name, version=_version_from(wb, xlsx), items=items, duplicates=dups)


# ---------------------------------------------------------------- JSON Schema
class _Node:
    def __init__(self) -> None:
        self.item: Item | None = None
        self.children: dict[str, _Node] = {}
        self.elem: _Node | None = None        # array elements (path[])


def _tree(items: dict[str, Item]) -> _Node:
    root = _Node()
    for path, it in items.items():
        cur = root
        segs = path.split(".")
        for i, seg in enumerate(segs):
            arr = seg.endswith("[]")
            node = cur.children.setdefault(seg[:-2] if arr else seg, _Node())
            if i == len(segs) - 1:
                node.item = it
            if arr:
                node.elem = node.elem or _Node()
                cur = node.elem
            else:
                cur = node
    return root


def _example(v: Any) -> Any:
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d") if v.time() == dt.time() else v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    return v


def _describe(it: Item | None) -> dict:
    if it is None:
        return {}
    out: dict = {}
    if it.description_ja or it.description:
        out["title"] = it.description_ja or it.description
    lines = []
    if it.description_ja and it.description:
        lines.append(it.description)
    lines.append(f"{it.key} ({it.option} · {it.type or '?'})")
    if it.supplement:
        lines.append(f"Supplement: {it.supplement}")
    if it.enum:
        lines.append("Enum: " + ", ".join(it.enum))
    out["description"] = "\n".join(lines)
    if it.example not in (None, ""):
        out["examples"] = [_example(it.example)]
    return out


def _leaf(it: Item, strict: bool) -> dict:
    t = it.type
    date = {"type": "string", "pattern": DATE_PATTERN}
    if t == "date":
        s: dict = date if strict else {"anyOf": [date, {"type": "null"}]}
    elif strict:
        s = {"type": "number" if t in NUMBER_TYPES else "integer" if t in INTEGER_TYPES
             else "string" if t in STRING_TYPES else None}
        if s["type"] is None:
            s = {}
    else:
        # loose: numbers and strings are not told apart, and an empty value is fine
        s = {"type": ["string", "number", "null"]}
    if it.enum:
        s["enum"] = list(it.enum) + ([] if strict else [None])
    return {**_describe(it), **s}


def _required_inside(node: _Node) -> bool:
    """A required item sits somewhere below this dict (not crossing an array)."""
    return any((c.item is not None and c.item.required)
               or (c.elem is None and (c.item is None or c.item.type != "array") and _required_inside(c))
               for c in node.children.values())


def _render(node: _Node, strict: bool, top: bool = False) -> dict:
    it = node.item
    if node.elem is not None or (it is not None and it.type == "array"):
        out = {**_describe(it), "type": "array" if strict else ["array", "null"]}
        if node.elem is not None and node.elem.children:
            out["items"] = _render(node.elem, strict)
        return out
    if it is not None and not node.children:
        return _leaf(it, strict)
    props = {k: _render(c, strict) for k, c in node.children.items()}
    required = [k for k, c in node.children.items()
                if (c.item is not None and c.item.required)
                or (c.elem is None and (c.item is None or c.item.type != "array") and _required_inside(c))]
    # loose: an empty "key:" is fine for a dict too, unless something required sits inside it
    nullable = not (strict or top or required)
    out: dict = {**_describe(it), "type": ["object", "null"] if nullable else "object", "properties": props}
    if top:
        props.setdefault("local", {"title": "local", "description": LOCAL_DESCRIPTION, "type": "object"})
    if required:
        out["required"] = required
    out["additionalProperties"] = False
    return out


def to_json_schema(sd: SchemaDef, *, strict: bool, schema_id: str | None = None) -> dict:
    """JSON Schema (Draft 2020-12) for the XAFS metadata.

    strict=True : types are checked (string / number / integer / date) and empty values are errors.
    strict=False: numbers and strings are not told apart and empty values are allowed.
    In both, keys that are not in the schema are errors (except under the top-level "local:"),
    required items must be there, enum values and date strings are checked.

    Only keywords that mean the same in Draft 7 and 2020-12 are used (type, properties, required,
    additionalProperties, items, enum, pattern, anyOf), so editors that only know Draft 7 read it too.
    """
    body = _render(_tree(sd.items), strict, top=True)
    head: dict = {"$schema": JSON_SCHEMA_DIALECT}
    if schema_id:
        head["$id"] = schema_id
    head["title"] = f"XAFS metadata schema ({sd.version}, {'strict' if strict else 'loose'})"
    body["description"] = (f"Generated from {sd.source} by xafs-schema. "
                           + ("Types are checked; empty values are not allowed."
                              if strict else "Numbers and strings are not told apart; empty values are allowed."))
    body["$comment"] = f"version: {sd.version}"
    return {**head, **body}


# ---------------------------------------------------------------- lint (things JSON Schema cannot say)
def _fits(t: str, v: Any) -> bool:
    if v is None or v == "":
        return True
    if t in NUMBER_TYPES:
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t in INTEGER_TYPES:
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "date":
        return isinstance(v, (dt.date, dt.datetime)) or (isinstance(v, str) and bool(DATE_RE.match(v)))
    return True


def lint(sd: SchemaDef) -> list[str]:
    """Look over the Excel definition itself: unknown data types, examples that do not fit the type
    or the enum, duplicate keys, and keys placed under a key that is not a dict or an array."""
    out = [f"重複した Key name（最初の行を使う）: {d}" for d in sd.duplicates]
    for path, it in sd.items.items():
        where = f"{it.sheet}!A{it.row} {it.key}"
        if it.type not in KNOWN_TYPES:
            out.append(f"{where}: 知らないデータ型 {it.type!r}（型は確かめない）")
        elif not _fits(it.type, it.example):
            out.append(f"{where}: 例 {it.example!r} が型 {it.type} に合わない")
        if it.enum and it.example not in (None, "") and str(it.example) not in it.enum:
            out.append(f"{where}: 例 {it.example!r} が Enum ({', '.join(it.enum)}) に無い")
        if it.type not in ("array", ""):
            kids = [p for p in sd.items if p.startswith(path + ".") or p.startswith(path + "[]")]
            if kids:
                out.append(f"{where}: 型 {it.type} なのに下に項目がある（{sd.items[kids[0]].key} など）")
    return out


def write_json_schemas(sd: SchemaDef, out_dir: str | Path, base_url: str | None = None) -> list[Path]:
    """Write xafs-schema.json (loose) and xafs-schema-strict.json (strict) into out_dir."""
    import json

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, strict in ((LOOSE_FILE, False), (STRICT_FILE, True)):
        js = to_json_schema(sd, strict=strict, schema_id=f"{base_url.rstrip('/')}/{name}" if base_url else None)
        p = out_dir / name
        p.write_text(json.dumps(js, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        written.append(p)
    return written
