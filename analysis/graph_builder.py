"""Module 1 (graph half) -- Interaction graph construction.

Reads the CSV dataset produced by :mod:`analysis.synthetic_network` and builds a
weighted, directed NetworkX interaction graph.

Edge weights encode interaction strength:

    follow  = 1.0
    like    = 1.0
    comment = 2.0
    share   = 3.0

Node attributes carry ground-truth metadata (``is_bot``, ``cluster_id``) plus an
``activity_times`` list used by Module 2 for temporal-synchrony analysis.
"""

import csv
import os

import networkx as nx

EDGE_WEIGHTS = {"follow": 1.0, "like": 1.0, "comment": 2.0, "share": 3.0}

INTERACTION_TYPES = ("like", "comment", "share")


def _load_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _add_weighted_edge(G, u, v, kind, ts):
    """Add (or strengthen) an edge ``u -> v`` of kind ``kind`` at time ``ts``."""
    G.nodes[u].setdefault("activity_times", []).append(ts)
    G.nodes[v].setdefault("activity_times", []).append(ts)
    if G.has_edge(u, v):
        G[u][v]["weight"] += EDGE_WEIGHTS[kind]
        G[u][v]["counts"][kind] = G[u][v]["counts"].get(kind, 0) + 1
        G[u][v]["timestamps"].append(ts)
    else:
        G.add_edge(u, v, weight=EDGE_WEIGHTS[kind],
                   counts={kind: 1}, timestamps=[ts])


def build_interaction_graph(data_dir="data"):
    """Build the weighted directed interaction graph from the CSV dataset."""
    users = _load_csv(os.path.join(data_dir, "users.csv"))
    follows = _load_csv(os.path.join(data_dir, "follows.csv"))
    interactions = _load_csv(os.path.join(data_dir, "interactions.csv"))

    G = nx.DiGraph()
    for row in users:
        G.add_node(
            int(row["user_id"]),
            username=row["username"],
            is_bot=int(row["is_bot"]),
            cluster_id=int(row["cluster_id"]),
            created_at=int(row["created_at"]),
            activity_times=[],
            interaction_counts={"like": 0, "comment": 0, "share": 0},
        )

    for row in follows:
        u, v, ts = int(row["follower_id"]), int(row["followee_id"]), int(row["timestamp"])
        _add_weighted_edge(G, u, v, "follow", ts)

    for row in interactions:
        u, v = int(row["user_id"]), int(row["author_id"])
        itype, ts = row["interaction_type"], int(row["timestamp"])
        if u == v:
            continue
        G.nodes[u]["interaction_counts"][itype] += 1
        _add_weighted_edge(G, u, v, itype, ts)

    return G


def follow_graph(G):
    """Subgraph containing only follow edges (shares node attributes)."""
    H = nx.DiGraph()
    for n, attrs in G.nodes(data=True):
        H.add_node(n, **attrs)
    for u, v, d in G.edges(data=True):
        if "follow" in d.get("counts", {}):
            H.add_edge(u, v, weight=1.0, counts=dict(d["counts"]),
                       timestamps=list(d["timestamps"]))
    return H


def interaction_graph(G):
    """Subgraph containing only like/comment/share edges (no follows)."""
    H = nx.DiGraph()
    for n, attrs in G.nodes(data=True):
        H.add_node(n, **attrs)
    for u, v, d in G.edges(data=True):
        cnt = d.get("counts", {})
        if any(k in cnt for k in INTERACTION_TYPES):
            H.add_edge(u, v, weight=d["weight"], counts=dict(cnt),
                       timestamps=list(d["timestamps"]))
    return H


if __name__ == "__main__":
    g = build_interaction_graph()
    print("Nodes:", g.number_of_nodes(), "| Directed edges:", g.number_of_edges())
    print("Weighted in/out:", round(sum(d for _, _, d in g.edges(data=True)) / 2, 1))
