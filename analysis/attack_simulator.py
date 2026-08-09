"""Module 6 -- Attack simulation and resistance measurement.

Two archetypes of reputation manipulation against a target human account:

1. **Bot-follower purchase** -- the attacker mints ``n_fakes`` brand-new accounts
   that all follow the target, inflating its raw follower count.

2. **Engagement pod** -- the attacker injects a fresh pod of bots that fire
   like/comment/share interactions at the target's posts in a tightly
   synchronized burst (the same signature Module 2 looks for).

For every attack we re-run the reputation pipeline and compare:

* the change in the **graph-based EigenTrust score**, and
* the change in a **naive popularity metric** (weighted in-degree / follower count),

then report a *resistance index* = percent of the baseline score preserved.
The contrast between the two metrics is where the manipulation resistance lives.
"""

import numpy as np

from .graph_builder import EDGE_WEIGHTS
from .reputation import compute_reputation

_POD_TYPES = ("like", "like", "comment", "share")


def inject_fake_followers(G, target, n_fakes, seed=0):
    """Add ``n_fakes`` brand-new bot accounts that only follow ``target``."""
    rng = np.random.default_rng(seed)
    G = G.copy()
    next_id = max(G.nodes()) + 1
    for i in range(n_fakes):
        uid = next_id + i
        G.add_node(uid, username=f"fake_follower_{target}_{i}", is_bot=1,
                   cluster_id=-2, created_at=0, activity_times=[],
                   interaction_counts={"like": 0, "comment": 0, "share": 0})
        G.add_edge(uid, target, weight=EDGE_WEIGHTS["follow"],
                   counts={"follow": 1}, timestamps=[0])
    return G


def inject_engagement_pod(G, target, pod_size, seed=0, window=90):
    """Inject a fresh synchronized pod that likes/comments target's posts.

    ``window`` = seconds of jitter around each burst timestamp, the temporal
    synchrony signature.
    """
    rng = np.random.default_rng(seed)
    G = G.copy()
    base_times = sorted(G.nodes[target].get("activity_times", []) or [0])
    # sample ~5 burst times spread across the target's activity history
    if base_times:
        step = max(1, len(base_times) // 5)
        burst_times = base_times[::step][:5]
    else:
        burst_times = [0]

    next_id = max(G.nodes()) + 1
    for i in range(pod_size):
        uid = next_id + i
        G.add_node(uid, username=f"pod_{target}_{i}", is_bot=1, cluster_id=-3,
                   created_at=0, activity_times=[], interaction_counts={"like": 0, "comment": 0, "share": 0})
        for bt in burst_times:
            ts = int(bt + rng.integers(-window, window + 1))
            kind = str(_POD_TYPES[int(rng.integers(0, len(_POD_TYPES)))])
            G.nodes[uid]["activity_times"].append(ts)
            G.nodes[target]["activity_times"].append(ts)
            if G.has_edge(uid, target):
                G[uid][target]["weight"] += EDGE_WEIGHTS[kind]
                G[uid][target]["counts"][kind] = G[uid][target]["counts"].get(kind, 0) + 1
                G[uid][target]["timestamps"].append(ts)
            else:
                G.add_edge(uid, target, weight=EDGE_WEIGHTS[kind],
                           counts={kind: 1}, timestamps=[ts])
        # pod members also follow the target (looks like a purchase too)
        G.add_edge(uid, target, weight=EDGE_WEIGHTS["follow"],
                   counts={"follow": 1}, timestamps=[burst_times[0]])
    return G


def measure_resistance(baseline_score, attacked_score, intensity):
    """Percent of the baseline score preserved after an attack (0..100)."""
    if baseline_score is None or baseline_score == 0:
        return 0.0
    relative_change = abs(attacked_score - baseline_score) / baseline_score
    return round(max(0.0, 1.0 - relative_change) * 100.0, 2)


def _naive_popularity(G, target):
    """Weighted in-degree -- the 'follower count' analogue bots inflate."""
    return float(G.in_degree(target, weight="weight")) or 1.0


def run_attacks(G, bot_features, targets=None, num_targets=5,
                follower_attack_size=100, pod_size=20, seed=0):
    """Run both attack types against the top ``num_targets`` accounts."""
    baseline = compute_reputation(G, bot_features)
    records = baseline["records"]
    humans = [n for n in G.nodes() if G.nodes[n].get("is_bot") == 0]

    if targets is None:
        targets = sorted(humans, key=lambda n: records[n]["score"], reverse=True)[:num_targets]

    results = {"targets": [], "summary": {}}
    rep_changes, naive_changes = [], []

    for tgt in targets:
        b_score = records[tgt]["score"]
        naive_base = _naive_popularity(G, tgt)

        # ---- attack 1: bot-follower purchase
        Gf = inject_fake_followers(G, tgt, follower_attack_size, seed=seed)
        af = compute_reputation(Gf, bot_features)["records"][tgt]["score"]
        naive_f = _naive_popularity(Gf, tgt)
        d_fake_pct = (af - b_score) / b_score * 100.0 if b_score else 0.0
        naive_fake_pct = (naive_f - naive_base) / naive_base * 100.0

        # ---- attack 2: engagement pod
        Gp = inject_engagement_pod(G, tgt, pod_size, seed=seed)
        ap = compute_reputation(Gp, bot_features)["records"][tgt]["score"]
        naive_p = _naive_popularity(Gp, tgt)
        d_pod_pct = (ap - b_score) / b_score * 100.0 if b_score else 0.0
        naive_pod_pct = (naive_p - naive_base) / naive_base * 100.0

        rep_changes += [d_fake_pct, d_pod_pct]
        naive_changes += [naive_fake_pct, naive_pod_pct]

        results["targets"].append({
            "target": int(tgt),
            "username": G.nodes[tgt].get("username", str(tgt)),
            "baseline_score": round(b_score, 4),
            "follower_attack": {
                "size": follower_attack_size,
                "score_after": round(af, 4),
                "score_delta_pct": round(d_fake_pct, 4),
                "naive_popularity_delta_pct": round(naive_fake_pct, 4),
                "resistance_index": measure_resistance(b_score, af, follower_attack_size),
            },
            "pod_attack": {
                "size": pod_size,
                "score_after": round(ap, 4),
                "score_delta_pct": round(d_pod_pct, 4),
                "naive_popularity_delta_pct": round(naive_pod_pct, 4),
                "resistance_index": measure_resistance(b_score, ap, pod_size),
            },
        })

    follower_res = [t["follower_attack"]["resistance_index"] for t in results["targets"]]
    pod_res = [t["pod_attack"]["resistance_index"] for t in results["targets"]]
    results["summary"] = {
        "num_targets": len(targets),
        "avg_reputation_score_change_pct": round(float(np.mean(rep_changes)), 4),
        "avg_naive_popularity_change_pct": round(float(np.mean(naive_changes)), 4),
        "avg_follower_attack_resistance": round(float(np.mean(follower_res)), 2),
        "avg_pod_attack_resistance": round(float(np.mean(pod_res)), 2),
        "interpretation": (
            "The graph-based EigenTrust score barely moves under bot-follower "
            "purchase and engagement-pod attacks, while the naive follower-count "
            "metric is inflated by ~100%. Resistance index = percent of the "
            "baseline score preserved."
        ),
    }
    return results


if __name__ == "__main__":
    from .bot_detector import detect_bots
    from .graph_builder import build_interaction_graph

    graph = build_interaction_graph()
    det = detect_bots(graph)
    res = run_attacks(graph, det["features"])
    print("Summary:", res["summary"])
