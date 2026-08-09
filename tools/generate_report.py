"""Generate ``docs/figures/*.png`` and ``docs/Project_Report.docx``.

Run from the project root:

    python tools/generate_report.py

The script ensures the analysis pipeline has run (generating the dataset and
``data/analysis_results.json``), then renders the key figures and builds a DOCX
report documenting the 6 modules, methodology, experiments and results.
"""

import json
import os
import sys
from pathlib import Path

# make the analysis package importable when run as a script
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
from docx import Document
from docx.shared import Inches

from analysis.graph_builder import build_interaction_graph
from analysis.run_pipeline import run as run_pipeline

DATA_DIR = os.path.join(ROOT, "data")
DOCS_DIR = os.path.join(ROOT, "docs")
FIG_DIR = os.path.join(DOCS_DIR, "figures")

SEED = 42


def _ensure_results():
    res_path = os.path.join(DATA_DIR, "analysis_results.json")
    if not os.path.exists(res_path):
        run_pipeline(data_dir=DATA_DIR, regenerate=False)
    with open(res_path, encoding="utf-8") as fh:
        return json.load(fh)


# --------------------------------------------------------------------------
# figures
# --------------------------------------------------------------------------
def fig_network():
    G = build_interaction_graph(DATA_DIR)
    nodes = list(G.nodes())
    sample = nodes if len(nodes) <= 500 else list(np.random.RandomState(SEED).choice(nodes, 500, replace=False))
    H = G.subgraph(sample)
    pos = nx.spring_layout(H, k=0.9, iterations=80, seed=SEED)

    colors = []
    for n in H.nodes():
        colors.append("#f85149" if H.nodes[n]["is_bot"] else "#58a6ff")

    plt.figure(figsize=(11, 8))
    nx.draw_networkx_edges(H, pos, alpha=0.12, width=0.4, edge_color="#8b949e")
    nx.draw_networkx_nodes(H, pos, node_size=34, node_color=colors, linewidths=0)
    plt.title("Interaction graph — red = planted bot accounts, blue = humans")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig_network.png"), dpi=150)
    plt.close()


def fig_degree():
    G = build_interaction_graph(DATA_DIR)
    degrees = [d for _, d in G.out_degree()]
    plt.figure(figsize=(8, 5))
    plt.hist(degrees, bins=50, color="#58a6ff", alpha=0.8)
    plt.xlabel("out-degree (follows + interactions)")
    plt.ylabel("accounts")
    plt.title("Out-degree distribution (heavy-tailed, scale-free-like)")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig_degree.png"), dpi=150)
    plt.close()


def fig_reputation(res):
    records = res["reputation"]["records"]
    ranked = sorted(records.values(), key=lambda r: r["score"], reverse=True)[:20]
    names = [r["username"] for r in ranked][::-1]
    scores = [r["score"] for r in ranked][::-1]
    cols = ["#f85149" if r["is_bot"] else "#58a6ff" for r in ranked][::-1]

    plt.figure(figsize=(10, 7))
    plt.barh(names, scores, color=cols)
    plt.xlabel("EigenTrust reputation score (0–100)")
    plt.title("Top-20 accounts by reputation — bots score near zero")
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig_reputation.png"), dpi=150)
    plt.close()


def fig_attacks(res):
    attacks = res["attacks"]
    targets = attacks["targets"]
    idx = np.arange(len(targets))
    width = 0.27

    plt.figure(figsize=(10, 6))
    b = [t["baseline_score"] for t in targets]
    f = [t["follower_attack"]["score_after"] for t in targets]
    p = [t["pod_attack"]["score_after"] for t in targets]
    plt.bar(idx - width, b, width, label="baseline", color="#3fb950")
    plt.bar(idx, f, width, label="after follower purchase", color="#58a6ff")
    plt.bar(idx + width, p, width, label="after engagement pod", color="#bc8cff")
    plt.ylabel("reputation score")
    plt.title("Attack resistance: EigenTrust score barely moves under attack")
    plt.xticks(idx, [t["username"] for t in targets], rotation=30, ha="right", fontsize=8)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "fig_attacks.png"), dpi=150)
    plt.close()


# --------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------
def _add_table(doc, header, rows):
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    for i, h in enumerate(header):
        hdr[i].text = h
    for r in rows:
        cells = table.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = str(v)


