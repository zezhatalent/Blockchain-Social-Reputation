"""Module 2 -- Bot cluster detection via community analysis + temporal synchrony.

Pipeline
--------
1. **Community detection** on the weighted undirected interaction graph using
   NetworkX's modularity-based greedy algorithm (Louvain-style). Coordinated bot
   pods are internally densely connected (they follow each other), so they form
   their own communities.

2. **Temporal-synchrony analysis.** Every account's interaction timestamps are
   binned into fixed-length windows. Inside each community we measure pairwise
   Jaccard overlap of time-bins. Bots in an engagement pod fire at near-identical
   times, so they have anomalously high overlap; humans act at all hours and have
   near-zero overlap.

3. **Per-node bot scoring** combining synchrony, follow asymmetry, reciprocity
   and an IsolationForest anomaly score (scikit-learn). Accounts above a
   threshold are flagged as bots.

4. **Evaluation** against the ground-truth ``is_bot`` labels: precision, recall,
   F1.
"""

import math
from itertools import combinations

import networkx as nx
import numpy as np


def detect_communities(G, resolution=1.2):
    """Modularity-based community detection on the undirected weighted graph."""
    und = G.to_undirected()
    comms = nx.community.greedy_modularity_communities(
        und, weight="weight", resolution=resolution
    )
    return sorted((list(c) for c in comms), key=len, reverse=True)


def bin_activity(G, bin_seconds=3600):
    """Map each node to the set of time-bins its activity falls into."""
    all_times = [t for n in G.nodes() for t in G.nodes[n].get("activity_times", [])]
    if not all_times:
        return {}
    t0 = min(all_times)
    bins = {}
    for n in G.nodes():
        times = G.nodes[n].get("activity_times", [])
        bins[n] = {int((t - t0) // bin_seconds) for t in times}
    return bins


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


def community_stats(G, communities, bins, max_pairs=20000):
    """Per-community coordination + per-node synchrony scores.

    ``coordination`` is the mean pairwise time-bin Jaccard inside a community.
    ``node_sync`` for a member is the maximum of (mean-over-community, mean of
    its top-3 overlaps) -- resilient to a bot pod being absorbed into a larger
    community.
    """
    stats = []
    node_sync = {}
    rng = np.random.default_rng(0)
    for ci, members in enumerate(communities):
        pairs = list(combinations(members, 2))
        if len(pairs) > max_pairs:
            idx = rng.choice(len(pairs), size=max_pairs, replace=False)
            pairs = [pairs[i] for i in idx]
        scores = [_jaccard(bins.get(a, set()), bins.get(b, set())) for a, b in pairs]
        coordination = float(np.mean(scores)) if scores else 0.0
        stats.append({
            "community_id": ci,
            "size": len(members),
            "coordination": round(coordination, 4),
            "members": members,
        })
        for a in members:
            others = [m for m in members if m != a]
            if not others:
                node_sync[a] = 0.0
                continue
            vals = [_jaccard(bins.get(a, set()), bins.get(b, set())) for b in others]
            mean_all = float(np.mean(vals))
            top3 = float(np.mean(sorted(vals, reverse=True)[:3]))
            node_sync[a] = max(mean_all, top3)
    return stats, node_sync


def _anomaly_scores(X):
    """IsolationForest anomaly score in [0, 1] (1 = most anomalous)."""
    from sklearn.ensemble import IsolationForest

    model = IsolationForest(n_estimators=200, contamination=0.25, random_state=0)
    raw = model.fit(X).score_samples(X)
    lo, hi = float(raw.min()), float(raw.max())
    norm = (raw - lo) / (hi - lo) if hi > lo else np.ones_like(raw)
    return 1.0 - norm


def score_bots(G, node_sync):
    """Per-node bot probability combining synchrony, follow asymmetry,
    reciprocity and an IsolationForest anomaly score."""
    nodes = list(G.nodes())
    sync, ratio, nonrecip = [], [], []
    features = {}
    for n in nodes:
        out_f = sum(1 for _, _v, d in G.out_edges(n, data=True) if "follow" in d.get("counts", {}))
        in_f = sum(1 for _u, _v, d in G.in_edges(n, data=True) if "follow" in d.get("counts", {}))
        neighbors = {v for _u, v in G.out_edges(n)}
        recip = sum(1 for v in neighbors if G.has_edge(v, n)) / max(len(neighbors), 1)
        f = {
            "follow_out": out_f,
            "follow_in": in_f,
            "follow_ratio": (out_f + 1) / (in_f + 1),
            "reciprocity": recip,
            "sync_score": node_sync.get(n, 0.0),
            "community_id": -1,
        }
        features[n] = f
        sync.append(f["sync_score"])
        ratio.append(math.log1p(f["follow_ratio"]))
        nonrecip.append(1.0 - recip)

    X = np.column_stack([np.array(sync), np.array(ratio), np.array(nonrecip)])
    anom = _anomaly_scores(X)

    def _norm(a):
        a = np.asarray(a, dtype=float)
        lo, hi = a.min(), a.max()
        return (a - lo) / (hi - lo) if hi > lo else np.zeros_like(a)

    sync_n = _norm(sync)
    ratio_n = _norm(ratio)
    nonrecip_n = _norm(nonrecip)

    for i, n in enumerate(nodes):
        bot_score = 0.45 * sync_n[i] + 0.35 * anom[i] + 0.15 * ratio_n[i] + 0.05 * nonrecip_n[i]
        features[n]["bot_score"] = float(np.clip(bot_score, 0.0, 1.0))
        features[n]["anomaly_score"] = float(anom[i])
        features[n]["is_flag"] = bool(features[n]["bot_score"] >= 0.5)
    return features


def detect_bots(G, resolution=1.2, bin_seconds=3600, threshold=0.5):
    """Run the full Module 2 pipeline. Returns a JSON-able result dict."""
    communities = detect_communities(G, resolution=resolution)
    bins = bin_activity(G, bin_seconds=bin_seconds)
    comm_stats, node_sync = community_stats(G, communities, bins)
    features = score_bots(G, node_sync)

    # attach community ids to features
    for ci, members in enumerate(communities):
        for m in members:
            features[m]["community_id"] = ci

    flagged = [int(n) for n in G.nodes() if features[n]["is_flag"]]

    truth = np.array([G.nodes[n]["is_bot"] == 1 for n in G.nodes()])
    pred = np.array([features[n]["is_flag"] for n in G.nodes()])
    tp = int(np.sum(truth & pred))
    fp = int(np.sum((~truth) & pred))
    fn = int(np.sum(truth & (~pred)))
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0

    return {
        "communities": comm_stats,
        "features": features,
        "flagged_users": flagged,
        "evaluation": {
            "true_bots": int(np.sum(truth)),
            "flagged": len(flagged),
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
        },
    }


if __name__ == "__main__":
    from .graph_builder import build_interaction_graph

    graph = build_interaction_graph()
    res = detect_bots(graph)
    print("Evaluation:", res["evaluation"])
    for c in res["communities"][:8]:
        print("  community", c["community_id"], "size", c["size"], "coordination", c["coordination"])
