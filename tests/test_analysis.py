"""Unit tests for bibliographic analysis and I/O."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from analysis import Information, count_multi_value, has_doi, split_multi_value
from data_io import load_dataframe, missing_required_columns, normalize_columns
from export_reports import export_xlsx
from pages import (
    COLLABORATION_STATS,
    OVERVIEW,
    PAGE_ORDER,
    next_page,
    prev_page,
)

ROOT = Path(__file__).resolve().parent
FIXTURE_CSV = ROOT / "examplesheet.csv"
FIXTURE_XLSX = ROOT / "examplesheet.xlsx"


@pytest.fixture
def sample_df() -> pd.DataFrame:
    path = FIXTURE_CSV if FIXTURE_CSV.exists() else FIXTURE_XLSX
    return load_dataframe(path)


def test_split_multi_value_delimiters():
    assert split_multi_value("Adam L.; John H.") == ["Adam L.", "John H."]
    assert split_multi_value("Eve L., Mary H.") == ["Eve L.", "Mary H."]
    assert split_multi_value("Smith A.,Doe B.") == ["Smith A.", "Doe B."]
    assert split_multi_value(None) == []
    assert split_multi_value(float("nan")) == []
    assert count_multi_value("A; B; C") == 3


def test_has_doi():
    assert has_doi("10.1000/xyz")
    assert not has_doi(None)
    assert not has_doi("")
    assert not has_doi("n/a")
    assert not has_doi(float("nan"))


def test_missing_columns_detection():
    cols = pd.Index(["Authors", "Article Title", "Year"])
    missing = missing_required_columns(cols)
    assert "Publication Type" in missing
    assert "DOI" in missing


def test_column_aliases_normalized():
    mapping = normalize_columns(["title", "authors", "publication year", "doi"])
    assert mapping["title"] == "Article Title"
    assert mapping["authors"] == "Authors"
    assert mapping["publication year"] == "Publication Year"
    assert mapping["doi"] == "DOI"


def test_load_fixture_and_upload(sample_df):
    info = Information()
    info.upload_info(sample_df)
    assert len(info.get_info()) == len(sample_df)
    assert "Number of Authors" in info.get_info().columns
    assert info.get_publication_types()
    assert info.get_publication_years()
    assert info.get_keywords()


def test_set_authors_skips_nan_and_continues():
    df = pd.DataFrame(
        {
            "Publication Type": ["Journal", "Book", "Journal"],
            "Authors": [float("nan"), "Ada L.; Grace H.", "Alan T."],
            "Article Title": ["A", "B", "C"],
            "Source Title": ["S1", "S2", "S3"],
            "Author Keywords": ["k1", "k2; k3", ""],
            "Keywords Plus": ["", "p1", ""],
            "Document Type": ["Article", "Book", "Article"],
            "Publication Year": [2020, 2021, 2020],
            "ISSN": ["1", "2", "3"],
            "DOI": ["10.1/a", "", "n/a"],
            "Number of Pages": [10, 20, 12],
            "Source": ["WoS", "WoS", "WoS"],
        }
    )
    info = Information()
    info.upload_info(df)
    assert info.authors["Ada L."] == 1
    assert info.authors["Grace H."] == 1
    assert info.authors["Alan T."] == 1
    total, with_doi = info.doi_summary()
    assert total == 3
    assert with_doi == 1


def test_averages_columns(sample_df):
    info = Information()
    info.upload_info(sample_df)
    averages = info.averages()
    assert list(averages.columns) == [
        "Publication Type",
        "Total",
        "Average of Authors",
        "Average of Keywords",
        "Average of Pages",
    ]
    assert len(averages) == len(info.get_publication_types())


def test_page_navigation():
    assert PAGE_ORDER[0] == OVERVIEW
    assert next_page(OVERVIEW) == PAGE_ORDER[1]
    assert prev_page(OVERVIEW) == OVERVIEW
    assert next_page(COLLABORATION_STATS) == COLLABORATION_STATS
    assert prev_page(COLLABORATION_STATS) == PAGE_ORDER[-2]
    assert PAGE_ORDER[-1] == COLLABORATION_STATS


def test_excel_export_includes_publication_types(sample_df, tmp_path):
    info = Information()
    info.upload_info(sample_df)
    out = tmp_path / "out.xlsx"
    export_xlsx(info, out)
    types = pd.read_excel(out, sheet_name="Number of publication per type")
    assert len(types) == len(info.get_publication_types())
    assert set(types.columns) >= {"Publication Type", "Number of Occurence"}
