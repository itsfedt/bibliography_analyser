"""Bibliographic data model and aggregate analytics."""

from __future__ import annotations

from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

REQUIRED_COLUMNS = [
    "Publication Type",
    "Authors",
    "Article Title",
    "Source Title",
    "Author Keywords",
    "Keywords Plus",
    "Document Type",
    "Publication Year",
    "ISSN",
    "DOI",
    "Number of Pages",
    "Source",
]

PRINTABLE_COLUMNS = [
    "Article Title",
    "Source Title",
    "Number of Keywords",
    "Number of Authors",
]

# Common alternate header names (case-insensitive) mapped to canonical columns.
COLUMN_ALIASES = {
    "publication type": "Publication Type",
    "pub type": "Publication Type",
    "authors": "Authors",
    "author": "Authors",
    "article title": "Article Title",
    "title": "Article Title",
    "source title": "Source Title",
    "journal": "Source Title",
    "source title (full)": "Source Title",
    "author keywords": "Author Keywords",
    "author keywords ": "Author Keywords",
    "keywords plus": "Keywords Plus",
    "keywords": "Author Keywords",
    "document type": "Document Type",
    "doc type": "Document Type",
    "publication year": "Publication Year",
    "year": "Publication Year",
    "py": "Publication Year",
    "issn": "ISSN",
    "doi": "DOI",
    "number of pages": "Number of Pages",
    "pages": "Number of Pages",
    "source": "Source",
}


