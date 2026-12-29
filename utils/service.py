"""The app's operations, called from the browser through Pyodide (see web/app.js).

Everything takes and returns plain JSON-able values or bytes. Heavy modules are imported
inside the functions that need them so the browser can download them on demand.
"""
import json
import math

import pandas as pd

from utils.file_reader import MAX_ROWS, DataError, detect_column, read_table, parse_capacity

MAX_LECTURERS = 300
MAX_TEXT = 200


def _table_payload(df: pd.DataFrame) -> dict:
    cols = list(df.columns)
    found = {}
    for kind in ("name", "matric", "field", "capacity"):
        found[kind] = detect_column(cols, kind, exclude=[v for v in found.values() if v])
    return {"columns": cols, "rows": df.values.tolist(), "detected": found}


def read_upload(filename: str, data) -> dict:
    data = data.to_bytes() if hasattr(data, "to_bytes") else bytes(data)  # JS Uint8Array or bytes
    return _table_payload(read_table(str(filename), data))


def sample() -> dict:
    from utils import samples
    return {"students": _table_payload(samples.sample_students()),
            "lecturers": _table_payload(samples.sample_lecturers())}


def template(kind: str, fmt: str) -> bytes:
    from utils import samples
    if kind not in ("students", "lecturers") or fmt not in ("csv", "xlsx", "docx"):
        raise DataError("Unknown template.")
    return samples.template(kind, fmt)


def _text(v) -> str:
    return str(v if v is not None else "").strip()[:MAX_TEXT]


def run_assign(students: list, lecturers: list, mode="smart", global_max=None, min_score=0.0) -> dict:
    from utils.assigner import assign

    if not 1 <= len(students) <= MAX_ROWS or not 1 <= len(lecturers) <= MAX_LECTURERS:
        raise DataError(f"Need 1–{MAX_ROWS} students and 1–{MAX_LECTURERS} lecturers.")
    s = pd.DataFrame({"name": [_text(x.get("name")) for x in students],
                      "matric": [_text(x.get("matric")) for x in students],
                      "field": [_text(x.get("field")) for x in students]})
    caps = [parse_capacity(x.get("capacity")) for x in lecturers]
    l = pd.DataFrame({"name": [_text(x.get("name")) for x in lecturers],
                      "field": [_text(x.get("field")) for x in lecturers],
                      "capacity": caps})
    for df, col, what in ((s, "name", "student names"), (s, "matric", "matric numbers"), (l, "name", "lecturer names")):
        if (df[col] == "").any():
            raise DataError(f"Missing {what}. Complete every row before allocating.")
        if df is s and col == "name":
            continue  # different people can share a name; matric numbers identify students
        dups = df.loc[df[col].str.casefold().duplicated(), col].unique()
        if len(dups):
            raise DataError(f"Duplicate {what}: {', '.join(dups[:5])}")
    if mode not in ("smart", "random"):
        raise DataError("Unknown allocation mode.")
    try:
        threshold = float(min_score)
    except (TypeError, ValueError) as exc:
        raise DataError("Minimum match must be between 0 and 100%.") from exc
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise DataError("Minimum match must be between 0 and 100%.")
    r = assign(s, l, mode, parse_capacity(global_max), threshold)
    return {
        "assignments": r["table"]["lecturer"].tolist(),  # index-aligned with `students`
        "caps": r["caps"],
        "has_fields": r["has_fields"],
        "scores": r["scores"].astype(object).where(r["scores"].notna(), None).values.tolist(),  # student x lecturer, for re-scoring hand edits
    }


def export(fmt: str, rows: list) -> bytes:
    from utils import reports
    if fmt not in reports.FORMATS or not 1 <= len(rows) <= MAX_ROWS:
        raise DataError("Nothing to export.")
    keys = ("name", "matric", "field", "lecturer", "lecturer_field", "match")
    table = pd.DataFrame([{**{k: _text(r.get(k)) for k in keys}, "score": r.get("score")} for r in rows])
    return reports.build(fmt, table)


def run_assign_json(payload: str) -> dict:
    """Deserialize browser inputs without ambiguous JavaScript null proxies."""
    return run_assign(**json.loads(payload))


def export_json(fmt: str, payload: str) -> bytes:
    """Use JSON for nullable export values crossing the browser boundary."""
    return export(fmt, json.loads(payload))
