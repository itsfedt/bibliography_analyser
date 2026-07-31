"""Tests for loading, validation, plotting helpers, and exports."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import pandas as pd
import pytest

from analysis import Information
from data_io import load_dataframe, validate_columns
from export_reports import export_pdf, export_xlsx
from network import (
    build_coauthor_graph,
    export_network_png,
    filter_graph,
    plot_coauthor_network,
    plot_ranking_bars,
)

ROOT = Path(__file__).resolve().parent
FIXTURE_CSV = ROOT / "examplesheet.csv"


def _sample_info() -> Information:
    info = Information()
    info.upload_info(load_dataframe(FIXTURE_CSV))
    return info


def test_load_csv_and_xlsx():
    csv_df = load_dataframe(FIXTURE_CSV)
    assert len(csv_df) > 0
    assert "Authors" in csv_df.columns

    xlsx = ROOT / "examplesheet.xlsx"
    if xlsx.exists():
        xlsx_df = load_dataframe(xlsx)
        assert len(xlsx_df) == len(csv_df)


def test_unsupported_extension_raises(tmp_path):
    bad = tmp_path / "data.txt"
    bad.write_text("nope", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported file type"):
        load_dataframe(bad)


def test_validate_columns_raises_on_missing():
    with pytest.raises(ValueError, match="Missing columns"):
        validate_columns(pd.Index(["Authors", "Article Title"]))


def test_normalize_exact_required_names_without_alias():
    from data_io import normalize_columns

    cols = pd.Index(["Publication Type", "Authors", "Article Title"])
    mapping = normalize_columns(cols)
    assert mapping["Publication Type"] == "Publication Type"


def test_export_pdf_and_png(tmp_path):
    info = _sample_info()
    pdf_path = tmp_path / "report.pdf"
    export_pdf(info, pdf_path)
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0

    graph = filter_graph(build_coauthor_graph(info), top_n_nodes=10)
    png_path = tmp_path / "network.png"
    export_network_png(graph, png_path, show_labels=False)
    assert png_path.exists()
    assert png_path.stat().st_size > 0


def test_plot_helpers_return_figures():
    import matplotlib.pyplot as plt

    info = _sample_info()
    figures = [
        info.plot_histogram(),
        info.plot_piechart(),
        plot_ranking_bars(info.get_authors(), limit=5, title="Authors"),
        plot_coauthor_network(build_coauthor_graph(info), show_labels=True),
        plot_coauthor_network(build_coauthor_graph(Information()), show_labels=True),
    ]
    for fig in figures:
        assert fig is not None
        plt.close(fig)


def test_filter_by_year_empty_and_bounds():
    info = _sample_info()
    year_min, year_max = info.year_bounds()
    assert year_min is not None

    empty = info.filter_by_year(year_to=year_min - 1)
    assert len(empty.get_info()) == 0

    blank = Information().filter_by_year(2000, 2020)
    assert len(blank.get_info()) == 0


def test_export_xlsx_includes_network_sheets(tmp_path):
    info = _sample_info()
    out = tmp_path / "full.xlsx"
    export_xlsx(info, out)
    sheets = set(pd.ExcelFile(out).sheet_names)
    assert "Top authors" in sheets
    assert "Co-author edges" in sheets
    assert "Collaboration summary" in sheets
