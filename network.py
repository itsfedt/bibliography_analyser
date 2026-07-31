"""Co-author (and keyword) network construction, metrics, and plotting."""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable, Union

import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from analysis import Information, split_multi_value

PathLike = Union[str, Path]


@dataclass(frozen=True)
class CollaborationStats:
    papers: int
    unique_authors: int
    avg_authors_per_paper: float
    solo_share_pct: float
    edges: int
    components: int
    largest_component_size: int


def _author_lists(frame: pd.DataFrame) -> list[list[str]]:
    lists: list[list[str]] = []
    for value in frame["Authors"]:
        authors = split_multi_value(value)
        # Preserve unique authors within a paper while keeping stable order.
        seen: set[str] = set()
        unique: list[str] = []
        for author in authors:
            if author not in seen:
                seen.add(author)
                unique.append(author)
        lists.append(unique)
    return lists


def pairwise_edges(item_lists: Iterable[Iterable[str]]) -> Counter[tuple[str, str]]:
    """Count unordered co-occurrence pairs across lists."""
    weights: Counter[tuple[str, str]] = Counter()
    for items in item_lists:
        unique = sorted(set(items))
        for left, right in combinations(unique, 2):
            weights[(left, right)] += 1
    return weights


def build_coauthor_graph(info: Information) -> nx.Graph:
    """Build an undirected weighted co-author graph from bibliographic rows."""
    frame = info.get_info()
    graph = nx.Graph()
    if frame.empty:
        return graph

    author_lists = _author_lists(frame)
    paper_counts: Counter[str] = Counter()
    for authors in author_lists:
        paper_counts.update(authors)

    for author, count in paper_counts.items():
        graph.add_node(author, papers=count)

    for (left, right), weight in pairwise_edges(author_lists).items():
        graph.add_edge(left, right, weight=weight)

    return graph


def filter_graph(
    graph: nx.Graph,
    *,
    top_n_nodes: int | None = 10,
    min_edge_weight: int = 1,
    hide_isolates: bool = True,
) -> nx.Graph:
    """Return a drawable subgraph limited by degree / edge weight."""
    if graph.number_of_nodes() == 0:
        return graph.copy()

    working = graph.copy()
    weak_edges = [
        (u, v)
        for u, v, data in working.edges(data=True)
        if data.get("weight", 1) < min_edge_weight
    ]
    working.remove_edges_from(weak_edges)

    if top_n_nodes is not None and working.number_of_nodes() > top_n_nodes:
        ranked = sorted(
            working.nodes(),
            key=lambda n: (working.degree(n), working.nodes[n].get("papers", 0), n),
            reverse=True,
        )
        keep = set(ranked[:top_n_nodes])
        working = working.subgraph(keep).copy()

    if hide_isolates:
        isolates = list(nx.isolates(working))
        working.remove_nodes_from(isolates)

    return working


def top_edges(graph: nx.Graph, limit: int = 20) -> pd.DataFrame:
    rows = []
    for left, right, data in graph.edges(data=True):
        a, b = sorted((left, right))
        rows.append([a, b, data.get("weight", 1)])
    frame = pd.DataFrame(rows, columns=["Author A", "Author B", "Papers together"])
    if frame.empty:
        return frame
    return frame.sort_values(
        by=["Papers together", "Author A", "Author B"],
        ascending=[False, True, True],
    ).head(limit)


def top_frequency_table(counts: dict[str, int], limit: int = 20, label: str = "Item") -> pd.DataFrame:
    rows = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]
    return pd.DataFrame(rows, columns=[label, "Count"])


def overview_metrics(info: Information, graph: nx.Graph | None = None) -> list[tuple[str, str]]:
    """Compact KPI pairs for the Overview dashboard."""
    stats = collaboration_stats(info, graph)
    total, with_doi = info.doi_summary()
    doi_pct = f"{(100.0 * with_doi / total):.1f}%" if total else "n/a"
    year_min, year_max = info.year_bounds()
    if year_min is None:
        year_span = "n/a"
    elif year_min == year_max:
        year_span = str(year_min)
    else:
        year_span = f"{year_min}–{year_max}"

    top_author = "n/a"
    if info.get_authors():
        name, count = max(info.get_authors().items(), key=lambda item: (item[1], item[0]))
        top_author = f"{name} ({count})"

    top_keyword = "n/a"
    if info.get_keywords():
        name, count = max(info.get_keywords().items(), key=lambda item: (item[1], item[0]))
        top_keyword = f"{name} ({count})"

    return [
        ("Publications", str(stats.papers)),
        ("Unique authors", str(stats.unique_authors)),
        ("Year span", year_span),
        ("DOI coverage", f"{with_doi}/{total} ({doi_pct})"),
        ("Avg authors / paper", f"{stats.avg_authors_per_paper:.2f}"),
        ("Solo-authored", f"{stats.solo_share_pct:.1f}%"),
        ("Co-author links", str(stats.edges)),
        ("Top author", top_author),
        ("Top keyword", top_keyword),
        ("Largest component", str(stats.largest_component_size)),
    ]


