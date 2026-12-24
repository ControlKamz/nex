from pathlib import Path
import csv
import io
import json

import pandas as pd

MAX_FILE_SIZE = 100 * 1024 * 1024

SUPPORTED_EXTENSIONS = {
    ".csv", ".xlsx", ".json", ".txt"
}


class FileProcessingError(Exception):
    pass


def inspect_file(filename: str, content: bytes) -> dict:
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise FileProcessingError(
            f"Unsupported file format: {extension or 'unknown'}"
        )

    if not content:
        raise FileProcessingError("The uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise FileProcessingError("File exceeds the 100 MB limit.")

    try:
        if extension == ".csv":
            result = analyse_dataframe(
                pd.read_csv(io.BytesIO(content))
            )

        elif extension == ".xlsx":
            result = analyse_dataframe(
                pd.read_excel(io.BytesIO(content))
            )

        elif extension == ".json":
            data = json.loads(content.decode("utf-8"))
            frame = pd.json_normalize(data)
            result = analyse_dataframe(frame)

        else:
            text = content.decode("utf-8")
            result = {
                "type": "text",
                "characters": len(text),
                "words": len(text.split()),
                "lines": len(text.splitlines()),
                "preview": text[:2000]
            }

        return {
            "filename": Path(filename).name,
            "file_type": extension,
            "file_size": len(content),
            "analysis": result
        }

    except FileProcessingError:
        raise
    except Exception as error:
        raise FileProcessingError(
            f"Could not process this file: {error}"
        ) from error


def analyse_dataframe(frame: pd.DataFrame) -> dict:
    if frame.empty:
        raise FileProcessingError(
            "The dataset contains no usable data."
        )

    numeric = frame.select_dtypes(include="number")

    statistics = {}

    for column in numeric.columns:
        series = numeric[column].dropna()

        statistics[str(column)] = {
            "count": int(series.count()),
            "sum": float(series.sum()),
            "average": float(series.mean()),
            "minimum": float(series.min()),
            "maximum": float(series.max()),
            "median": float(series.median())
        }

    return {
        "type": "dataset",
        "rows": int(len(frame)),
        "columns": int(len(frame.columns)),
        "column_names": [str(c) for c in frame.columns],
        "missing_values": {
            str(column): int(count)
            for column, count in frame.isna().sum().items()
        },
        "numeric_statistics": statistics,
        "preview": frame.head(50).fillna("").to_dict(
            orient="records"
        )
    }
