import json
from pathlib import Path

import jsonschema
import pytest

from xafs_schema import schema as xs
from xafs_schema.check import SCHEMA_DIR

ROOT = Path(__file__).resolve().parents[1]
XLSX = ROOT / "release" / "20230203" / "metadata_schema-xafs.xlsx"
PUBLISHED = ROOT / "release" / "20230203" / "2020-12"
BASE_URL = "https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/20230203/2020-12"


@pytest.fixture(scope="module")
def sd():
    return xs.load_xlsx(XLSX)


def test_key_to_path():
    arrays = {"@files", "@files@file", "@measurement@detectors"}
    assert xs.key_to_path("@data_info@data_depositor@name") == "data_info.data_depositor.name"
    assert xs.key_to_path("@files@file.name", arrays) == "files[].file[].name"     # "@" after an array
    assert xs.key_to_path("@files.columns.unit", arrays) == "files[].columns[].unit"
    assert xs.key_to_path("@measurement@detectors.hardware@gases", arrays) == "measurement.detectors[].hardware.gases"


def test_load_xlsx(sd):
    assert sd.version == "XAFS.20230203"
    assert len(sd.items) == 254
    assert sum(it.required for it in sd.items.values()) == 9
    assert "files[].file[].name" in sd.items
    assert sd.items["data_info.access_rights"].enum == ["open", "close"]
    assert not sd.duplicates


@pytest.mark.parametrize("strict", [True, False])
def test_valid_json_schema(sd, strict):
    js = xs.to_json_schema(sd, strict=strict)
    jsonschema.Draft202012Validator.check_schema(js)
    # Only keywords that also mean the same in Draft 7 (VS Code's YAML extension may read it as Draft 7)
    jsonschema.Draft7Validator.check_schema(js)
    used = set()

    def walk(s):                    # s is a (sub)schema
        used.update(s)
        for v in (s.get("properties") or {}).values():
            walk(v)
        if isinstance(s.get("items"), dict):
            walk(s["items"])
        for v in s.get("anyOf", []):
            walk(v)

    walk(js)
    assert used <= {"$schema", "$id", "$comment", "title", "description", "examples", "type", "properties",
                    "required", "additionalProperties", "items", "enum", "pattern", "anyOf"}


def test_structure(sd):
    js = xs.to_json_schema(sd, strict=True)
    p = js["properties"]
    assert js["required"] == ["data_info", "facility", "sample"]
    assert js["additionalProperties"] is False
    assert p["local"]["type"] == "object" and "additionalProperties" not in p["local"]
    assert set(p["data_info"]["required"]) == {"data_depositor", "contact_name", "deposite_time", "title"}
    files = p["files"]
    assert files["type"] == "array"
    assert files["items"]["properties"]["file"]["items"]["properties"]["name"]["type"] == "string"
    assert p["facility"]["properties"]["ring"]["properties"]["energy"]["type"] == "number"
    assert p["files"]["items"]["properties"]["headerlines"]["type"] == "integer"
    create = p["data_info"]["properties"]["deposite_time"]["properties"]["create_time"]
    assert create["pattern"] == xs.DATE_PATTERN


def test_loose(sd):
    js = xs.to_json_schema(sd, strict=False)
    p = js["properties"]
    assert p["facility"]["properties"]["ring"]["properties"]["energy"]["type"] == ["string", "number", "null"]
    assert p["data_info"]["properties"]["access_rights"]["enum"] == ["open", "close", None]
    assert p["files"]["type"] == ["array", "null"]
    assert p["data_info"]["type"] == "object"                      # something required inside
    assert p["instrument"]["properties"]["monochromator"]["type"] == ["object", "null"]


def test_date_pattern():
    ok = ["2023-02-03", "2023-02-03 10:30", "2023-02-03 10:30:00", "2023-02-03T10:30:00.5",
          "2023-02-03T10:30:00+09:00", "2023-02-03T10:30:00Z"]
    ng = ["2023/02/03", "2023-2-3", "2023-13-01", "2023-02-03 25:00", "20230203", "yesterday"]
    assert all(xs.DATE_RE.match(v) for v in ok)
    assert not any(xs.DATE_RE.match(v) for v in ng)


def test_lint(sd):
    warns = xs.lint(sd)
    assert any("retarding_voltage_unit" in w and "double" in w for w in warns)
    assert any("spatial_resolution_unit" in w for w in warns)


@pytest.mark.parametrize("name,strict", [(xs.LOOSE_FILE, False), (xs.STRICT_FILE, True)])
def test_published_and_bundled_are_up_to_date(sd, name, strict):
    """release/20230203/2020-12/ and the copy in the package are what the Excel gives today."""
    want = xs.to_json_schema(sd, strict=strict, schema_id=f"{BASE_URL}/{name}")
    assert json.loads((PUBLISHED / name).read_text(encoding="utf-8")) == want
    assert json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8")) == want
