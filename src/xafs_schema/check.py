"""Check XAFS metadata (YAML or JSON) against the JSON Schema.

    from xafs_schema import check

    problems = check.check_file("example/jxs-xafsDB-wg.yml", strict=False)
    for p in problems:
        print(p.where(), p.message)

What is checked:
  1. JSON Schema (Draft 2020-12, jsonschema package): keys, required items, types, enum, date strings.
     This is the same schema that VS Code's YAML extension uses.
  2. Checks in code, for what JSON Schema cannot say:
     - duplicate keys in a YAML mapping (the YAML reader would silently keep only the last one)
     - dates that look right but do not exist (2023-02-30)

YAML is read the way VS Code's YAML extension reads it (YAML 1.2 core schema):
  create_time: 2023-02-03   -> the string "2023-02-03" (YAML 1.1 / plain PyYAML: a date object)
  energy: 1e6               -> the number 1000000.0      (plain PyYAML: the string "1e6")
  access_rights: yes / no / on / off -> strings          (plain PyYAML: True / False)
  crystal_plane: 011        -> 11                         (plain PyYAML: 9, octal)
"""
from __future__ import annotations

import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from . import schema as xs

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"


# ---------------------------------------------------------------- YAML 1.2 core schema reader
class Yaml12Loader(yaml.SafeLoader):
    """SafeLoader with the YAML 1.2 core schema scalars (what VS Code's YAML extension uses)."""


Yaml12Loader.yaml_implicit_resolvers = {
    ch: [(tag, rx) for tag, rx in resolvers
         if tag not in ("tag:yaml.org,2002:bool", "tag:yaml.org,2002:int",
                        "tag:yaml.org,2002:float", "tag:yaml.org,2002:timestamp")]
    for ch, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
Yaml12Loader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))
Yaml12Loader.add_implicit_resolver(
    "tag:yaml.org,2002:int", re.compile(r"^(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$"), list("-+0123456789"))
