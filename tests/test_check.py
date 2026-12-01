import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from xafs_schema import check as xc
from xafs_schema.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "example" / "jxs-xafsDB-wg.yml"
MINIMAL = """\
data_info:
  data_depositor: {organization: JASRI, name: Taro}
  contact_name: {organization: JASRI, name: Jiro}
  deposite_time:
    create_time: 2023-02-03
  title: test
facility:
  name: SPring-8
  beamline: BL14B2
sample:
  name: Cu foil
"""


def _write(tmp_path, text, name="metadata-xafs.yml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _paths(probs):
    return {p.path for p in probs}


# ---------------------------------------------------------------- YAML reader
def test_yaml12_scalars():
    d = yaml.load("a: 2023-02-03\nb: 1e6\nc: yes\nd: 011\ne: 0x1F\nf: true\ng: .5\nh: 1_000\ni: 10:30\n",
                  Loader=xc.Yaml12Loader)
    assert d == {"a": "2023-02-03", "b": 1e6, "c": "yes", "d": 11, "e": 31, "f": True, "g": 0.5,
                 "h": "1_000", "i": "10:30"}


def test_yaml12_does_not_touch_safeloader():
    assert yaml.safe_load("a: yes\nb: 2023-02-03") == {"a": True, "b": __import__("datetime").date(2023, 2, 3)}


# ---------------------------------------------------------------- check
@pytest.mark.parametrize("strict", [False, True])
def test_minimal_ok(tmp_path, strict):
    assert xc.check_file(_write(tmp_path, MINIMAL), strict=strict) == []


def test_unquoted_date_is_fine(tmp_path):
    """The old checker needed create_time: "2023-02-03" in quotes (PyYAML made it a date object)."""
    assert "create_time: 2023-02-03" in MINIMAL
    assert xc.check_file(_write(tmp_path, MINIMAL), strict=True) == []


def test_top_level_problems_are_reported(tmp_path):
    """The old checker dropped errors without a path (missing top-level items, unknown top-level keys)."""
    text = MINIMAL.replace("facility:\n  name: SPring-8\n  beamline: BL14B2\n", "") + "facilty: {}\n"
    probs = xc.check_file(_write(tmp_path, text))
    msgs = " ".join(p.message for p in probs)
    assert "'facility' is a required property" in msgs
    assert any(p.path == "facilty" and p.line == 9 for p in probs)


def test_unknown_key_and_local(tmp_path):
    text = MINIMAL + "  colour: red\nlocal:\n  anything: {goes: here}\n"
    probs = xc.check_file(_write(tmp_path, text))
    assert _paths(probs) == {"sample.colour"}
    assert probs[0].line == 12


def test_required_inside_dict(tmp_path):
    probs = xc.check_file(_write(tmp_path, MINIMAL.replace("  title: test\n", "")))
    assert [(p.path, p.message) for p in probs] == [("data_info", "'title' is a required property")]


def test_types_strict_and_loose(tmp_path):
    text = MINIMAL.replace("  beamline: BL14B2\n", "  beamline: BL14B2\n  ring:\n    energy: '8'\n    energy_unit:\n")
    p = _write(tmp_path, text)
    assert xc.check_file(p) == []
    assert _paths(xc.check_file(p, strict=True)) == {"facility.ring.energy", "facility.ring.energy_unit"}


def test_enum(tmp_path):
    p = _write(tmp_path, MINIMAL.replace("  title: test\n", "  title: test\n  access_rights: closed\n"))
    probs = xc.check_file(p)
    assert _paths(probs) == {"data_info.access_rights"} and "is not one of" in probs[0].message


def test_dates(tmp_path):
    text = MINIMAL.replace("create_time: 2023-02-03", "create_time: 2023/02/03\n    update_time: 2023-02-30")
    probs = xc.check_file(_write(tmp_path, text))
    by = {p.path: p for p in probs}
    assert by["data_info.deposite_time.create_time"].kind == "schema"
    assert "日付の形" in by["data_info.deposite_time.create_time"].message
    assert by["data_info.deposite_time.update_time"].kind == "date"           # a check done in code


def test_arrays(tmp_path):
    text = MINIMAL + "files:\n  - file:\n      - name: a\n      - nmae: b\n    extension: dat\n"
    probs = xc.check_file(_write(tmp_path, text))
    assert [(p.path, p.line) for p in probs] == [("files[0].file[1].nmae", 15)]


def test_duplicate_keys(tmp_path):
    probs = xc.check_file(_write(tmp_path, MINIMAL + "  name: again\n"))
    assert [(p.kind, p.path, p.line) for p in probs] == [("duplicate", "sample.name", 12)]


def test_unreadable(tmp_path):
    probs = xc.check_file(_write(tmp_path, "a: [1, 2\n"))
    assert [p.kind for p in probs] == ["read"]


def test_json_metadata(tmp_path):
    data = yaml.load(MINIMAL, Loader=xc.Yaml12Loader)
    p = tmp_path / "m.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    assert xc.check_file(p) == []


def test_example_file():
    loose = xc.check_file(EXAMPLE)
    # the example writes reference.identifier.local_identifier as a list; the Excel says string
    assert _paths(loose) == {"reference.identifier.local_identifier"}
    strict = _paths(xc.check_file(EXAMPLE, strict=True))
    assert {"instrument.monochromator.detail.groove_density", "measurement.tune.energy",
            "instrument.monochromator.detail.crystal_plane"} <= strict


def test_old_style_schema_still_readable():
    """release/20230203/*.json (old gen_schema.py) fails on jsonschema >= 4.18 as is; load_schema fixes that."""
    js = xc.load_schema(ROOT / "release" / "20230203" / "xafs-schema-strict.json")
    probs = xc.check_file(EXAMPLE, js)
    assert "measurement.tune.energy" in _paths(probs)


def test_schema_from_excel():
    js = xc.load_schema(ROOT / "release" / "20230203" / "metadata_schema-xafs.xlsx", strict=True)
    bundled = {k: v for k, v in xc.load_schema(strict=True).items() if k != "$id"}
    assert js == bundled


# ---------------------------------------------------------------- command line
def test_cli_exit_status(tmp_path, capsys):
    ok = _write(tmp_path, MINIMAL, "ok.yml")
    ng = _write(tmp_path, MINIMAL.replace("  title: test\n", ""), "ng.yml")
    bad = _write(tmp_path, "a: [\n", "bad.yml")
    assert main(["check", str(ok)]) == 0
    assert main(["check", str(ok), str(ng)]) == 1
    assert main(["check", str(ng), str(bad)]) == 2
    out = tmp_path / "out.json"
    assert main(["check", str(tmp_path / "*.yml"), "--json", str(out)]) == 2      # wildcard expanded
    assert set(json.loads(out.read_text(encoding="utf-8"))) == {str(bad), str(ng), str(ok)}
    assert "NG" in capsys.readouterr().out


def test_cli_export(tmp_path):
    xlsx = ROOT / "release" / "20230203" / "metadata_schema-xafs.xlsx"
    assert main(["export-jsonschema", str(xlsx), "-o", str(tmp_path)]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"xafs-schema.json", "xafs-schema-strict.json"}


def test_old_scripts(tmp_path):
    """check_schema.py and gen_schema.py still work as before (no pip install needed)."""
    r = subprocess.run([sys.executable, str(ROOT / "check_schema.py"), str(EXAMPLE)], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1 and "local_identifier" in r.stdout
    r = subprocess.run([sys.executable, str(ROOT / "gen_schema.py"),
                        str(ROOT / "release" / "20230203" / "metadata_schema-xafs.xlsx")],
                       cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "schema" / "xafs-schema-strict.json").exists()
