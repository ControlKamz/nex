from __future__ import annotations

import io
import math
import json
from pathlib import Path
from typing import Any

import pandas as pd


SUPPORTED = {".csv", ".xlsx", ".json"}
MAX_FILE_SIZE = 100 * 1024 * 1024
MAX_ROWS = 100_000
MAX_COLUMNS = 200


def clean_value(value: Any) -> Any:
    """Convert pandas and NumPy values into JSON-safe Python values."""
    if value is None:
        return None

    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass

    if hasattr(value, "item"):
        value = value.item()

    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()

    if isinstance(value, float) and not math.isfinite(value):
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    return str(value)


def load_dataset(content: bytes, filename: str) -> pd.DataFrame:
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED:
        raise ValueError("Unsupported dataset format.")

    if not content:
        raise ValueError("The uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise ValueError("The uploaded file exceeds the 100 MB limit.")

    buffer = io.BytesIO(content)

    try:
        if extension == ".csv":
            frame = pd.read_csv(buffer)
        elif extension == ".xlsx":
            frame = pd.read_excel(buffer, engine="openpyxl")
        else:
            payload = json.loads(content.decode("utf-8-sig"))

            if isinstance(payload, list):
                frame = pd.DataFrame(payload)
            elif isinstance(payload, dict):
                if all(isinstance(value, list) for value in payload.values()):
                    frame = pd.DataFrame(payload)
                else:
                    frame = pd.DataFrame([payload])
            else:
                raise ValueError(
                    "JSON must contain an object or a list of objects."
                )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("The file could not be decoded. Check its contents.") from exc
    except Exception as exc:
        raise ValueError(f"Could not read the dataset: {exc}") from exc

    if frame.empty:
        raise ValueError("The dataset contains no rows.")

    if len(frame) > MAX_ROWS:
        raise ValueError(f"Maximum supported row count is {MAX_ROWS:,}.")

    if len(frame.columns) > MAX_COLUMNS:
        raise ValueError(f"Maximum supported column count is {MAX_COLUMNS}.")

    if frame.columns.duplicated().any():
        raise ValueError("The dataset contains duplicate column names.")

    return frame


def analyse_dataset(content: bytes, filename: str) -> dict[str, Any]:
    frame = load_dataset(content, filename)

    row_count = len(frame)
    column_count = len(frame.columns)

    missing_by_column = {
        str(column): int(count)
        for column, count in frame.isna().sum().items()
    }

    total_cells = row_count * column_count
    missing_cells = int(frame.isna().sum().sum())
    duplicate_rows = int(frame.duplicated().sum())

    numeric_columns = frame.select_dtypes(include="number").columns.tolist()
    categorical_columns = [
        column for column in frame.columns
        if column not in numeric_columns
    ]

    numeric_analysis = {}

    for column in numeric_columns:
        values = pd.to_numeric(frame[column], errors="coerce").dropna()

        if values.empty:
            continue

        q1 = float(values.quantile(0.25))
        q3 = float(values.quantile(0.75))
        iqr = q3 - q1

        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr

        outliers = values[
            (values < lower_bound) | (values > upper_bound)
        ]

        numeric_analysis[str(column)] = {
            "count": int(values.count()),
            "mean": clean_value(values.mean()),
            "median": clean_value(values.median()),
            "minimum": clean_value(values.min()),
            "maximum": clean_value(values.max()),
            "standard_deviation": clean_value(values.std()),
            "outlier_count": int(len(outliers)),
            "outlier_sample": [
                clean_value(value) for value in outliers.head(10).tolist()
            ],
            "iqr_bounds": {
                "lower": clean_value(lower_bound),
                "upper": clean_value(upper_bound),
            },
        }

    categorical_analysis = {}

    for column in categorical_columns:
        counts = frame[column].dropna().astype(str).value_counts().head(10)

        categorical_analysis[str(column)] = {
            "unique_values": int(frame[column].nunique(dropna=True)),
            "top_values": [
                {"value": str(value), "count": int(count)}
                for value, count in counts.items()
            ],
        }

    quality_issues = []

    if missing_cells:
        quality_issues.append({
            "type": "missing_values",
            "count": missing_cells,
            "message": f"{missing_cells} missing cells were found.",
        })

    if duplicate_rows:
        quality_issues.append({
            "type": "duplicate_rows",
            "count": duplicate_rows,
            "message": f"{duplicate_rows} duplicate rows were found.",
        })

    total_outliers = sum(
        item["outlier_count"] for item in numeric_analysis.values()
    )

    if total_outliers:
        quality_issues.append({
            "type": "outliers",
            "count": total_outliers,
            "message": f"{total_outliers} potential numeric outliers were found.",
        })

    if total_cells:
        missing_penalty = (missing_cells / total_cells) * 60
        duplicate_penalty = (duplicate_rows / row_count) * 25
        quality_score = max(
            0,
            round(100 - missing_penalty - duplicate_penalty)
        )
    else:
        quality_score = 0

    preview_frame = frame.head(10).astype(object).where(
        pd.notna(frame.head(10)), None
    )

    preview = [
        {
            str(key): clean_value(value)
            for key, value in row.items()
        }
        for row in preview_frame.to_dict(orient="records")
    ]

    charts = []

    # Numeric distributions: chart-ready data for a bar chart.
    for column, analysis in numeric_analysis.items():
        charts.append({
            "type": "bar",
            "title": f"{column} — numeric overview",
            "labels": ["Minimum", "Mean", "Median", "Maximum"],
            "values": [
                analysis["minimum"],
                analysis["mean"],
                analysis["median"],
                analysis["maximum"],
            ],
        })

    # Categorical frequencies: suitable for bar or pie charts.
    for column, analysis in categorical_analysis.items():
        top_values = analysis["top_values"]

        if top_values:
            charts.append({
                "type": "pie",
                "title": f"{column} — most frequent values",
                "labels": [item["value"] for item in top_values],
                "values": [item["count"] for item in top_values],
            })

    return {
        "filename": filename,
        "summary": {
            "rows": row_count,
            "columns": column_count,
            "missing_cells": missing_cells,
            "duplicate_rows": duplicate_rows,
            "numeric_columns": len(numeric_analysis),
            "categorical_columns": len(categorical_analysis),
            "quality_score": quality_score,
        },
        "quality": {
            "score": quality_score,
            "issues": quality_issues,
            "missing_by_column": missing_by_column,
        },
        "numeric_analysis": numeric_analysis,
        "categorical_analysis": categorical_analysis,
        "charts": charts,
        "preview": preview,
    }
