#!/usr/bin/env python3
"""Export data/industry_tags.xlsx from data/industry_tags.json.

Run: python scripts/export_xlsx.py
Sheet 1 lists every tag, sheet 2 repeats the tie breaking rules for the
cases that cannot be classified.
"""

import json
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "industry_tags.json")
DST = os.path.join(ROOT, "data", "industry_tags.xlsx")

HEADERS = ["编码", "名称", "层级", "上级编码", "上级名称", "国标代码",
           "判定口径", "示例企业一", "示例企业二", "重点方向"]

LEVEL_NAMES = {1: "门类", 2: "大类", 3: "中类"}

POLICY_ROWS = [
    ("规则一", "先按主营业务收入占比最高的业务归类；占比并列时取最近一个会计年度收入更高者。"),
    ("规则二", "企业同时具备制造与服务业务时，自产产品销售收入过半归制造业，否则归对应服务门类。"),
    ("规则三", "控股型集团按合并报表中收入占比最大的业务板块归类，并在备注保留集团属性。"),
    ("规则四", "新业态在现有中类找不到对应项时，向上归到最能描述其产出的大类，并标记待复核。"),
    ("规则五", "确实无法归入任何门类的，置为未归类并进入人工复核队列，不强行贴标签。"),
    ("复核", "未归类标签每季度复核一次；同一业务连续两个季度无法归类时，提出新增标签申请。"),
]


def main():
    with open(SRC, encoding="utf-8") as fh:
        payload = json.load(fh)

    tags = payload["tags"]
    by_code = {t["code"]: t for t in tags}

    wb = Workbook()
    ws = wb.active
    ws.title = "标签字典"

    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(color="FFFFFF", bold=True)

    ws.append(HEADERS)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for tag in tags:
        parent = by_code.get(tag["parent_code"]) if tag["parent_code"] else None
        ws.append([
            tag["code"],
            tag["name"],
            LEVEL_NAMES.get(tag["level"], tag["level"]),
            tag["parent_code"] or "",
            parent["name"] if parent else "",
            tag["gb_code"],
            tag["definition"],
            tag["examples"][0],
            tag["examples"][1],
            tag["direction"],
        ])

    widths = [12, 34, 8, 12, 30, 10, 62, 26, 26, 12]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:J%d" % (len(tags) + 1)

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=cell.column in (2, 5, 7))

    policy = wb.create_sheet("无法归类规则")
    policy.append(["条目", "规则"])
    for cell in policy[1]:
        cell.fill = header_fill
        cell.font = header_font
    for item in POLICY_ROWS:
        policy.append(list(item))
    policy.column_dimensions["A"].width = 10
    policy.column_dimensions["B"].width = 88
    for row in policy.iter_rows(min_row=2, max_row=policy.max_row):
        row[1].alignment = Alignment(vertical="top", wrap_text=True)

    meta = wb.create_sheet("数据说明")
    meta.append(["字段", "值"])
    meta_rows = [
        ("数据集", payload["dataset"]),
        ("版本", payload["version"]),
        ("国标依据", payload["reference"]),
        ("标签总数", payload["count"]),
        ("层级深度", payload["max_level"]),
        ("层级分布", "门类 %d / 大类 %d / 中类 %d" % (
            payload["level_counts"]["1"], payload["level_counts"]["2"], payload["level_counts"]["3"])),
        ("JSON 文件", "data/industry_tags.json"),
        ("生成脚本", "scripts/export_xlsx.py"),
    ]
    for item in meta_rows:
        meta.append(list(item))
    meta.column_dimensions["A"].width = 14
    meta.column_dimensions["B"].width = 72

    wb.save(DST)
    print("wrote %s tags=%d rows=%d" % (os.path.relpath(DST, ROOT), len(tags), ws.max_row))


if __name__ == "__main__":
    main()
