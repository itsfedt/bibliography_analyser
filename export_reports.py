"""PDF and Excel export helpers."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Union

import xlsxwriter
from fpdf import FPDF

from analysis import Information
from network import (
    build_coauthor_graph,
    collaboration_stats,
    stats_as_rows,
    top_edges,
    top_frequency_table,
)

PathLike = Union[str, Path]

# Fonts actually used by PDF export (Unicode-capable DejaVu family).
FONT_DIR = Path(__file__).resolve().parent / "fonts" / "dejavu-fonts-ttf-2.37" / "ttf"
LOGO_PATH = Path(__file__).resolve().parent / "image" / "colapsLogo.png"


class PDF(FPDF):
    def header(self) -> None:
        title = "Report Analysis"
        if LOGO_PATH.exists():
            self.image(str(LOGO_PATH), 10, 8, 33)
        self.set_font("helvetica", "B", 9)
        self.cell(80)
        self.cell(30, 5, title, align="C")
        self.ln(20)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("helvetica", "I", 6)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")


def _safe_cell(value) -> str:
    return str(value)[:35]


def _write_sheet(worksheet, rows) -> None:
    for row_idx, row in enumerate(rows):
        for col_idx, cell in enumerate(row):
            if isinstance(cell, (int, float)) and (math.isnan(cell) or math.isinf(cell)):
                worksheet.write(row_idx, col_idx, str(cell))
            else:
                worksheet.write(row_idx, col_idx, cell)


def export_pdf(info: Information, file_path: PathLike) -> None:
    printable = info.get_printable_info()
    data = [list(printable.columns)]
    data.extend(printable.to_numpy().tolist())

    pdf = PDF("P", "mm", "Letter")
    pdf.add_font("dejavu-sans", style="", fname=str(FONT_DIR / "DejaVuSans.ttf"))
    pdf.add_font("dejavu-sans", style="b", fname=str(FONT_DIR / "DejaVuSans-Bold.ttf"))
    pdf.add_font("dejavu-sans", style="i", fname=str(FONT_DIR / "DejaVuSans-Oblique.ttf"))
    pdf.add_font(
        "dejavu-sans",
        style="bi",
        fname=str(FONT_DIR / "DejaVuSans-BoldOblique.ttf"),
    )
    pdf.add_font(
        "dejavu-sans-narrow",
        style="",
        fname=str(FONT_DIR / "DejaVuSansCondensed.ttf"),
    )
    pdf.add_font(
        "dejavu-sans-narrow",
        style="i",
        fname=str(FONT_DIR / "DejaVuSansCondensed-Oblique.ttf"),
    )

    pdf.add_page()
    pdf.set_font(family="dejavu-sans", style="", size=8)
    with pdf.table(
        width=180,
        col_widths=(40, 40, 25, 25),
        line_height=2.5 * pdf.font_size,
    ) as table:
        for data_row in data:
            row = table.row()
            for datum in data_row:
                row.cell(_safe_cell(datum))
    pdf.output(str(file_path))


def export_xlsx(info: Information, file_path: PathLike) -> None:
    workbook = xlsxwriter.Workbook(filename=str(file_path))
    graph = build_coauthor_graph(info)

    # Keywords and authors
    sheet = workbook.add_worksheet("Number of keywords and Authors")
    printable = info.get_printable_info()
    rows = [list(printable.columns)]
    rows.extend(printable.to_numpy().tolist())
    _write_sheet(sheet, rows)

    # Publication per type
    sheet = workbook.add_worksheet("Number of publication per type")
    type_rows = [("Publication Type", "Number of Occurence")]
    type_rows.extend(list(info.get_publication_types().items()))
    _write_sheet(sheet, type_rows)

    # Averages
    sheet = workbook.add_worksheet("Avg Authors, Keywords & Pages")
    averages = info.averages()
    avg_rows = [list(averages.columns)]
    avg_rows.extend(averages.to_numpy().tolist())
    _write_sheet(sheet, avg_rows)

    # Source title
    sheet = workbook.add_worksheet("Publications per S title")
    source_rows = [["Source Title", "Number of Publication"]]
    for title, count in info.get_source_title().items():
        source_rows.append([title, count])
    _write_sheet(sheet, source_rows)

    # DOI
    sheet = workbook.add_worksheet("Number of Publications with DOI")
    total, with_doi = info.doi_summary()
    _write_sheet(
        sheet,
        [
            ["Total Number of Publication", "Number of Publication with DOI"],
            [total, with_doi],
        ],
    )

    # Year
    sheet = workbook.add_worksheet("Number of Publications per year")
    year_rows = [["Publication Year", "Number of Publication"]]
    for year, count in info.get_publication_years().items():
        year_rows.append([year, count])
    _write_sheet(sheet, year_rows)

    # Top authors
    sheet = workbook.add_worksheet("Top authors")
    authors = top_frequency_table(info.get_authors(), limit=50, label="Author")
    author_rows = [list(authors.columns)]
    author_rows.extend(authors.to_numpy().tolist())
    _write_sheet(sheet, author_rows)

    # Top keywords
    sheet = workbook.add_worksheet("Top keywords")
    keywords = top_frequency_table(info.get_keywords(), limit=50, label="Keyword")
    keyword_rows = [list(keywords.columns)]
    keyword_rows.extend(keywords.to_numpy().tolist())
    _write_sheet(sheet, keyword_rows)

    # Collaboration stats
    sheet = workbook.add_worksheet("Collaboration summary")
    stats_rows = [["Metric", "Value"]]
    stats_rows.extend(stats_as_rows(collaboration_stats(info, graph)))
    _write_sheet(sheet, stats_rows)

    # Co-author edges
    sheet = workbook.add_worksheet("Co-author edges")
    edges = top_edges(graph, limit=10_000)
    edge_rows = [list(edges.columns)] if not edges.empty else [["Author A", "Author B", "Papers together"]]
    if not edges.empty:
        edge_rows.extend(edges.to_numpy().tolist())
    _write_sheet(sheet, edge_rows)

    workbook.close()