def split_multi_value(value: Any) -> list[str]:
    """Split author/keyword cells that use ';', '.,', or ',' delimiters."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    if not isinstance(value, str):
        text = str(value).strip()
    else:
        text = value.strip()
    if not text:
        return []

    if ";" in text:
        parts = text.split(";")
    elif ".," in text:
        # WoS-style "Surname I., Surname I." — restore the period consumed by the delimiter.
        raw_parts = text.split(".,")
        parts = []
        for index, part in enumerate(raw_parts):
            cleaned = part.strip(" ;,")
            if not cleaned:
                continue
            if index < len(raw_parts) - 1 and not cleaned.endswith("."):
                cleaned = f"{cleaned}."
            parts.append(cleaned)
        return parts
    else:
        parts = text.split(",")

    return [part.strip(" ;,") for part in parts if part.strip(" ;,")]


def count_multi_value(value: Any) -> int:
    return len(split_multi_value(value))


def has_doi(value: Any) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "n/a", "na", "-"}:
        return False
    return True


class Information:
    def __init__(self) -> None:
        self.info = pd.DataFrame(columns=REQUIRED_COLUMNS)
        self.authors: dict[str, int] = {}
        self.keywords: dict[str, int] = {}
        self.publication_types: dict[str, int] = {}
        self.publication_years: dict[Any, int] = {}
        self.source_title: dict[str, int] = {}
        self.printable_columns = list(PRINTABLE_COLUMNS)

    def reset(self) -> None:
        self.__init__()

    def upload_info(self, data: pd.DataFrame) -> None:
        self.reset()
        frame = data.copy()
        for col in REQUIRED_COLUMNS:
            self.info[col] = frame[col]

        self.info["Number of Authors"] = self.info["Authors"].apply(count_multi_value)
        self.info["Number of Keywords"] = (
            self.info["Author Keywords"].apply(count_multi_value)
            + self.info["Keywords Plus"].apply(count_multi_value)
        )
        self.info["Publication Type"] = self.info["Publication Type"].fillna("(not mention)")
        self.info["Has DOI"] = self.info["DOI"].apply(has_doi)

        self._set_authors()
        self._set_keywords()
        self._set_publication_types()
        self._set_publication_years()
        self._set_source_title()

    def _set_authors(self) -> None:
        for value in self.info["Authors"]:
            for author in split_multi_value(value):
                self.authors[author] = self.authors.get(author, 0) + 1

    def _set_keywords(self) -> None:
        for column in ("Author Keywords", "Keywords Plus"):
            for value in self.info[column]:
                for keyword in split_multi_value(value):
                    self.keywords[keyword] = self.keywords.get(keyword, 0) + 1

    def _set_publication_types(self) -> None:
        for value in self.info["Publication Type"]:
            if pd.isna(value):
                key = "(Not mention)"
            else:
                key = value
            self.publication_types[key] = self.publication_types.get(key, 0) + 1

    def _set_publication_years(self) -> None:
        for value in self.info["Publication Year"]:
            if pd.isna(value):
                key: Any = "(Not mention)"
            else:
                try:
                    key = int(value)
                except (TypeError, ValueError):
                    key = str(value)
            self.publication_years[key] = self.publication_years.get(key, 0) + 1

    def _set_source_title(self) -> None:
        for value in self.info["Source Title"]:
            if pd.isna(value):
                key = "(Not mention)"
            else:
                key = value
            self.source_title[key] = self.source_title.get(key, 0) + 1

    def get_info(self) -> pd.DataFrame:
        return self.info

    def get_printable_info(self) -> pd.DataFrame:
        return self.info[self.printable_columns]

    def get_authors(self) -> dict[str, int]:
        return self.authors

    def get_keywords(self) -> dict[str, int]:
        return self.keywords

    def get_publication_types(self) -> dict[str, int]:
        return self.publication_types

    def get_publication_years(self) -> dict[Any, int]:
        return self.publication_years

    def get_source_title(self) -> dict[str, int]:
        return self.source_title

    def doi_summary(self) -> tuple[int, int]:
        total = len(self.info)
        with_doi = int(self.info["Has DOI"].sum()) if total else 0
        return total, with_doi

    def year_bounds(self) -> tuple[int | None, int | None]:
        years = [y for y in self.publication_years if isinstance(y, int)]
        if not years:
            return None, None
        return min(years), max(years)

    def filter_by_year(
        self,
        year_from: int | None = None,
        year_to: int | None = None,
    ) -> "Information":
        """Return a new Information instance limited to the inclusive year range."""
        frame = self.info.copy()
        if frame.empty:
            return Information()

        years = pd.to_numeric(frame["Publication Year"], errors="coerce")
        mask = years.notna()
        if year_from is not None:
            mask &= years >= year_from
        if year_to is not None:
            mask &= years <= year_to

        filtered = Information()
        if mask.any():
            filtered.upload_info(frame.loc[mask, REQUIRED_COLUMNS])
        return filtered

    def averages(self) -> pd.DataFrame:
        rows = []
        for ptype, total in self.publication_types.items():
            subset = self.info[self.info["Publication Type"] == ptype]
            avg_authors = subset["Number of Authors"].mean()
            std_authors = round(subset["Number of Authors"].std(ddof=1), 2)
            avg_keywords = subset["Number of Keywords"].mean()
            std_keywords = round(subset["Number of Keywords"].std(ddof=1), 2)
            avg_pages = subset["Number of Pages"].mean()
            std_pages = round(subset["Number of Pages"].std(ddof=1), 2)

            def fmt(avg: float, std: float) -> str:
                if pd.isna(avg):
                    return "n/a"
                avg_i = int(avg)
                if pd.isna(std):
                    return f"{avg_i}"
                return f"{avg_i} ({std})"

            rows.append(
                [
                    ptype,
                    total,
                    fmt(avg_authors, std_authors),
                    fmt(avg_keywords, std_keywords),
                    fmt(avg_pages, std_pages),
                ]
            )

        return pd.DataFrame(
            rows,
            columns=[
                "Publication Type",
                "Total",
                "Average of Authors",
                "Average of Keywords",
                "Average of Pages",
            ],
        )

    def plot_histogram(self):
        years = list(self.publication_years.keys())
        frequencies = list(self.publication_years.values())
        fig, ax = plt.subplots()
        ax.bar([str(y) for y in years], frequencies, color="skyblue")
        ax.set_xlabel("Publication Year")
        ax.set_ylabel("Frequency")
        ax.set_title("Publications per year")
        ax.tick_params(axis="x", labelrotation=45)
        ax.grid(True, axis="y", alpha=0.3)
        fig.tight_layout()
        return fig

    def plot_piechart(self):
        years = list(self.publication_years.keys())
        frequencies = list(self.publication_years.values())
        fig, ax = plt.subplots()
        ax.pie(frequencies, labels=[str(y) for y in years], autopct="%1.1f%%", startangle=140)
        ax.axis("equal")
        ax.set_title("Frequency of Publication")
        fig.tight_layout()
        return fig
