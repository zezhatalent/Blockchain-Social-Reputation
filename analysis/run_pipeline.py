"""End-to-end pipeline runner used by the FastAPI server and the report generator.

Pipeline: generate data -> build graph -> detect bots -> score reputation ->
run attack simulations -> persist ``data/analysis_results.json``.
"""

import json
import os

from .attack_simulator import run_attacks
from .bot_detector import detect_bots
from .graph_builder import build_interaction_graph
from .reputation import compute_reputation
from .synthetic_network import generate as generate_data


def run(data_dir="data", regenerate=False, seed=42, outfile=None):
    """Run the whole analysis. Returns the full JSON-able result dict."""
    os.makedirs(data_dir, exist_ok=True)
    summary_path = os.path.join(data_dir, "generation_summary.json")

    if regenerate or not os.path.exists(summary_path):
        generate_data(data_dir=data_dir, seed=seed)

    G = build_interaction_graph(data_dir)
    bot_result = detect_bots(G)
    reputation = compute_reputation(G, bot_result["features"])
    attacks = run_attacks(G, bot_result["features"])

    result = {
        "data_summary": json.load(open(summary_path, encoding="utf-8")),
        "graph": {
            "nodes": G.number_of_nodes(),
            "edges": G.number_of_edges(),
            "num_humans": int(sum(1 for n in G.nodes() if not G.nodes[n]["is_bot"])),
            "num_bots": int(sum(1 for n in G.nodes() if G.nodes[n]["is_bot"])),
        },
        "bot_detection": bot_result,
        "reputation": reputation,
        "attacks": attacks,
    }

    if outfile is None:
        outfile = os.path.join(data_dir, "analysis_results.json")
    with open(outfile, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, default=str)
    return result


if __name__ == "__main__":
    res = run()
    print("Graph:", res["graph"])
    print("Bot detection evaluation:", res["bot_detection"]["evaluation"])
    print("Attack summary:", res["attacks"]["summary"])
    print("Wrote data/analysis_results.json")
