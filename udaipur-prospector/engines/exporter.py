from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill

from config import OUTPUT_DIR


PLATFORM_COLUMNS = [
    "on_booking_com",
    "on_airbnb",
    "on_makemytrip",
    "on_goibibo",
    "on_agoda",
    "on_google_hotels",
]


def _serializable_rows(records: list[dict]) -> list[dict]:
    rows = []
    for record in records:
        row = dict(record)
        row["gap_reasons"] = json.dumps(row.get("gap_reasons", []), ensure_ascii=False)
        rows.append(row)
    return rows


def export_outputs(records: list[dict], output_dir: Path = OUTPUT_DIR) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    dataframe = pd.DataFrame(_serializable_rows(records))
    csv_path = output_dir / "udaipur_prospects.csv"
    xlsx_path = output_dir / "udaipur_prospects.xlsx"
    dataframe.to_csv(csv_path, index=False)

    if dataframe.empty:
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            pd.DataFrame(columns=["status", "details"]).to_excel(
                writer,
                index=False,
                sheet_name="All Properties",
            )
            pd.DataFrame([{"status": "no_results", "details": "No properties passed filters in this run."}]).to_excel(
                writer,
                index=False,
                sheet_name="Summary Stats",
            )
        return csv_path, xlsx_path

    tier_1 = dataframe[dataframe["gap_score"] >= 7].sort_values("gap_score", ascending=False)
    tier_2 = dataframe[(dataframe["gap_score"] >= 4) & (dataframe["gap_score"] <= 6)].sort_values("gap_score", ascending=False)
    tier_3 = dataframe[(dataframe["gap_score"] >= 1) & (dataframe["gap_score"] <= 3)].sort_values("locality")

    summary_locality = dataframe.groupby("locality").agg(properties=("property_name", "count"), avg_gap_score=("gap_score", "mean"))
    summary_platform = pd.DataFrame(
        {
            "platform": PLATFORM_COLUMNS,
            "properties_present": [int(dataframe[column].fillna(False).sum()) for column in PLATFORM_COLUMNS],
        }
    )
    summary_tier = dataframe.groupby("priority_tier").agg(properties=("property_name", "count")).reset_index()

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        tier_1.to_excel(writer, index=False, sheet_name="Tier 1 — Hot")
        tier_2.to_excel(writer, index=False, sheet_name="Tier 2 — Warm")
        tier_3.to_excel(writer, index=False, sheet_name="Tier 3 — Watch")
        dataframe.to_excel(writer, index=False, sheet_name="All Properties")
        summary_locality.to_excel(writer, sheet_name="Summary Stats", startrow=0)
        summary_platform.to_excel(writer, sheet_name="Summary Stats", startrow=len(summary_locality) + 3, index=False)
        summary_tier.to_excel(writer, sheet_name="Summary Stats", startrow=len(summary_locality) + len(summary_platform) + 7, index=False)

    apply_excel_formatting(xlsx_path)
    return csv_path, xlsx_path


def apply_excel_formatting(path: Path) -> None:
    workbook = load_workbook(path)
    red_fill = PatternFill(fill_type="solid", start_color="FFC7CE", end_color="FFC7CE")
    green_fill = PatternFill(fill_type="solid", start_color="C6EFCE", end_color="C6EFCE")
    yellow_fill = PatternFill(fill_type="solid", start_color="FFEB9C", end_color="FFEB9C")

    for sheet_name in ["Tier 1 — Hot", "Tier 2 — Warm", "Tier 3 — Watch", "All Properties"]:
        worksheet = workbook[sheet_name]
        headers = {cell.value: index + 1 for index, cell in enumerate(worksheet[1])}
        for row in range(2, worksheet.max_row + 1):
            for column in PLATFORM_COLUMNS:
                if column in headers and worksheet.cell(row=row, column=headers[column]).value in [False, "False", 0]:
                    worksheet.cell(row=row, column=headers[column]).fill = red_fill
            gap_score_col = headers.get("gap_score")
            if gap_score_col:
                cell = worksheet.cell(row=row, column=gap_score_col)
                if isinstance(cell.value, (int, float)) and cell.value >= 7:
                    cell.fill = green_fill
                elif isinstance(cell.value, (int, float)) and 4 <= cell.value <= 6:
                    cell.fill = yellow_fill

    workbook.save(path)
