"""Acceptance tests for the industry tag dictionary.

Run: python -m pytest -q
The last three tests are negative controls: they corrupt a copy of the
dictionary and assert that scripts/validate_tags.py turns red, so a green
suite cannot be produced by an always passing validator.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data" / "industry_tags.json"
VALIDATOR = ROOT / "scripts" / "validate_tags.py"


@pytest.fixture(scope="module")
def payload():
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def tags(payload):
    return payload["tags"]


def run_validator(path):
    return subprocess.run(
        [sys.executable, str(VALIDATOR), str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def test_json_file_parses(payload):
    assert isinstance(payload, dict)
    assert payload["reference"].startswith("GB/T 4754")
    assert payload["tags"], "tags must not be empty"


def test_tag_count_within_80_and_120(tags):
    assert 80 <= len(tags) <= 120
    assert len(tags) == 110


def test_declared_count_matches_actual(payload, tags):
    assert payload["count"] == len(tags)


def test_hierarchy_depth_is_at_most_three(tags):
    assert max(t["level"] for t in tags) <= 3
    counts = {}
    for tag in tags:
        counts[tag["level"]] = counts.get(tag["level"], 0) + 1
    assert counts == {1: 12, 2: 58, 3: 40}


def test_every_tag_has_national_code(tags):
    for tag in tags:
        assert isinstance(tag["gb_code"], str) and tag["gb_code"].strip(), tag["code"]


def test_national_code_shape_by_level(tags):
    for tag in tags:
        gb = tag["gb_code"]
        if tag["level"] == 1:
            assert len(gb) == 1 and gb.isalpha() and "A" <= gb <= "T", gb
        elif tag["level"] == 2:
            assert len(gb) == 2 and gb.isdigit(), gb
        else:
            assert len(gb) == 3 and gb.isdigit(), gb


def test_parent_codes_all_exist(tags):
    by_code = {t["code"]: t for t in tags}
    for tag in tags:
        if tag["level"] == 1:
            assert tag["parent_code"] is None
        else:
            assert tag["parent_code"] in by_code, tag["code"]


def test_parent_is_exactly_one_level_up(tags):
    by_code = {t["code"]: t for t in tags}
    for tag in tags:
        if tag["level"] > 1:
            assert by_code[tag["parent_code"]]["level"] == tag["level"] - 1


def test_no_cycles_and_every_path_reaches_a_root(tags):
    by_code = {t["code"]: t for t in tags}
    for tag in tags:
        seen = set()
        cur = tag
        while cur["level"] > 1:
            assert cur["code"] not in seen
            seen.add(cur["code"])
            cur = by_code[cur["parent_code"]]
        assert cur["level"] == 1


def test_codes_and_gb_codes_are_unique(tags):
    assert len({t["code"] for t in tags}) == len(tags)
    assert len({t["gb_code"] for t in tags}) == len(tags)
    assert len({t["name"] for t in tags}) == len(tags)


def test_division_code_falls_in_section_range(tags, payload):
    ranges = {
        "C": (13, 43), "I": (63, 65), "J": (66, 69), "L": (71, 72),
        "M": (73, 75), "R": (85, 90), "Q": (83, 84), "F": (51, 52),
        "H": (61, 62), "G": (53, 60), "E": (47, 50), "N": (76, 78),
    }
    by_code = {t["code"]: t for t in tags}
    for tag in tags:
        if tag["level"] != 2:
            continue
        letter = by_code[tag["parent_code"]]["gb_code"]
        low, high = ranges[letter]
        assert low <= int(tag["gb_code"]) <= high, (tag["code"], tag["gb_code"])


def test_medium_code_starts_with_division_code(tags):
    by_code = {t["code"]: t for t in tags}
    for tag in tags:
        if tag["level"] == 3:
            parent_gb = by_code[tag["parent_code"]]["gb_code"]
            assert tag["gb_code"].startswith(parent_gb)


def test_definitions_are_one_sentence(tags):
    for tag in tags:
        text = tag["definition"]
        assert text.endswith("。")
        assert 8 <= len(text) <= 80, (tag["code"], len(text))
        assert text.count("。") == 1


def test_two_fictional_examples_per_tag(tags):
    for tag in tags:
        examples = tag["examples"]
        assert len(examples) == 2
        assert all(item.endswith("（虚构）") for item in examples)
        assert examples[0] != examples[1]


def test_focus_directions_are_covered(tags):
    directions = ["科技", "先进制造", "企业服务", "文化创意", "医疗健康", "消费", "金融服务"]
    for direction in directions:
        assert sum(1 for t in tags if t["direction"] == direction) >= 6, direction


def test_validator_passes_on_the_shipped_dictionary():
    proc = run_validator(JSON_PATH)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "RESULT: PASS" in proc.stdout
    assert "checks=23 passed=23 failed=0" in proc.stdout


def corrupt(payload, mutate):
    clone = json.loads(json.dumps(payload))
    mutate(clone)
    return clone


def test_negative_control_dangling_parent_is_rejected(tmp_path, payload):
    clone = corrupt(payload, lambda data: data["tags"][20].__setitem__("parent_code", "T9999"))
    path = tmp_path / "dangling.json"
    path.write_text(json.dumps(clone, ensure_ascii=False), encoding="utf-8")
    proc = run_validator(path)
    assert proc.returncode == 1
    assert "RESULT: FAIL" in proc.stdout
    assert "[AC3] parents_exist" in proc.stdout


def test_negative_control_over_limit_count_is_rejected(tmp_path, payload):
    def inflate(data):
        extra = json.loads(json.dumps(data["tags"][0]))
        extra["code"] = "T99"
        extra["gb_code"] = "Z9"
        data["tags"].append(extra)
    clone = corrupt(payload, inflate)
    path = tmp_path / "over.json"
    path.write_text(json.dumps(clone, ensure_ascii=False), encoding="utf-8")
    proc = run_validator(path)
    assert proc.returncode == 1
    assert "[AC1] count_in_range" in proc.stdout


def test_negative_control_bad_national_code_is_rejected(tmp_path, payload):
    clone = corrupt(payload, lambda data: data["tags"][5].__setitem__("gb_code", "C1"))
    path = tmp_path / "badcode.json"
    path.write_text(json.dumps(clone, ensure_ascii=False), encoding="utf-8")
    proc = run_validator(path)
    assert proc.returncode == 1
    assert "[AC2] gb_code_format" in proc.stdout


def test_negative_control_duplicate_code_is_rejected(tmp_path, payload):
    def dup(data):
        data["tags"][1]["code"] = data["tags"][0]["code"]
    clone = corrupt(payload, dup)
    path = tmp_path / "dup.json"
    path.write_text(json.dumps(clone, ensure_ascii=False), encoding="utf-8")
    proc = run_validator(path)
    assert proc.returncode == 1
    assert "[AC3] codes_unique" in proc.stdout
