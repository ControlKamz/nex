import io
import json

import pandas as pd
import pytest

from app.analysis.data_quality import analyse_dataset, load_dataset


def test_csv_analysis_detects_missing_values():
    content = b"name,score\nAlice,10\nBob,\nCara,30\n"

    result = analyse_dataset(content, "scores.csv")

    assert result["summary"]["rows"] == 3
    assert result["summary"]["columns"] == 2
    assert result["summary"]["missing_cells"] == 1
    assert result["summary"]["numeric_columns"] == 1


def test_duplicate_rows_are_detected():
    content = b"name,score\nAlice,10\nAlice,10\nBob,20\n"

    result = analyse_dataset(content, "duplicates.csv")

    assert result["summary"]["duplicate_rows"] == 1


def test_numeric_statistics_are_calculated():
    content = b"score\n10\n20\n30\n40\n"

    result = analyse_dataset(content, "scores.csv")
    stats = result["numeric_analysis"]["score"]

    assert stats["minimum"] == 10
    assert stats["maximum"] == 40
    assert stats["mean"] == 25
    assert stats["median"] == 25


def test_outliers_are_detected():
    content = b"score\n10\n11\n12\n13\n14\n1000\n"

    result = analyse_dataset(content, "outliers.csv")

    assert result["numeric_analysis"]["score"]["outlier_count"] >= 1


def test_categorical_frequencies_are_calculated():
    content = b"city\nLusaka\nLusaka\nKitwe\n"

    result = analyse_dataset(content, "cities.csv")
    cities = result["categorical_analysis"]["city"]["top_values"]

    assert cities[0]["value"] == "Lusaka"
    assert cities[0]["count"] == 2


def test_json_dataset_is_supported():
    content = json.dumps([
        {"name": "Alice", "score": 10},
        {"name": "Bob", "score": 20},
    ]).encode()

    result = analyse_dataset(content, "scores.json")

    assert result["summary"]["rows"] == 2


def test_unsupported_format_is_rejected():
    with pytest.raises(ValueError):
        load_dataset(b"hello", "document.pdf")


def test_empty_file_is_rejected():
    with pytest.raises(ValueError):
        load_dataset(b"", "empty.csv")


def test_chart_data_is_generated():
    content = b"city\nLusaka\nLusaka\nKitwe\n"

    result = analyse_dataset(content, "cities.csv")

    assert len(result["charts"]) >= 1
    assert result["charts"][0]["type"] == "pie"


def test_quality_score_is_bounded():
    content = b"name,score\nAlice,10\nBob,\n"

    result = analyse_dataset(content, "quality.csv")

    assert 0 <= result["quality"]["score"] <= 100