def plot_ranking_bars(
    counts: dict[str, int],
    *,
    limit: int = 12,
    title: str = "Top items",
    xlabel: str = "Count",
):
    table = top_frequency_table(counts, limit=limit, label="Item")
    fig, ax = plt.subplots(figsize=(7, 4.5))
    if table.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center")
        ax.set_axis_off()
        ax.set_title(title)
        fig.tight_layout()
        return fig

    names = list(reversed(table["Item"].tolist()))
    values = list(reversed(table["Count"].tolist()))
    ax.barh(names, values, color="#2FA572")
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.grid(True, axis="x", alpha=0.25)
    fig.tight_layout()
    return fig


def collaboration_stats(info: Information, graph: nx.Graph | None = None) -> CollaborationStats:
    frame = info.get_info()
    graph = graph if graph is not None else build_coauthor_graph(info)
    papers = len(frame)
    if papers == 0:
        return CollaborationStats(0, 0, 0.0, 0.0, 0, 0, 0)

    author_counts = frame["Number of Authors"]
    solo = int((author_counts == 1).sum())
    components = list(nx.connected_components(graph)) if graph.number_of_nodes() else []
    largest = max((len(c) for c in components), default=0)

    return CollaborationStats(
        papers=papers,
        unique_authors=graph.number_of_nodes(),
        avg_authors_per_paper=float(author_counts.mean()),
        solo_share_pct=100.0 * solo / papers,
        edges=graph.number_of_edges(),
        components=len(components),
        largest_component_size=largest,
    )


def stats_as_rows(stats: CollaborationStats) -> list[tuple[str, Any]]:
    return [
        ("Papers", stats.papers),
        ("Unique authors", stats.unique_authors),
        ("Avg authors / paper", round(stats.avg_authors_per_paper, 2)),
        ("Solo-authored %", round(stats.solo_share_pct, 1)),
        ("Co-author edges", stats.edges),
        ("Connected components", stats.components),
        ("Largest component size", stats.largest_component_size),
    ]


def plot_coauthor_network(
    graph: nx.Graph,
    *,
    show_labels: bool = True,
    title: str = "Co-author network",
):
    """Return a matplotlib Figure for the co-author network."""
    fig, ax = plt.subplots(figsize=(8, 5))
    if graph.number_of_nodes() == 0:
        ax.text(0.5, 0.5, "No co-authorship edges to display", ha="center", va="center")
        ax.set_axis_off()
        ax.set_title(title)
        fig.tight_layout()
        return fig

    degrees = dict(graph.degree())
    weights = [data.get("weight", 1) for _, _, data in graph.edges(data=True)]
    pos = nx.spring_layout(graph, seed=42, k=1.2 / max(graph.number_of_nodes(), 1) ** 0.5)

    node_sizes = [200 + 40 * degrees[n] for n in graph.nodes()]
    nx.draw_networkx_nodes(
        graph,
        pos,
        ax=ax,
        node_size=node_sizes,
        node_color="#2FA572",
        alpha=0.9,
    )
    nx.draw_networkx_edges(
        graph,
        pos,
        ax=ax,
        width=[0.5 + 0.8 * w for w in weights] if weights else 1.0,
        alpha=0.55,
        edge_color="#666666",
    )
    if show_labels:
        labels = {n: n if len(n) <= 18 else n[:15] + "…" for n in graph.nodes()}
        nx.draw_networkx_labels(graph, pos, labels=labels, ax=ax, font_size=7)

    ax.set_title(title)
    ax.set_axis_off()
    fig.tight_layout()
    return fig


def export_edges_csv(graph: nx.Graph, file_path: PathLike) -> None:
    path = Path(file_path)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["author_a", "author_b", "weight"])
        for left, right, data in sorted(
            graph.edges(data=True),
            key=lambda item: (-item[2].get("weight", 1), item[0], item[1]),
        ):
            a, b = sorted((left, right))
            writer.writerow([a, b, data.get("weight", 1)])


def export_network_png(graph: nx.Graph, file_path: PathLike, *, show_labels: bool = True) -> None:
    fig = plot_coauthor_network(graph, show_labels=show_labels)
    fig.savefig(str(file_path), dpi=150, bbox_inches="tight")
    plt.close(fig)
