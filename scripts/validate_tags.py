#!/usr/bin/env python3
"""Validate data/industry_tags.json against the acceptance criteria.

Usage: python scripts/validate_tags.py [path-to-json]
Exit code 0 when every check passes, 1 otherwise.
Every check prints one line: [AC] check PASS/FAIL detail.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_JSON = os.path.join(ROOT, "data", "industry_tags.json")

# GB/T 4754-2017 section ranges: letter -> (first division, last division)
GB_SECTIONS = {
    "A": (1, 5), "B": (6, 12), "C": (13, 43), "D": (44, 46),
    "E": (47, 50), "F": (51, 52), "G": (53, 60), "H": (61, 62),
    "I": (63, 65), "J": (66, 69), "K": (70, 70), "L": (71, 72),
    "M": (73, 75), "N": (76, 78), "O": (79, 81), "P": (82, 82),
    "Q": (83, 84), "R": (85, 90), "S": (91, 96), "T": (97, 97),
}

FOCUS_DIRECTIONS = ["科技", "先进制造", "企业服务", "文化创意", "医疗健康", "消费", "金融服务"]
ALL_DIRECTIONS = FOCUS_DIRECTIONS + ["其他"]
MIN_TAGS = 80
MAX_TAGS = 120
MIN_PER_DIRECTION = 6

results = []


def report(ac, check, ok, detail):
    results.append((ac, check, ok, detail))
    print("[%s] %-28s %s  %s" % (ac, check, "PASS" if ok else "FAIL", detail))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_JSON
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        payload = json.loads(raw.decode("utf-8"))
    except FileNotFoundError:
        report("AC3", "json_parses", False, "file not found: %s" % os.path.basename(path))
        return finish()
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        report("AC3", "json_parses", False, "decode error: %s" % exc)
        return finish()

    report("AC3", "json_parses", True, "parsed %d bytes as UTF-8 JSON" % len(raw))

    tags = payload.get("tags")
    if not isinstance(tags, list) or not tags:
        report("AC3", "tags_is_list", False, "top level tags must be a non empty list")
        return finish()

    total = len(tags)
    by_code = {}
    duplicate_codes = []
    for tag in tags:
        code = tag.get("code")
        if code in by_code:
            duplicate_codes.append(code)
        else:
            by_code[code] = tag

    # AC1 - tag count and depth
    report("AC1", "count_in_range", MIN_TAGS <= total <= MAX_TAGS,
           "%d tags, expected %d to %d" % (total, MIN_TAGS, MAX_TAGS))
    report("AC1", "declared_count_matches", payload.get("count") == total,
           "header count=%r, actual=%d" % (payload.get("count"), total))

    levels = {}
    for tag in tags:
        levels[tag.get("level")] = levels.get(tag.get("level"), 0) + 1
    deepest = max(levels) if levels else 0
    report("AC1", "max_level_lte_3", isinstance(deepest, int) and deepest <= 3,
           "deepest level=%r <= 3" % deepest)
    report("AC1", "levels_contiguous", sorted(levels) == list(range(1, deepest + 1)),
           "levels present=%s" % sorted(levels))
    report("AC1", "level1_exists", levels.get(1, 0) >= 1, "level 1 tags=%d" % levels.get(1, 0))
    report("AC1", "all_levels_used", all(levels.get(n, 0) > 0 for n in (1, 2, 3)),
           "counts: L1=%d L2=%d L3=%d" % (levels.get(1, 0), levels.get(2, 0), levels.get(3, 0)))

    # AC2 - every tag carries a national standard code
    missing_gb = [t.get("code") for t in tags if not isinstance(t.get("gb_code"), str) or not t.get("gb_code").strip()]
    report("AC2", "every_tag_has_gb_code", not missing_gb,
           "%d/%d tags carry gb_code, missing=%s" % (total - len(missing_gb), total, missing_gb[:5]))

    bad_format = []
    for tag in tags:
        gb = tag.get("gb_code")
        level = tag.get("level")
        if level == 1:
            ok = bool(re.fullmatch(r"[A-T]", gb or ""))
        elif level == 2:
            ok = bool(re.fullmatch(r"\d{2}", gb or ""))
        elif level == 3:
            ok = bool(re.fullmatch(r"\d{3}", gb or ""))
        else:
            ok = False
        if not ok:
            bad_format.append("%s:%r" % (tag.get("code"), gb))
    report("AC2", "gb_code_format", not bad_format,
           "format matches level (letter, 2 digits, 3 digits); bad=%s" % bad_format[:5])

    # AC2 - division code must sit inside the section range of its parent
    section_mismatch = []
    for tag in tags:
        if tag.get("level") != 2:
            continue
        parent = by_code.get(tag.get("parent_code"))
        if not parent or parent.get("level") != 1:
            continue
        letter = parent.get("gb_code")
        lo, hi = GB_SECTIONS.get(letter, (-1, -1))
        try:
            num = int(tag.get("gb_code"))
        except (TypeError, ValueError):
            section_mismatch.append("%s:%r" % (tag.get("code"), tag.get("gb_code")))
            continue
        if not (lo <= num <= hi):
            section_mismatch.append("%s:%s not in %s(%d-%d)" % (tag.get("code"), num, letter, lo, hi))
    report("AC2", "division_in_section_range", not section_mismatch,
           "%d division codes checked; bad=%s" % (levels.get(2, 0), section_mismatch[:5]))

    # AC2 - medium code must start with its division code
    prefix_mismatch = []
    for tag in tags:
        if tag.get("level") != 3:
            continue
        parent = by_code.get(tag.get("parent_code"))
        if not parent or parent.get("level") != 2:
            continue
        if not str(tag.get("gb_code")).startswith(str(parent.get("gb_code"))):
            prefix_mismatch.append("%s:%s vs parent %s" % (tag.get("code"), tag.get("gb_code"), parent.get("gb_code")))
    report("AC2", "medium_prefix_matches_division", not prefix_mismatch,
           "%d medium codes checked; bad=%s" % (levels.get(3, 0), prefix_mismatch[:5]))

    report("AC2", "gb_codes_unique", len({t.get("gb_code") for t in tags}) == total,
           "%d unique gb_code values for %d tags" % (len({t.get("gb_code") for t in tags}), total))

    # AC3 - parseability and parent integrity
    report("AC3", "codes_unique", not duplicate_codes,
           "duplicate codes=%s" % duplicate_codes[:5])

    missing_parent = []
    wrong_level = []
    bad_prefix = []
    for tag in tags:
        parent_code = tag.get("parent_code")
        if tag.get("level") == 1:
            if parent_code is not None:
                wrong_level.append("%s should be root" % tag.get("code"))
            continue
        parent = by_code.get(parent_code)
        if parent is None:
            missing_parent.append("%s -> %r" % (tag.get("code"), parent_code))
            continue
        if parent.get("level") != tag.get("level") - 1:
            wrong_level.append("%s level %s under %s level %s" % (
                tag.get("code"), tag.get("level"), parent.get("code"), parent.get("level")))
        if not str(tag.get("code")).startswith(str(parent.get("code"))):
            bad_prefix.append("%s vs %s" % (tag.get("code"), parent.get("code")))
    report("AC3", "parents_exist", not missing_parent,
           "%d parent links resolved; dangling=%s" % (total - levels.get(1, 0), missing_parent[:5]))
    report("AC3", "parent_level_one_up", not wrong_level, "%s" % (wrong_level[:5] or "ok"))
    report("AC3", "code_prefix_follows_parent", not bad_prefix, "%s" % (bad_prefix[:5] or "ok"))

    # Reachability: walking parent links from every tag must end at a root
    unreachable = []
    for tag in tags:
        seen = set()
        cur = tag
        while cur.get("level") != 1:
            cur = by_code.get(cur.get("parent_code"))
            if cur is None or cur.get("code") in seen:
                unreachable.append(tag.get("code"))
                break
            seen.add(cur.get("code"))
    report("AC3", "all_paths_reach_root", not unreachable,
           "%d/%d tags reach a level 1 root; bad=%s" % (total - len(unreachable), total, unreachable[:5]))

    # Field completeness required by the brief
    required = ["code", "name", "level", "parent_code", "gb_code", "definition", "examples", "direction"]
    incomplete = []
    for tag in tags:
        for key in required:
            if key not in tag:
                incomplete.append("%s missing %s" % (tag.get("code"), key))
    report("AC2", "required_fields_present", not incomplete,
           "fields=%s; incomplete=%s" % (",".join(required), incomplete[:5]))

    bad_definition = [t.get("code") for t in tags
                      if not isinstance(t.get("definition"), str) or len(t.get("definition").strip()) < 8
                      or not t.get("definition").strip().endswith("。")]
    report("AC2", "definition_one_sentence", not bad_definition,
           "%d definitions end with a full stop; bad=%s" % (total - len(bad_definition), bad_definition[:5]))

    bad_examples = []
    for tag in tags:
        examples = tag.get("examples")
        if not isinstance(examples, list) or len(examples) != 2:
            bad_examples.append("%s count" % tag.get("code"))
            continue
        for item in examples:
            if not isinstance(item, str) or not item.strip() or "（虚构）" not in item:
                bad_examples.append("%s value" % tag.get("code"))
    report("AC2", "two_fictional_examples", not bad_examples,
           "%d tags x 2 examples marked as fictional; bad=%s" % (total - len(bad_examples), bad_examples[:5]))

    bad_direction = [t.get("code") for t in tags if t.get("direction") not in ALL_DIRECTIONS]
    report("AC2", "direction_enum", not bad_direction, "bad=%s" % (bad_direction[:5] or "none"))

    coverage = {d: sum(1 for t in tags if t.get("direction") == d) for d in FOCUS_DIRECTIONS}
    thin = [d for d, n in coverage.items() if n < MIN_PER_DIRECTION]
    report("AC1", "focus_directions_covered", not thin,
           "per direction %s; below %d=%s" % (
               ", ".join("%s=%d" % (d, n) for d, n in coverage.items()), MIN_PER_DIRECTION, thin))

    names = [t.get("name") for t in tags]
    report("AC2", "names_unique", len(set(names)) == total,
           "%d unique names for %d tags" % (len(set(names)), total))

    return finish()


def finish():
    failed = [r for r in results if not r[2]]
    print("")
    print("checks=%d passed=%d failed=%d" % (len(results), len(results) - len(failed), len(failed)))
    print("RESULT: %s" % ("PASS" if not failed else "FAIL"))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