def build_report(res):
    os.makedirs(FIG_DIR, exist_ok=True)
    fig_network()
    fig_degree()
    fig_reputation(res)
    fig_attacks(res)

    doc = Document()
    doc.core_properties.title = "Blockchain + Graph-Analysis Based Bot-Resistant Social Reputation System"
    doc.core_properties.author = "Final Year Project Team"

    title = doc.add_heading("Project 19 — Blockchain + Graph-Analysis Based Bot-Resistant Social Reputation System", 0)
    doc.add_paragraph(
        "A manipulation-resistant social reputation system that detects coordinated bot "
        "behavior with graph community analysis and temporal-synchrony analysis, scores "
        "accounts with an EigenTrust-inspired algorithm, and anchors the scores and their "
        "cryptographic evidence hashes on a blockchain for public verification."
    )

    # ---- abstract
    doc.add_heading("Abstract", level=1)
    doc.add_paragraph(
        "Social platforms are undermined by coordinated bot networks that purchase followers "
        "and run synchronized engagement pods to inflate the reputation of target accounts. "
        "This project builds a reputation system that is structurally robust to such attacks. "
        "A synthetic social network with embedded bot clusters is generated, an interaction "
        "graph is constructed, and modularity-based community detection combined with "
        "temporal-synchrony analysis flags coordinated bot behavior with high precision and "
        "recall. An EigenTrust-inspired trust-propagation algorithm then computes reputation "
        "scores that are barely affected by bot-follower purchases or engagement-pod attacks, "
        "unlike naive follower-count metrics. Every score is shipped with a SHA-256 evidence "
        "hash and recorded on-chain through a Solidity smart contract, enabling a public, "
        "tamper-evident verifier."
    )

    # ---- module overview
    doc.add_heading("System Overview", level=1)
    _add_table(
        doc,
        ["Module", "Component", "Role"],
        [
            ["1", "Interaction Graph", "Synthetic data generator + NetworkX weighted directed graph (follow/like/comment/share)"],
            ["2", "Bot Cluster Detection", "Modularity community detection + temporal-synchrony analysis + IsolationForest anomaly scoring"],
            ["3", "Reputation Scoring", "EigenTrust-inspired damped trust propagation with per-user evidence hashes"],
            ["4", "Blockchain Anchoring", "Solidity smart contract storing score, evidence hash, timestamp per address"],
            ["5", "Public Verifier", "FastAPI backend + React dashboard for graph, scores, detection, attacks and on-chain lookup"],
            ["6", "Attack Simulation", "Bot-follower purchase and engagement-pod injection with resistance measurement"],
        ],
    )

    # ---- methodology
    doc.add_heading("Methodology", level=1)

    doc.add_heading("Module 1 — Interaction Graph", level=2)
    doc.add_paragraph(
        "A seeded synthetic dataset is generated with 300 humans and ~120 planted bots "
        "grouped into 6 engagement pods. Humans follow each other with preferential "
        "attachment and interact with posts at realistic delays (exponential, mean 6 h). "
        "Every bot in a pod follows the pod's target and fires like/comment/share events "
        "within a ±90 s window of the target's posts. A weighted directed NetworkX graph "
        "is then built with edge weights follow=1.0, like=1.0, comment=2.0, share=3.0."
    )
    doc.add_picture(os.path.join(FIG_DIR, "fig_network.png"), width=Inches(6.0))
    doc.add_caption("Interaction graph with planted bots in red.")
    doc.add_picture(os.path.join(FIG_DIR, "fig_degree.png"), width=Inches(5.0))
    doc.add_caption("Out-degree distribution of the interaction graph.")

    doc.add_heading("Module 2 — Bot Cluster Detection", level=2)
    doc.add_paragraph(
        "Communities are found with modularity-based greedy clustering on the weighted "
        "undirected graph. Each account's activity timestamps are binned into 1-hour "
        "windows; within each community we compute the mean pairwise Jaccard overlap of "
        "time-bins (the coordination score). Coordinated pods achieve near-identical "
        "timestamps, so their coordination is far higher than organic human communities. "
        "Per-account bot probability combines synchrony, follow asymmetry, reciprocity and "
        "an IsolationForest anomaly score. Accounts above 0.5 are flagged."
    )
    ev = res["bot_detection"]["evaluation"]
    _add_table(
        doc,
        ["Metric", "Value"],
        [
            ["True bots", ev["true_bots"]],
            ["Flagged", ev["flagged"]],
            ["Precision", f'{ev["precision"]:.3f}'],
            ["Recall", f'{ev["recall"]:.3f}'],
            ["F1", f'{ev["f1"]:.3f}'],
        ],
    )
    doc.add_paragraph(
        f"Community detection + temporal-synchrony analysis achieves an F1 of {ev['f1']:.3f} "
        f"against the planted ground truth ({ev['true_positives']} true positives, "
        f"{ev['false_positives']} false positives)."
    )

    doc.add_heading("Module 3 — Reputation Scoring (EigenTrust)", level=2)
    doc.add_paragraph(
        "A row-stochastic local-trust matrix C is built from interaction weights. A "
        "pre-trust vector seeds the top 5% of humans by weighted in-degree. Global trust "
        "is the stationary distribution of the damped random walk t <- 0.85 * (C^T t) + "
        "0.15 * p. Because trust only propagates through trusted accounts, bot mobs have "
        "almost no leverage. Scores are normalized to 0–100 and dampened by the detected "
        "bot probability. Each record is canonicalized and SHA-256 hashed; a global hash "
        "covers the whole table."
    )
    doc.add_picture(os.path.join(FIG_DIR, "fig_reputation.png"), width=Inches(6.0))
    doc.add_caption("Top-20 accounts by reputation; planted bots collapse toward zero.")

    doc.add_heading("Module 4 — Blockchain Anchoring", level=2)
    doc.add_paragraph(
        "The Solidity contract SocialReputation.sol stores a per-address reputation "
        "history: score (basis points), evidence hash, timestamp and verifier tag, guarded "
        "by an onlyOracle modifier and emitting ReputationUpdated events. The deployed "
        "instance is used by the public verifier to make scores tamper-evident."
    )

    doc.add_heading("Module 5 — Public Verifier", level=2)
    doc.add_paragraph(
        "A FastAPI service runs the pipeline and exposes /graph, /reputation, /bots, "
        "/attacks, /onchain/{user}, /anchor/{user} and /verify/{user}. The React dashboard "
        "renders the force-directed interaction graph, ranked reputation table, detection "
        "results, attack results, and an on-chain verifier that recomputes evidence hashes "
        "and compares them to anchored records."
    )

    doc.add_heading("Module 6 — Attack Simulation", level=2)
    doc.add_paragraph(
        "Two attacks are injected against the top-5 human accounts: (1) purchasing 100 "
        "fake followers, and (2) injecting a 20-bot engagement pod with synchronized "
        "interactions. The reputation pipeline is re-run and the target's score change is "
        "compared with a naive follower-count metric. The resistance index is the percent "
        "of the baseline score preserved."
    )
    doc.add_picture(os.path.join(FIG_DIR, "fig_attacks.png"), width=Inches(6.0))
    doc.add_caption("EigenTrust score is stable under both attacks.")

    # ---- results
    doc.add_heading("Results", level=1)
    s = res["attacks"]["summary"]
    _add_table(
        doc,
        ["Metric", "Value"],
        [
            ["Users / bots", f"{res['graph']['num_humans']} / {res['graph']['num_bots']}"],
            ["Graph nodes / edges", f"{res['graph']['nodes']} / {res['graph']['edges']}"],
            ["Avg reputation score change under attack", f"{s['avg_reputation_score_change_pct']}%"],
            ["Avg naive follower-count change under attack", f"+{s['avg_naive_popularity_change_pct']}%"],
            ["Avg follower-attack resistance", f"{s['avg_follower_attack_resistance']}%"],
            ["Avg pod-attack resistance", f"{s['avg_pod_attack_resistance']}%"],
        ],
    )
    doc.add_paragraph(
        f"While the naive follower-count metric is inflated by roughly "
        f"{s['avg_naive_popularity_change_pct']:.0f}% under attack, the EigenTrust score "
        f"moves by only {s['avg_reputation_score_change_pct']:.1f}% on average. The "
        "resistance indices confirm the graph-based score is structurally robust: "
        "coordinated bot behavior is detected in Module 2 and its influence is diluted in "
        "Module 3, while on-chain evidence hashes make any tampering detectable in "
        "Modules 4–5."
    )

    doc.add_heading("Conclusion", level=1)
    doc.add_paragraph(
        "Combining graph community analysis, temporal-synchrony detection and EigenTrust "
        "trust propagation produces a social reputation metric that is resistant to "
        "coordinated bot manipulation, and anchoring it on-chain makes the result public "
        "and verifiable. Future work includes live social-graph ingestion, sybil-resilient "
        "pre-trust bootstrapping, and gas-efficient batched anchoring."
    )

    out = os.path.join(DOCS_DIR, "Project_Report.docx")
    doc.save(out)
    return out


if __name__ == "__main__":
    res = _ensure_results()
    out = build_report(res)
    print("Report written to", out)
    print("Figures in", FIG_DIR)
