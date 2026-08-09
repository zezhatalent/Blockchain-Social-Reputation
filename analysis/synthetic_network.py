"""Module 1 (data half) -- Synthetic social-network generator with embedded bots.

Produces a deterministic CSV dataset under ``data/``:

* ``users.csv``           accounts (humans + planted bots, grouped in clusters)
* ``follows.csv``         directed follow edges (follower -> followee)
* ``posts.csv``           posts authored by humans
* ``interactions.csv``    like / comment / share events on posts
* ``generation_summary.json`` ground-truth metadata for evaluation

Bots are planted as coordinated "engagement pods": every bot in a cluster follows
the same target account and fires interactions at near-identical timestamps right
after the target publishes. That temporally-synchronized pattern is exactly the
signature Module 2 detects and Module 3 is robust to.

Everything is seeded, so runs are reproducible.
"""

import csv
import json
import os
from datetime import datetime

import numpy as np

SEED = 42
TIMESPAN_DAYS = 30
BIN_MINUTES = 60  # temporal-synchrony analysis bin width (kept consistent)

DEFAULTS = {
    "num_humans": 300,
    "num_bot_clusters": 6,
    "bots_per_cluster": (15, 25),
    "follows_per_human": (20, 80),
    "posts_per_human": (3, 12),
    "interactions_per_human": (40, 200),
    "bot_sync_window_seconds": 90,
}

TYPE_WEIGHTS = {"like": 0.60, "comment": 0.25, "share": 0.15}


def _rand_time(rng, start_ts, span):
    """Random unix timestamp inside the active window."""
    return int(start_ts + rng.uniform(0.0, span))


