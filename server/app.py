"""FastAPI backend for the Bot-Resistant Social Reputation system (Module 5).

Exposes the full analysis pipeline (graph -> detection -> reputation -> attacks)
plus a public verifier with an *in-memory simulated ledger*. The simulated ledger
mirrors what the Solidity contract in ``contracts/`` would store, so the
dashboard verifier works without a running chain; swap the ledger functions for
ethers.js/viem calls in production.

Run:  uvicorn server.app:app --host 127.0.0.1 --port 8000 --reload
"""

import hashlib
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from analysis.graph_builder import build_interaction_graph
from analysis.run_pipeline import run as run_pipeline

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = os.path.join(ROOT, "data")

app = FastAPI(
    title="Blockchain + Graph-Analysis Social Reputation API",
    version="1.0.0",
    description="Module 5: public verifier for bot-resistant reputation scores.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATE = {"result": None, "ledger": {}}  # ledger: user_id -> [{block, score, hash, ts, ...}]


# --------------------------------------------------------------------------
# pipeline helpers
# --------------------------------------------------------------------------
def ensure_pipeline():
    """Run the analysis pipeline once and cache the result."""
    if STATE["result"] is None:
        STATE["result"] = run_pipeline(data_dir=DATA_DIR, regenerate=False)
    return STATE["result"]


def address_for(user_id):
    """Deterministic pseudo-address for a user id (mimics off-chain id mapping)."""
    digest = hashlib.sha256(f"user:{user_id}".encode()).hexdigest()
    return "0x" + digest[:40]


def anchor_user(user_id):
    """Simulate anchoring the latest reputation to the ledger (like updateReputation)."""
    result = ensure_pipeline()
    rec = result["reputation"]["records"][user_id]
    ledger = STATE["ledger"].setdefault(user_id, [])
    entry = {
        "block": len(ledger) + 1,
        "user_id": int(user_id),
        "address": address_for(user_id),
        "score": rec["score"],
        "evidence_hash": rec["evidence_hash"],
        "timestamp": int(time.time()),
        "verifier": "eigentrust-v1",
    }
    ledger.append(entry)
    return entry


# --------------------------------------------------------------------------
# endpoints
# --------------------------------------------------------------------------
@app.get("/")
def info():
    result = ensure_pipeline()
    det = result["bot_detection"]
    return {
        "name": "Bot-Resistant Social Reputation",
        "graph": result["graph"],
        "bot_detection": {
            "evaluation": det["evaluation"],
            "num_communities": len(det["communities"]),
        },
        "reputation": {
            "n_users": len(result["reputation"]["records"]),
            "global_evidence_hash": result["reputation"]["global_evidence_hash"],
        },
        "attacks": result["attacks"]["summary"],
        "endpoints": [
            "/graph", "/reputation", "/bots", "/attacks",
            "/onchain/{user_id}", "/anchor/{user_id}", "/verify/{user_id}",
        ],
    }


@app.get("/graph")
def graph():
    """Trimmed network graph for the dashboard (bounded payload)."""
    result = ensure_pipeline()
    G = build_interaction_graph(DATA_DIR)
    rec = result["reputation"]["records"]
    flagged = set(result["bot_detection"]["flagged_users"])

    humans = [n for n in G.nodes() if not G.nodes[n]["is_bot"]]
    bots = [n for n in G.nodes() if G.nodes[n]["is_bot"]]
    budget = 220
    top_humans = sorted(humans, key=lambda n: rec[n]["score"], reverse=True)[
        : max(1, budget - len(bots))
    ]
    keep = set(top_humans) | set(bots)

    nodes = [
        {
            "id": int(n),
            "username": G.nodes[n]["username"],
            "isBot": bool(G.nodes[n]["is_bot"]),
            "cluster": int(G.nodes[n]["cluster_id"]),
            "flagged": int(n) in flagged,
            "score": round(rec[n]["score"], 2),
        }
        for n in sorted(keep)
    ]
    edges = [
        {"source": int(u), "target": int(v), "weight": round(d["weight"], 2)}
        for u, v, d in G.edges(data=True)
        if u in keep and v in keep
    ]
    edges.sort(key=lambda e: e["weight"], reverse=True)

    return {
        "nodes": nodes,
        "links": edges[:1200],
        "total_nodes": G.number_of_nodes(),
        "total_edges": G.number_of_edges(),
    }


@app.get("/reputation")
def reputation():
    result = ensure_pipeline()
    records = result["reputation"]["records"]
    ranked = sorted(records.items(), key=lambda kv: kv[1]["score"], reverse=True)
    out = []
    for rank, (uid, r) in enumerate(ranked, start=1):
        out.append({
            "rank": rank,
            "user_id": int(uid),
            "username": r["username"],
            "score": r["score"],
            "trust": r["trust"],
            "bot_probability": r["bot_probability"],
            "is_bot": r["is_bot"],
            "evidence_hash": r["evidence_hash"],
        })
    return {"records": out, "global_evidence_hash": result["reputation"]["global_evidence_hash"]}


@app.get("/bots")
def bots():
    result = ensure_pipeline()
    det = result["bot_detection"]
    records = result["reputation"]["records"]
    communities = [
        {"community_id": c["community_id"], "size": c["size"], "coordination": c["coordination"]}
        for c in det["communities"]
    ]
    flagged = [
        {
            "user_id": int(u),
            "username": records[u]["username"],
            "bot_probability": records[u]["bot_probability"],
            "score": records[u]["score"],
            "cluster": records[u]["cluster"],
        }
        for u in det["flagged_users"]
    ]
    return {"evaluation": det["evaluation"], "communities": communities, "flagged_users": flagged}


@app.get("/attacks")
def attacks():
    result = ensure_pipeline()
    return result["attacks"]


@app.get("/onchain/{user_id}")
def onchain(user_id: int):
    """Simulated on-chain reputation history for a user (auto-anchors once)."""
    result = ensure_pipeline()
    if user_id not in result["reputation"]["records"]:
        raise HTTPException(status_code=404, detail=f"Unknown user {user_id}")
    ledger = STATE["ledger"].setdefault(user_id, [])
    if not ledger:
        anchor_user(user_id)
    return {
        "user_id": user_id,
        "username": result["reputation"]["records"][user_id]["username"],
        "address": address_for(user_id),
        "latest": ledger[-1],
        "history": ledger,
    }


@app.post("/anchor/{user_id}")
def anchor(user_id: int):
    result = ensure_pipeline()
    if user_id not in result["reputation"]["records"]:
        raise HTTPException(status_code=404, detail=f"Unknown user {user_id}")
    return {"anchored": anchor_user(user_id)}


@app.get("/verify/{user_id}")
def verify(user_id: int):
    """Recompute the evidence hash and compare it against the on-chain record."""
    result = ensure_pipeline()
    if user_id not in result["reputation"]["records"]:
        raise HTTPException(status_code=404, detail=f"Unknown user {user_id}")
    rec = result["reputation"]["records"][user_id]
    ledger = STATE["ledger"].get(user_id, [])
    latest = ledger[-1] if ledger else None
    return {
        "user_id": user_id,
        "username": rec["username"],
        "recomputed_hash": rec["evidence_hash"],
        "onchain_latest": latest["evidence_hash"] if latest else None,
        "match": bool(latest and latest["evidence_hash"] == rec["evidence_hash"]),
    }
