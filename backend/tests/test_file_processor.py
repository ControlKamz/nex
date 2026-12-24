import json

import pytest

from app.analysis.file_processor import (
    FileProcessingError,
    inspect_file
)


def test_csv_analysis():
    content = b"Product,Sales\nA,100\nB,200\n"

    result = inspect_file("sales.csv", content)

    assert result["analysis"]["rows"] == 2
    assert result["analysis"]["columns"] == 2
    assert result["analysis"]["numeric_statistics"]["Sales"]["sum"] == 300


def test_text_analysis():
    result = inspect_file(
        "notes.txt",
        b"Hello world\nThis is a test."
    )

    assert result["analysis"]["words"] == 6


def test_json_analysis():
    content = json.dumps([
        {"name": "A", "score": 10},
        {"name": "B", "score": 20}
    ]).encode()

    result = inspect_file("scores.json", content)

    assert result["analysis"]["rows"] == 2


def test_unsupported_file():
    with pytest.raises(FileProcessingError):
        inspect_file("program.exe", b"test")


def test_empty_file():
    with pytest.raises(FileProcessingError):
        inspect_file("empty.csv", b"")
