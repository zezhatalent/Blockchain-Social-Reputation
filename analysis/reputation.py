"""Module 3 -- EigenTrust-inspired manipulation-resistant reputation scoring.

How it works
------------
* **Local trust.** Each account ``i`` distributes its outgoing interaction weight
  over the accounts it interacted with, forming a row-stochastic matrix ``C``
  where ``C[i][j]`` = how much ``i`` trusts ``j``.

* **Pre-trust vector ``p``.** Seeds trust on a small fraction of established
  humans (top weighted in-degree). This is the "verified seed" of the network.

* **Global trust.** Iterate the damped power method until convergence:

      t <- alpha * (C^T @ t) + (1 - alpha) * p

  Because trust only propagates through trusted accounts, a mob of untrusted bot
  accounts has almost no leverage over a target's reputation -- that is the
  manipulation resistance.

* **Evidence hashing.** Each user record (score + features) is serialized to a
  canonical string and SHA-256 hashed, so any off-chain tampering is detectable
  on-chain. A global hash covers the full table in sorted order.
"""

import hashlib
import json

import networkx as nx
import numpy as np

EVIDENCE_SCHEMA = "SocialReputation-v1"
DEFAULT_ALPHA = 0.85
DEFAULT_PRE_TRUST_FRACTION = 0.05


def build_trust_matrix(G, node_list):
    """Row-stochastic local-trust matrix C over ``node_list``."""
    idx = {n: i for i, n in enumerate(node_list)}
    n = len(node_list)
    C = np.zeros((n, n), dtype=float)
    for u, v, d in G.edges(data=True):
        i, j = idx[u], idx[v]
        C[i, j] += float(d.get("weight", 1.0))
    row_sums = C.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    return C / row_sums


def pretrust_vector(G, node_list, fraction=DEFAULT_PRE_TRUST_FRACTION):
    """Seed trust on the top ``fraction`` of humans by weighted in-degree."""
    n = len(node_list)
    p = np.zeros(n)
    deg = {u: float(G.in_degree(u, weight="weight")) for u in node_list}
    humans = [u for u in node_list if G.nodes[u].get("is_bot") == 0]
    if humans:
        k = max(1, int(round(fraction * len(humans))))
        top = sorted(humans, key=lambda u: deg[u], reverse=True)[:k]
        for u in top:
            p[node_list.index(u)] = 1.0
    if p.sum() == 0:
        p[:] = 1.0 / n
    else:
        p /= p.sum()
    return p


def eigentrust(C, p, alpha=DEFAULT_ALPHA, tol=1e-9, max_iter=500):
    """Damped power iteration converging to the global trust vector."""
    t = np.ones(C.shape[0]) / C.shape[0]
    for _ in range(max_iter):
        t_next = alpha * (C.T @ t) + (1.0 - alpha) * p
        if np.linalg.norm(t_next - t, ord=1) < tol:
            t = t_next
            break
        t = t_next
    return t


def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _evidence_string(user_id, score, bot_prob, trust):
    return f"{user_id}|{score:.6f}|{trust:.8f}|{bot_prob:.6f}|{EVIDENCE_SCHEMA}"


def compute_reputation(G, bot_features=None, alpha=DEFAULT_ALPHA,
                       pre_trust_fraction=DEFAULT_PRE_TRUST_FRACTION):
    """Compute global EigenTrust reputation with bot-probability dampening.

    ``bot_features`` is the ``features`` dict from :func:`bot_detector.detect_bots`
    (optional). Accounts with a high bot probability have their displayed score
    dampened (the core protection still comes from EigenTrust itself).

    Returns a dict with ``records``, ``global_evidence_hash`` and ``params``.
    """
    node_list = list(G.nodes())
    C = build_trust_matrix(G, node_list)
    p = pretrust_vector(G, node_list, pre_trust_fraction)
    t = eigentrust(C, p, alpha=alpha)

    trust = {u: float(t[i]) for i, u in enumerate(node_list)}
    tmax = max(trust.values()) or 1.0

    records = {}
    for u in node_list:
        base = 100.0 * trust[u] / tmax
        bot_prob = 0.0
        if bot_features and u in bot_features:
            bot_prob = float(bot_features[u].get("bot_score", 0.0))
        score = float(np.clip(base * (1.0 - 0.6 * bot_prob), 0.0, 100.0))
        uid = int(u)
        records[uid] = {
            "user_id": uid,
            "username": G.nodes[u].get("username", str(u)),
            "is_bot": bool(G.nodes[u].get("is_bot", 0)),
            "cluster": int(G.nodes[u].get("cluster_id", -1)),
            "score": round(score, 4),
            "trust": round(trust[u], 8),
            "bot_probability": round(bot_prob, 4),
            "evidence_hash": _sha256(_evidence_string(uid, score, bot_prob, trust[u])),
        }

    records_sorted = {k: records[k] for k in sorted(records)}
    global_hash = _sha256(json.dumps(records_sorted, sort_keys=True, default=str))

    return {
        "records": records,
        "global_evidence_hash": global_hash,
        "params": {
            "alpha": alpha,
            "pre_trust_fraction": pre_trust_fraction,
            "n_users": len(node_list),
        },
    }


if __name__ == "__main__":
    from .graph_builder import build_interaction_graph

    graph = build_interaction_graph()
    res = compute_reputation(graph)
    ranked = sorted(res["records"].values(), key=lambda r: r["score"], reverse=True)
    print("Top 5:", [(r["username"], r["score"]) for r in ranked[:5]])
    print("Global evidence hash:", res["global_evidence_hash"])
