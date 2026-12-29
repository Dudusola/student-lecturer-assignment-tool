"""Regression cases using synthetic records only."""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from utils import assigner, service
from utils.file_reader import DataError, read_table
from utils.matcher import similarity_matrix


def person(i, field="AI"):
    return {"name": f"Student {i}", "matric": str(i), "field": field}


def lecturer(i, capacity=None, field="Artificial Intelligence"):
    return {"name": f"Lecturer {i}", "capacity": capacity, "field": field}


def test_uneven_capacity_places_all_students():
    result = service.run_assign([person(i) for i in range(40)],
                                [lecturer(i, 40 if i == 0 else 1) for i in range(10)])
    assert all(result["assignments"])
    assert sum(x == "Lecturer 0" for x in result["assignments"]) == 31
    assert all(result["assignments"].count(name) <= cap for name, cap in result["caps"].items())


def test_threshold_with_no_fields_leaves_everyone_unplaced():
    result = service.run_assign([person(1)], [lecturer(1, field="")], min_score=.95)
    assert result["assignments"] == [""]
    assert result["scores"] == [[None]]


def test_threshold_respects_exact_scores_and_nulls():
    result = service.run_assign([person(1, ""), person(2)], [lecturer(1, 2)], min_score=1)
    assert result["assignments"] == ["", "Lecturer 1"]
    assert result["scores"] == [[None], [1.0]]
    json.dumps(result, allow_nan=False)


def test_missing_fields_are_not_weak_matches():
    result = service.run_assign([person(1, ""), person(2)], [lecturer(1, 2)])
    assert result["scores"][0] == [None]
    assert all(result["assignments"])


def test_random_mode_ignores_minimum():
    result = service.run_assign([person(1, "")], [lecturer(1, field="")], mode="random", min_score=1)
    assert result["assignments"] == ["Lecturer 1"]


@pytest.mark.parametrize("capacity", [0, -1, 2.9, "bad", "Infinity", 2001, "1e2"])
def test_invalid_capacity_rejected(capacity):
    with pytest.raises(DataError, match="Capacity"):
        service.run_assign([person(1)], [lecturer(1, capacity)])
    with pytest.raises(DataError, match="Capacity"):
        service.run_assign([person(1)], [lecturer(1)], global_max=capacity)


@pytest.mark.parametrize("key", ["name", "matric"])
def test_missing_student_identity_rejected(key):
    student = person(1)
    student[key] = ""
    with pytest.raises(DataError, match="Missing"):
        service.run_assign([student], [lecturer(1)])


def test_duplicate_identifiers_case_insensitive():
    a, b = person(1), person(2)
    a["matric"], b["matric"] = "CSC/001", "csc/001"
    with pytest.raises(DataError, match="Duplicate"):
        service.run_assign([a, b], [lecturer(1)])


def test_single_column_csv():
    frame = read_table("lecturers.csv", b"Name\nAlice\nBob\n")
    assert frame.to_dict("list") == {"Name": ["Alice", "Bob"]}


@pytest.mark.parametrize("sep", [",", ";", "\t"])
def test_supported_csv_delimiters(sep):
    frame = read_table("students.csv", f"Name{sep}Matric\nAlice{sep}001\n".encode())
    assert frame.iloc[0].tolist() == ["Alice", "001"]


def test_ambiguous_acronym_not_forced_to_any_expansion():
    result = similarity_matrix(["AI"], ["Artificial Intelligence", "Applied Informatics"])
    assert result.max() < .75
    reordered = similarity_matrix(["AI"], ["Applied Informatics", "Artificial Intelligence"])
    np.testing.assert_allclose(result, reordered[:, ::-1])


def test_acronym_stable_across_hash_seeds():
    code = "from utils.matcher import similarity_matrix; print(similarity_matrix(['AI'], ['Artificial Intelligence','Applied Informatics']).tolist())"
    results = [subprocess.check_output([sys.executable, "-c", code], env={**os.environ, "PYTHONHASHSEED": str(seed)}) for seed in [1, 4]]
    assert results[0] == results[1]


def test_matrix_budget_fails_explicitly_without_silent_truncation(monkeypatch):
    monkeypatch.setattr(assigner, "MAX_COST_CELLS", 5)
    with pytest.raises(ValueError, match="too many allocation combinations"):
        service.run_assign([person(i) for i in range(4)], [lecturer(1, 4)])


@pytest.mark.parametrize("threshold", [-1, 1.1, float("nan"), "invalid"])
def test_invalid_threshold_rejected(threshold):
    with pytest.raises(DataError, match="Minimum match"):
        service.run_assign([person(1)], [lecturer(1)], min_score=threshold)