def generate(data_dir="data", config=None, seed=SEED):
    """Generate the full synthetic dataset. Returns the ground-truth summary dict."""
    os.makedirs(data_dir, exist_ok=True)
    cfg = dict(DEFAULTS)
    cfg.update(config or {})

    rng = np.random.default_rng(seed)

    n_humans = int(cfg["num_humans"])
    n_clusters = int(cfg["num_bot_clusters"])
    lo, hi = cfg["bots_per_cluster"]

    start = datetime(2026, 1, 1, 0, 0, 0)
    start_ts = int(start.timestamp())
    span = TIMESPAN_DAYS * 86400

    # ---------------------------------------------------------------- users
    users = []
    next_id = 0
    for i in range(n_humans):
        users.append({
            "user_id": next_id,
            "username": f"human_{i:04d}",
            "is_bot": 0,
            "cluster_id": -1,
            "created_at": int(start_ts - int(rng.integers(30, 800)) * 86400),
        })
        next_id += 1

    clusters = []
    for c in range(n_clusters):
        n_bots = int(rng.integers(lo, hi + 1))
        target = int(rng.integers(0, n_humans))
        members = []
        for k in range(n_bots):
            uid = next_id
            next_id += 1
            users.append({
                "user_id": uid,
                "username": f"bot_c{c}_k{k:03d}",
                "is_bot": 1,
                "cluster_id": c,
                "created_at": int(start_ts - int(rng.integers(5, 60)) * 86400),
            })
            members.append(uid)
        clusters.append({"id": c, "target": target, "members": members})

    n_total = len(users)

    # --------------------------------------------------------------- follows
    in_deg = [0] * n_total
    follows = []

    def add_follow(f, t, ts):
        follows.append([f, t, ts])
        in_deg[t] += 1

    # human -> human follows, preferential attachment on in-degree
    for u in range(n_humans):
        base = np.array(in_deg[:n_humans], dtype=float) + 1.0
        k = int(rng.integers(cfg["follows_per_human"][0], cfg["follows_per_human"][1] + 1))
        k = min(k, n_humans - 1)
        probs = base / base.sum()
        picks = rng.choice(n_humans, size=k, replace=False, p=probs)
        for v in picks:
            v = int(v)
            if v == u:
                continue
            add_follow(u, v, _rand_time(rng, start_ts, span))

    # bots: dense intra-cluster follows + follow target + influential humans
    for cl in clusters:
        target = cl["target"]
        members = cl["members"]
        for b in members:
            add_follow(b, target, _rand_time(rng, start_ts, span))
            for other in members:
                if other != b:
                    add_follow(b, other, _rand_time(rng, start_ts, span))
            base = np.array(in_deg[:n_humans], dtype=float) + 1.0
            k = min(int(rng.integers(3, 12)), n_humans)
            probs = base / base.sum()
            for v in rng.choice(n_humans, size=k, replace=False, p=probs):
                v = int(v)
                if v == target:
                    continue
                add_follow(b, v, _rand_time(rng, start_ts, span))

    # ---------------------------------------------------------------- posts
    posts = []
    post_id = 0
    author_posts = {}
    for u in range(n_humans):
        np_posts = int(rng.integers(cfg["posts_per_human"][0], cfg["posts_per_human"][1] + 1))
        ts_list = []
        for _ in range(np_posts):
            ts = _rand_time(rng, start_ts, span)
            posts.append([post_id, u, ts])
            ts_list.append(ts)
            post_id += 1
        author_posts[u] = ts_list

    # --------------------------------------------------------- interactions
    interactions = []
    types = list(TYPE_WEIGHTS)
    probs = list(TYPE_WEIGHTS.values())

    # realistic human background activity (spread over hours after publication)
    for u in range(n_humans):
        n_int = int(rng.integers(cfg["interactions_per_human"][0],
                                 cfg["interactions_per_human"][1] + 1))
        for _ in range(n_int):
            author = int(rng.integers(0, n_humans))
            if author == u:
                author = (author + int(rng.integers(1, n_humans))) % n_humans
            pool = author_posts.get(author, [])
            if not pool:
                continue
            pt = pool[int(rng.integers(0, len(pool)))]
            delay = rng.exponential(6 * 3600)  # mean ~6h after posting
            delay = min(delay, 3 * 86400)
            ts = int(min(pt + delay, start_ts + span))
            itype = str(rng.choice(types, p=probs))
            interactions.append([u, author, itype, ts])

    # coordinated bot engagement pods (tight time windows -> synchrony)
    for cl in clusters:
        target = cl["target"]
        members = cl["members"]
        pool = author_posts.get(target, [])
        if not pool:
            continue
        for pt in pool:
            burst_ts = int(min(pt + int(rng.integers(5, 40)), start_ts + span))
            for b in members:
                jitter = int(rng.integers(-cfg["bot_sync_window_seconds"],
                                          cfg["bot_sync_window_seconds"] + 1))
                ts = int(max(start_ts, min(burst_ts + jitter, start_ts + span)))
                itype = str(rng.choice(types, p=probs))
                interactions.append([b, target, itype, ts])

    # small "keep-alive" background activity for bots (still bursty)
    for b in range(n_humans, n_total):
        for _ in range(int(rng.integers(3, 10))):
            author = int(rng.integers(0, n_humans))
            pool = author_posts.get(author, [])
            if not pool:
                continue
            pt = pool[int(rng.integers(0, len(pool)))]
            ts = int(min(pt + rng.exponential(2 * 3600), start_ts + span))
            itype = str(rng.choice(types, p=probs))
            interactions.append([b, author, itype, ts])

    # --------------------------------------------------------------- output
    def write_csv(name, header, rows):
        with open(os.path.join(data_dir, name), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows(rows)

    # Convert user dicts to lists matching the header order
    header_users = ["user_id", "username", "is_bot", "cluster_id", "created_at"]
    user_rows = [[u[k] for k in header_users] for u in users]
    write_csv("users.csv", header_users, user_rows)
    write_csv("follows.csv", ["follower_id", "followee_id", "timestamp"], follows)
    write_csv("posts.csv", ["post_id", "author_id", "timestamp"], posts)
    write_csv("interactions.csv", ["user_id", "author_id", "interaction_type", "timestamp"], interactions)

    summary = {
        "seed": int(seed),
        "timespan_days": TIMESPAN_DAYS,
        "bin_minutes": BIN_MINUTES,
        "start_timestamp": start_ts,
        "num_users": n_total,
        "num_humans": n_humans,
        "num_bots": n_total - n_humans,
        "num_clusters": n_clusters,
        "num_follows": len(follows),
        "num_posts": len(posts),
        "num_interactions": len(interactions),
        "clusters": [
            {"id": c["id"], "target": c["target"], "size": len(c["members"])}
            for c in clusters
        ],
    }
    with open(os.path.join(data_dir, "generation_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    return summary


if __name__ == "__main__":
    s = generate()
    print("Users:", s["num_users"], "(humans:", s["num_humans"], ", bots:", s["num_bots"], ")")
    print("Follows:", s["num_follows"], "| Posts:", s["num_posts"], "| Interactions:", s["num_interactions"])
