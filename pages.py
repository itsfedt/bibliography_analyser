"""Registry of analysis pages for the sidebar and Task menu."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Page:
    id: str
    menu_label: str
    description: str


# Canonical page identifiers — use these everywhere (menu, nav, show_info, export).
OVERVIEW = "overview"
KEYWORDS_AND_AUTHORS = "keywords_and_authors"
PUBLICATION_PER_TYPE = "publication_per_type"
AVERAGES_PER_TYPE = "averages_per_type"
PUBLICATION_PER_SOURCE = "publication_per_source"
PUBLICATION_WITH_DOI = "publication_with_doi"
PUBLICATION_PER_YEAR = "publication_per_year"
TOP_AUTHORS_KEYWORDS = "top_authors_keywords"
COAUTHOR_NETWORK = "coauthor_network"
COLLABORATION_STATS = "collaboration_stats"

PAGES: tuple[Page, ...] = (
    Page(
        OVERVIEW,
        "Overview",
        "Dataset summary at a glance. Use the sidebar to open detailed analyses.",
    ),
    Page(
        KEYWORDS_AND_AUTHORS,
        "Publications",
        "Each publication with author and keyword counts.",
    ),
    Page(
        PUBLICATION_PER_TYPE,
        "By type",
        "How many publications fall into each publication type.",
    ),
    Page(
        AVERAGES_PER_TYPE,
        "Averages by type",
        "Average authors, keywords, and pages per publication type (mean with std).",
    ),
    Page(
        PUBLICATION_PER_SOURCE,
        "By source",
        "Publication counts by source / venue title.",
    ),
    Page(
        PUBLICATION_WITH_DOI,
        "DOI coverage",
        "How many publications include a usable DOI.",
    ),
    Page(
        PUBLICATION_PER_YEAR,
        "By year",
        "Publication frequency over time.",
    ),
    Page(
        TOP_AUTHORS_KEYWORDS,
        "Top authors & keywords",
        "Most frequent authors and keywords in the current filter.",
    ),
    Page(
        COAUTHOR_NETWORK,
        "Co-author network",
        "Authors as nodes; joint papers as weighted edges. Tune Top N and min weight below.",
    ),
    Page(
        COLLABORATION_STATS,
        "Collaboration",
        "Collaboration intensity metrics for the current dataset.",
    ),
)

PAGE_BY_ID = {page.id: page for page in PAGES}
PAGE_ORDER = [page.id for page in PAGES]


def next_page(current: str) -> str:
    idx = PAGE_ORDER.index(current)
    return PAGE_ORDER[min(idx + 1, len(PAGE_ORDER) - 1)]


def prev_page(current: str) -> str:
    idx = PAGE_ORDER.index(current)
    return PAGE_ORDER[max(idx - 1, 0)]
