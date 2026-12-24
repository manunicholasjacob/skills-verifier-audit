#!/usr/bin/env python3
"""Validate produced artifacts against a declared output contract.

Reads a contract JSON file describing every artifact the task asked for, then
checks each one: it exists, it parses, it has the required keys or columns with
the required spelling, its values have the required types and numeric
formatting, and it has no missing cells where none are allowed.

Exit code 0 when every check passes, 1 when any check fails, 2 on a malformed
contract. Failures print the exact artifact, the exact field, and what was
expected versus what was found.

Usage:
    python3 check_deliverable.py contract.json
    python3 check_deliverable.py contract.json --quiet   # only print failures

Contract format: see CONTRACT.md next to this script.
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import sys

SCI_RE = re.compile(r"^[+-]?\d*\.?\d+[eE][+-]?\d+$")
THOUSANDS_RE = re.compile(r"^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$")

results: list[tuple[bool, str]] = []


def check(ok: bool, message: str) -> bool:
    results.append((bool(ok), message))
    return bool(ok)


def is_number(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return not (isinstance(value, float) and math.isnan(value))
    try:
        float(str(value).strip())
        return True
    except (TypeError, ValueError):
        return False


def type_ok(value, expected: str) -> bool:
    expected = expected.lower()
    if expected in ("number", "num", "float"):
        return is_number(value)
    if expected in ("int", "integer"):
        if isinstance(value, bool):
            return False
        if isinstance(value, int):
            return True
        try:
            f = float(str(value).strip())
        except (TypeError, ValueError):
            return False
        return f.is_integer()
    if expected in ("str", "string", "text"):
        return isinstance(value, str) or value is not None
    if expected in ("bool", "boolean"):
        return isinstance(value, bool) or str(value).strip().lower() in ("true", "false", "0", "1")
    if expected in ("array", "list"):
        return isinstance(value, list)
    if expected in ("object", "dict"):
        return isinstance(value, dict)
    if expected == "null":
        return value is None
    return True


def decimals_ok(raw: str, want: int) -> bool:
    raw = str(raw).strip()
    if raw == "":
        return False
    if SCI_RE.match(raw):
        return False
    if "." not in raw:
        return want == 0
    return len(raw.split(".", 1)[1]) == want


def load_contract(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            contract = json.load(fh)
    except FileNotFoundError:
        print(f"contract not found: {path}")
        sys.exit(2)
    except json.JSONDecodeError as exc:
        print(f"contract is not valid JSON: {exc}")
        sys.exit(2)
    if not isinstance(contract, dict) or "artifacts" not in contract:
        print("contract must be an object with an 'artifacts' list")
        sys.exit(2)
    if not isinstance(contract["artifacts"], list) or not contract["artifacts"]:
        print("contract 'artifacts' must be a non-empty list")
        sys.exit(2)
    return contract


def check_json(path: str, spec: dict) -> None:
    tag = os.path.basename(path)
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        check(False, f"{tag}: not valid JSON -> {exc}")
        return
    except OSError as exc:
        check(False, f"{tag}: unreadable -> {exc}")
        return
    check(True, f"{tag}: parses as JSON")

    want_top = spec.get("top_level")
    if want_top:
        actual = "array" if isinstance(data, list) else "object" if isinstance(data, dict) else type(data).__name__
        check(actual == want_top, f"{tag}: top level is {actual}, contract wants {want_top}")

    if isinstance(data, dict):
        keys = set(data.keys())
        for key in spec.get("required_keys", []):
            check(key in keys, f"{tag}: required key '{key}'" + ("" if key in keys else f" MISSING (present: {sorted(keys)[:12]})"))
        if spec.get("forbid_extra_keys") and spec.get("required_keys"):
            extra = keys - set(spec["required_keys"])
            check(not extra, f"{tag}: no unexpected top-level keys" + (f" (found extra: {sorted(extra)})" if extra else ""))
        for key, want in (spec.get("key_types") or {}).items():
            if key in data:
                check(type_ok(data[key], want), f"{tag}: key '{key}' has type {want}" + ("" if type_ok(data[key], want) else f" (got {type(data[key]).__name__}: {str(data[key])[:40]})"))

    records = data if isinstance(data, list) else data.get(spec["records_at"]) if spec.get("records_at") else None
    if isinstance(records, list):
        if spec.get("min_records") is not None:
            check(len(records) >= spec["min_records"], f"{tag}: has >= {spec['min_records']} records (got {len(records)})")
        if spec.get("max_records") is not None:
            check(len(records) <= spec["max_records"], f"{tag}: has <= {spec['max_records']} records (got {len(records)})")
        req = spec.get("record_required_keys", [])
        if req and records:
            bad = []
            for i, rec in enumerate(records):
                if not isinstance(rec, dict):
                    bad.append((i, "not an object"))
                    continue
                missing = [k for k in req if k not in rec]
                if missing:
                    bad.append((i, f"missing {missing}"))
            check(not bad, f"{tag}: every record has {req}" + (f" -> {len(bad)} bad record(s), first: index {bad[0][0]} {bad[0][1]}" if bad else ""))


def read_csv_rows(path: str, delimiter: str):
    with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as fh:
        return list(csv.reader(fh, delimiter=delimiter))


def check_csv(path: str, spec: dict) -> None:
    tag = os.path.basename(path)
    delimiter = spec.get("delimiter", ",")
    try:
        rows = read_csv_rows(path, delimiter)
    except OSError as exc:
        check(False, f"{tag}: unreadable -> {exc}")
        return
    if not rows:
        check(False, f"{tag}: file is empty")
        return
    check(True, f"{tag}: parses as delimited text (delimiter={delimiter!r})")

    header = [h.strip() for h in rows[0]]
    body = rows[1:]

    req_cols = spec.get("required_columns", [])
    if req_cols:
        missing = [c for c in req_cols if c not in header]
        check(not missing, f"{tag}: required columns present" + (f" -> MISSING {missing}; header is {header}" if missing else ""))
        if spec.get("exact_columns"):
            check(header == list(req_cols), f"{tag}: header matches contract exactly" + ("" if header == list(req_cols) else f" -> got {header}, want {list(req_cols)}"))

    if spec.get("min_rows") is not None:
        check(len(body) >= spec["min_rows"], f"{tag}: has >= {spec['min_rows']} data rows (got {len(body)})")
    if spec.get("max_rows") is not None:
        check(len(body) <= spec["max_rows"], f"{tag}: has <= {spec['max_rows']} data rows (got {len(body)})")

    width_bad = [i + 2 for i, r in enumerate(body) if r and len(r) != len(header)]
    check(not width_bad, f"{tag}: every row has {len(header)} fields" + (f" -> ragged rows at lines {width_bad[:5]}" if width_bad else ""))

    idx = {name: i for i, name in enumerate(header)}

    def column(name):
        i = idx.get(name)
        if i is None:
            return []
        return [(r[i] if i < len(r) else "") for r in body if r]

    if spec.get("no_missing"):
        offenders = []
        cols = req_cols or header
        for name in cols:
            if name not in idx:
                continue
            for lineno, value in enumerate(column(name), start=2):
                if value is None or str(value).strip() == "":
                    offenders.append((name, lineno))
                    break
        check(not offenders, f"{tag}: no empty cells" + (f" -> first empties: {offenders[:4]}" if offenders else ""))

    for name, want in (spec.get("column_types") or {}).items():
        if name not in idx:
            continue
        bad = [(lineno, v) for lineno, v in enumerate(column(name), start=2) if str(v).strip() != "" and not type_ok(v, want)]
        check(not bad, f"{tag}: column '{name}' is {want}" + (f" -> {len(bad)} bad, first at line {bad[0][0]}: {bad[0][1]!r}" if bad else ""))

    for name, want in (spec.get("decimals") or {}).items():
        if name not in idx:
            continue
        bad = [(lineno, v) for lineno, v in enumerate(column(name), start=2) if str(v).strip() != "" and not decimals_ok(v, want)]
        check(not bad, f"{tag}: column '{name}' formatted to {want} decimals" + (f" -> {len(bad)} bad, first at line {bad[0][0]}: {bad[0][1]!r}" if bad else ""))

    if spec.get("forbid_scientific"):
        bad = []
        for name in (req_cols or header):
            if name not in idx:
                continue
            for lineno, v in enumerate(column(name), start=2):
                if SCI_RE.match(str(v).strip()):
                    bad.append((name, lineno, v))
                    break
        check(not bad, f"{tag}: no scientific notation" + (f" -> {bad[:3]}" if bad else ""))

    if spec.get("forbid_thousands_sep"):
        bad = []
        for name in (req_cols or header):
            if name not in idx:
                continue
            for lineno, v in enumerate(column(name), start=2):
                if THOUSANDS_RE.match(str(v).strip()):
                    bad.append((name, lineno, v))
                    break
        check(not bad, f"{tag}: no thousands separators in numbers" + (f" -> {bad[:3]}" if bad else ""))

    key = spec.get("unique_key")
    if key and key in idx:
        vals = [v for v in column(key)]
        dupes = {v for v in vals if vals.count(v) > 1}
        check(not dupes, f"{tag}: '{key}' is unique" + (f" -> duplicates: {sorted(dupes)[:5]}" if dupes else ""))


def check_xlsx(path: str, spec: dict) -> None:
    tag = os.path.basename(path)
    try:
        import openpyxl
    except ImportError:
        check(True, f"{tag}: exists (openpyxl not installed, structural checks skipped)")
        return
    try:
        wb = openpyxl.load_workbook(path, data_only=False)
    except Exception as exc:
        check(False, f"{tag}: unreadable as xlsx -> {exc}")
        return
    check(True, f"{tag}: opens as a workbook")
    for sheet in spec.get("required_sheets", []):
        check(sheet in wb.sheetnames, f"{tag}: sheet '{sheet}' present" + ("" if sheet in wb.sheetnames else f" (sheets: {wb.sheetnames})"))
    cells = spec.get("required_nonempty_cells") or {}
    for sheet, refs in cells.items():
        if sheet not in wb.sheetnames:
            continue
        ws = wb[sheet]
        for ref in refs:
            value = ws[ref].value
            check(value is not None and str(value).strip() != "", f"{tag}[{sheet}]!{ref} is non-empty" + ("" if value not in (None, "") else " -> empty"))
    wb.close()


def check_text(path: str, spec: dict) -> None:
    tag = os.path.basename(path)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        check(False, f"{tag}: unreadable -> {exc}")
        return
    stripped = text.strip()
    if spec.get("non_empty", True):
        check(bool(stripped), f"{tag}: is non-empty")
    if spec.get("must_match"):
        pattern = spec["must_match"]
        check(re.search(pattern, stripped) is not None, f"{tag}: matches /{pattern}/" + ("" if re.search(pattern, stripped) else f" -> content starts: {stripped[:60]!r}"))
    for needle in spec.get("must_contain", []):
        check(needle in text, f"{tag}: contains {needle!r}")
    for needle in spec.get("must_not_contain", []):
        check(needle not in text, f"{tag}: does not contain {needle!r}")
    if spec.get("max_lines") is not None:
        n = len(stripped.splitlines())
        check(n <= spec["max_lines"], f"{tag}: has <= {spec['max_lines']} lines (got {n})")


def check_artifact(spec: dict) -> None:
    path = spec.get("path")
    if not path:
        check(False, "contract entry has no 'path'")
        return
    tag = os.path.basename(path)

    if not os.path.exists(path):
        parent = os.path.dirname(path) or "."
        hint = ""
        if os.path.isdir(parent):
            siblings = sorted(os.listdir(parent))[:10]
            hint = f" (directory {parent} contains: {siblings})"
        check(False, f"{tag}: MISSING at exact path {path}{hint}")
        return
    check(True, f"{tag}: exists at {path}")

    size = os.path.getsize(path)
    min_bytes = spec.get("min_bytes", 1)
    check(size >= min_bytes, f"{tag}: size {size} B >= {min_bytes} B")
    if size == 0:
        return

    fmt = (spec.get("format") or os.path.splitext(path)[1].lstrip(".")).lower()
    if fmt in ("json", "geojson"):
        check_json(path, spec)
    elif fmt in ("csv", "tsv"):
        if fmt == "tsv":
            spec = dict(spec)
            spec.setdefault("delimiter", "\t")
        check_csv(path, spec)
    elif fmt in ("xlsx", "xlsm"):
        check_xlsx(path, spec)
    elif fmt in ("txt", "text", "md", "yaml", "yml"):
        check_text(path, spec)
    elif fmt == "exists":
        pass
    else:
        check(True, f"{tag}: present (no structural checker for format '{fmt}')")


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    quiet = "--quiet" in argv
    contract = load_contract(argv[1])

    for spec in contract["artifacts"]:
        if not isinstance(spec, dict):
            check(False, f"contract entry is not an object: {spec!r}")
            continue
        check_artifact(spec)

    failures = [m for ok, m in results if not ok]
    passes = [m for ok, m in results if ok]

    if not quiet:
        for message in passes:
            print(f"  PASS  {message}")
    for message in failures:
        print(f"  FAIL  {message}")

    print()
    print(f"{len(passes)} passed, {len(failures)} failed, {len(results)} checks total")
    if failures:
        print("\nThe deliverable does not satisfy the contract. Fix the artifact, not the contract,")
        print("unless the contract misquotes the task statement.")
        return 1
    print("Deliverable satisfies the declared contract.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