Yaml12Loader.add_implicit_resolver(
    "tag:yaml.org,2002:float",
    re.compile(r"^(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?"
               r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$"),
    list("-+0123456789."))


def _construct_bool(loader, node):
    return loader.construct_scalar(node).lower() == "true"


def _construct_int(loader, node):
    v = loader.construct_scalar(node)
    if v.startswith("0o"):
        return int(v[2:], 8)
    if v.startswith("0x"):
        return int(v[2:], 16)
    return int(v, 10)


def _construct_float(loader, node):
    v = loader.construct_scalar(node).lower()
    if v.endswith(".inf"):
        return float("-inf") if v.startswith("-") else float("inf")
    if v == ".nan":
        return float("nan")
    return float(v)


Yaml12Loader.add_constructor("tag:yaml.org,2002:bool", _construct_bool)
Yaml12Loader.add_constructor("tag:yaml.org,2002:int", _construct_int)
Yaml12Loader.add_constructor("tag:yaml.org,2002:float", _construct_float)


# ---------------------------------------------------------------- problems
@dataclass
class Problem:
    kind: str            # schema / duplicate / date / read
    path: str            # data_info.deposite_time.create_time, files[0].file[1].name ("" = top)
    message: str
    line: int | None = None
    file: str = ""

    def where(self) -> str:
        loc = f"{self.file}:{self.line}" if self.line else self.file
        return f"{loc} [{self.path or '(top)'}]"


def format_path(parts) -> str:
    out = ""
    for p in parts:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out


def _node_lines(node, path=(), lines=None, dups=None):
    """Walk the composed YAML: {path tuple: line} and duplicate keys [(path, line)]."""
    if lines is None:
        lines, dups = {}, []
    lines[path] = node.start_mark.line + 1
    if isinstance(node, yaml.MappingNode):
        seen = set()
        for k, v in node.value:
            key = k.value
            if key in seen:
                dups.append(((*path, key), k.start_mark.line + 1))
            seen.add(key)
            lines[(*path, key)] = k.start_mark.line + 1
            _node_lines(v, (*path, key), lines, dups)
            lines[(*path, key)] = k.start_mark.line + 1
    elif isinstance(node, yaml.SequenceNode):
        for i, v in enumerate(node.value):
            _node_lines(v, (*path, i), lines, dups)
    return lines, dups


def load_metadata(path: str | Path) -> tuple[Any, dict, list]:
    """Read YAML (1.2 core) or JSON. Returns (data, {path tuple: line}, [(dup path, line)])."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        return json.loads(text), {}, []
    node = yaml.compose(text, Loader=Yaml12Loader)
    lines, dups = _node_lines(node) if node is not None else ({}, [])
    return yaml.load(text, Loader=Yaml12Loader), lines, dups


# ---------------------------------------------------------------- schema
def bundled_schema_path(strict: bool) -> Path:
    return SCHEMA_DIR / (xs.STRICT_FILE if strict else xs.LOOSE_FILE)


def _drop_fragment_ids(s: Any) -> Any:
    """Schemas made by the old gen_schema.py put "$id": "#/key/..." on every subschema. Since
    jsonschema 4.18 such an $id changes the base of "$ref": "#/definitions/..." and the lookup fails,
    so these $id are dropped (they carry no meaning for validation)."""
    if isinstance(s, dict):
        return {k: _drop_fragment_ids(v) for k, v in s.items()
                if not (k == "$id" and isinstance(v, str) and v.startswith("#"))}
    if isinstance(s, list):
        return [_drop_fragment_ids(v) for v in s]
    return s


def load_schema(src: str | Path | None = None, *, strict: bool = False) -> dict:
    """JSON Schema from a .json file, a URL, or an Excel definition (.xlsx, made on the fly).
    Default: the bundled schema of the latest release. Old-style schemas (release/20230203/*.json)
    are read too."""
    if src is None:
        src = bundled_schema_path(strict)
    s = str(src)
    if re.match(r"^https?://", s):
        import urllib.request

        with urllib.request.urlopen(s, timeout=30) as f:
            return _drop_fragment_ids(json.load(f))
    p = Path(s)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        return xs.to_json_schema(xs.load_xlsx(p), strict=strict)
    return _drop_fragment_ids(json.loads(p.read_text(encoding="utf-8")))


def _date_paths(js: dict) -> list[tuple]:
    """Paths (with "*" for array elements) of the date items in the schema (pattern = DATE_PATTERN)."""
    out = []

    def walk(s, path):
        if not isinstance(s, dict):
            return
        if s.get("pattern") == xs.DATE_PATTERN or any(
                isinstance(a, dict) and a.get("pattern") == xs.DATE_PATTERN for a in s.get("anyOf", [])):
            out.append(path)
        for k, v in (s.get("properties") or {}).items():
            walk(v, (*path, k))
        if isinstance(s.get("items"), dict):
            walk(s["items"], (*path, "*"))

    walk(js, ())
    return out


def _values(data, pattern, prefix=()):
    if not pattern:
        yield prefix, data
        return
    head, rest = pattern[0], pattern[1:]
    if head == "*":
        if isinstance(data, list):
            for i, v in enumerate(data):
                yield from _values(v, rest, (*prefix, i))
    elif isinstance(data, dict) and head in data:
        yield from _values(data[head], rest, (*prefix, head))


def _real_date(v: str) -> str | None:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?", v)
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups()[:3])
    try:
        dt.date(y, mo, d)
    except ValueError as ex:
        return f"{v!r} は存在しない日付（{ex}）"
    return None


# ---------------------------------------------------------------- check
def check_data(data: Any, js: dict, lines: dict | None = None, dups: list | None = None,
               file: str = "") -> list[Problem]:
    import jsonschema

    lines = lines or {}

    def line_of(parts) -> int | None:
        parts = tuple(parts)
        while parts and parts not in lines:
            parts = parts[:-1]
        return lines.get(parts)

    cls = jsonschema.validators.validator_for(js, default=jsonschema.Draft202012Validator)
    validator = cls(js)
    probs = []
    for err in sorted(validator.iter_errors(data), key=lambda e: [str(x) for x in e.absolute_path]):
        parts = list(err.absolute_path)
        msg = err.message
        if err.validator == "anyOf" and isinstance(err.instance, str):
            msg = f"{err.instance!r} は日付の形（2023-02-03 / 2023-02-03 10:30:00 など）でない"
        elif err.validator == "anyOf":
            msg = f"{err.instance!r} は日付（文字列）でない"
        elif err.validator == "pattern" and err.schema.get("pattern") == xs.DATE_PATTERN:
            msg = f"{err.instance!r} は日付の形（2023-02-03 / 2023-02-03 10:30:00 など）でない"
        elif err.validator == "additionalProperties":
            extra = sorted(set(err.instance) - set(err.schema.get("properties", {})), key=str)
            for k in extra:
                probs.append(Problem("schema", format_path([*parts, k]),
                                     f"スキーマに無いキー {k!r}（独自の項目は local: の下へ）",
                                     line_of([*parts, k]), file))
            continue
        probs.append(Problem("schema", format_path(parts), msg, line_of(parts), file))
    for p, ln in dups or []:
        probs.append(Problem("duplicate", format_path(p), f"キー {p[-1]!r} が重なっている（後のほうだけが読まれる）",
                             ln, file))
    for pattern in _date_paths(js):
        for parts, v in _values(data, pattern):
            if isinstance(v, str) and xs.DATE_RE.match(v):
                why = _real_date(v)
                if why:
                    probs.append(Problem("date", format_path(parts), why, line_of(parts), file))
    return probs


def check_file(path: str | Path, js: dict | None = None, *, strict: bool = False) -> list[Problem]:
    js = js if js is not None else load_schema(strict=strict)
    try:
        data, lines, dups = load_metadata(path)
    except (OSError, ValueError, yaml.YAMLError) as ex:
        return [Problem("read", "", f"読めない: {ex}", None, str(path))]
    return check_data(data, js, lines, dups, file=str(path))
