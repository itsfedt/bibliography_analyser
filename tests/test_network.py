"""Tests for co-author network construction and helpers."""

from __future__ import annotations

import pandas as pd

from analysis import Information
from network import (
    build_coauthor_graph,
    collaboration_stats,
    export_edges_csv,
    filter_graph,
    overview_metrics,
    pairwise_edges,
    top_edges,
)


def _info_from_authors(rows: list[dict]) -> Information:
    frame = pd.DataFrame(rows)
    # Fill required columns with placeholders.
    for col, default in [
        ("Publication Type", "Journal"),
        ("Article Title", "T"),
        ("Source Title", "S"),
        ("Author Keywords", ""),
        ("Keywords Plus", ""),
        ("Document Type", "Article"),
        ("Publication Year", 2020),
        ("ISSN", "0000-0000"),
        ("DOI", "10.0/x"),
        ("Number of Pages", 10),
        ("Source", "WoS"),
    ]:
        if col not in frame.columns:
            frame[col] = default
    info = Information()
    info.upload_info(frame)
    return info


def test_pairwise_edges_counts_shared_papers():
    weights = pairwise_edges(
        [
            ["Ada", "Grace"],
            ["Ada", "Grace", "Alan"],
            ["Ada"],
        ]
    )
    assert weights[("Ada", "Grace")] == 2
    assert weights[("Ada", "Alan")] == 1
    assert weights[("Alan", "Grace")] == 1


def test_build_coauthor_graph_and_top_edges():
    info = _info_from_authors(
        [
            {"Authors": "Ada L.; Grace H.", "Publication Year": 2019, "Article Title": "A"},
            {"Authors": "Ada L.; Alan T.", "Publication Year": 2020, "Article Title": "B"},
            {"Authors": "Ada L.; Grace H.", "Publication Year": 2021, "Article Title": "C"},
        ]
    )
    graph = build_coauthor_graph(info)
    assert graph.number_of_nodes() == 3
    assert graph["Ada L."]["Grace H."]["weight"] == 2
    assert graph["Ada L."]["Alan T."]["weight"] == 1

    edges = top_edges(graph, limit=5)
    assert edges.iloc[0]["Papers together"] == 2
    assert set(edges.iloc[0][["Author A", "Author B"]]) == {"Ada L.", "Grace H."}


def test_filter_graph_min_weight_and_top_n():
    info = _info_from_authors(
        [
            {"Authors": "A; B"},
            {"Authors": "A; B"},
            {"Authors": "A; C"},
            {"Authors": "D"},
        ]
    )
    graph = build_coauthor_graph(info)
    filtered = filter_graph(graph, top_n_nodes=10, min_edge_weight=2, hide_isolates=True)
    assert filtered.number_of_edges() == 1
    assert set(filtered.nodes()) == {"A", "B"}


def test_collaboration_stats_and_year_filter():
    info = _info_from_authors(
        [
            {"Authors": "Ada L.", "Publication Year": 2018},
            {"Authors": "Ada L.; Grace H.", "Publication Year": 2020},
            {"Authors": "Alan T.; Grace H.", "Publication Year": 2022},
        ]
    )
    stats = collaboration_stats(info)
    assert stats.papers == 3
    assert stats.unique_authors == 3
    assert stats.edges == 2
    assert round(stats.solo_share_pct, 1) == 33.3

    filtered = info.filter_by_year(2020, 2022)
    assert len(filtered.get_info()) == 2
    assert "Ada L." in filtered.get_authors()


def test_export_edges_csv(tmp_path):
    info = _info_from_authors([{"Authors": "A; B"}, {"Authors": "A; B; C"}])
    graph = build_coauthor_graph(info)
    out = tmp_path / "edges.csv"
    export_edges_csv(graph, out)
    text = out.read_text(encoding="utf-8")
    assert "author_a,author_b,weight" in text
    assert "A,B,2" in text


def test_overview_metrics_contains_core_kpis():
    info = _info_from_authors(
        [
            {"Authors": "Ada L.; Grace H.", "Publication Year": 2020},
            {"Authors": "Ada L.", "Publication Year": 2021, "DOI": ""},
        ]
    )
    metrics = dict(overview_metrics(info))
    assert metrics["Publications"] == "2"
    assert metrics["Unique authors"] == "2"
    assert "2020" in metrics["Year span"]
    assert "DOI coverage" in metrics
