# Project 19 — Blockchain + Graph-Analysis Based Bot-Resistant Social Reputation System

A full-stack system that computes **manipulation-resistant social reputation scores**
for users of a social network, anchors the scores and their evidence hashes on a
**blockchain** via a Solidity smart contract, and exposes everything through a
**FastAPI backend** and a **React dashboard**.

Bots are planted as coordinated "engagement pods" in the synthetic dataset, and the
whole point of the system is that their coordinated behavior is (a) **detected**
via graph community analysis + temporal synchrony and (b) **neutralized** by an
EigenTrust-inspired scoring algorithm.

```
                        ┌──────────────────────────────────────────┐
   Synthetic data       │              Analysis (Python)           │
 ┌──────────────────┐   │                                          │
 │ users / follows /│──▶│  Module 1  Interaction Graph (NetworkX)  │
 │ posts / likes /  │   │  Module 2  Bot Cluster Detection         │
 │ comments / shares│   │  Module 3  EigenTrust Reputation Scoring │
 └──────────────────┘   │  Module 6  Attack Simulation             │
                        └───────────────┬──────────────────────────┘
                                        │ reputation + evidence hashes
                                        ▼
                        ┌──────────────────────────────────────────┐
                        │  Module 4  Solidity smart contract        │
                        │            SocialReputation.sol (Hardhat) │
                        └───────────────┬──────────────────────────┘
                                        │ reads
                        ┌───────────────▼──────────────────────────┐
                        │  Module 5  FastAPI + React dashboard      │
                        │            (Public Verifier)             │
                        └──────────────────────────────────────────┘
```

## Repository layout

| Path                     | Purpose                                                        |
|--------------------------|----------------------------------------------------------------|
| `analysis/`              | Python analysis pipeline (Modules 1, 2, 3, 6)                  |
| `contracts/`             | Solidity smart contract (Module 4)                             |
| `scripts/`               | Hardhat deploy script                                          |
| `server/`                | FastAPI API (Module 5 backend)                                 |
| `frontend/`              | React dashboard (Module 5 public verifier UI)                  |
| `tools/`                 | DOCX report generator                                          |
| `docs/`                  | Generated figures + `Project_Report.docx`                      |
| `data/`                  | Generated synthetic datasets + analysis results (git-ignored)  |

## The 6 modules

1. **Module 1 — Interaction Graph** (`analysis/synthetic_network.py`, `analysis/graph_builder.py`)
   Deterministically generate a synthetic social network (users, follows, likes,
   comments, shares, posts) with embedded bot clusters, then build a weighted
   directed NetworkX graph (follow=1.0, like=1.0, comment=2.0, share=3.0).

2. **Module 2 — Bot Cluster Detection** (`analysis/bot_detector.py`)
   Community detection via modularity-based greedy clustering, followed by
   **temporal synchrony analysis**: accounts that fire interactions at
   near-identical timestamps (coordinated pods) are flagged. Uses
   scikit-learn's `IsolationForest` for anomaly scoring and reports
   precision/recall/F1 against the planted ground truth.

3. **Module 3 — Reputation Scoring** (`analysis/reputation.py`)
   EigenTrust-inspired iterative trust propagation. A pre-trust vector seeds
   established humans; only trusted accounts can lend trust onward, so bot mobs
   have almost no influence. Scores are normalized to 0–100 and each user record
   gets a SHA-256 evidence hash.

4. **Module 4 — Blockchain Anchoring** (`contracts/SocialReputation.sol`)
   Solidity contract storing per-address reputation history: score, evidence hash,
   timestamp and a verifier tag, with an `onlyOracle` guard and an
   `ReputationUpdated` event.

5. **Module 5 — Public Verifier** (`server/app.py`, `frontend/`)
   FastAPI endpoints exposing graph / detection / reputation / attack results and
   an on-chain lookup + verify API (with an in-memory simulated ledger so the
   demo works without a running chain). The React dashboard renders the force
   graph, score tables, detection results, attack results and the verifier.

6. **Module 6 — Attack Simulation** (`analysis/attack_simulator.py`)
   Two attack archetypes — **bot-follower purchase** and **synchronized
   engagement pods** — injected against top accounts. Compares how far the
   graph-based reputation moves versus a naive follower-count popularity metric,
   and computes a per-attack resistance index.

## Setup (Windows)

Requirements: Python 3.9+, Node.js 18+, npm.

```bat
setup.bat
```

which creates a `.venv`, installs `requirements.txt`, and runs `npm install`
(Hardhat) at the root plus `npm install` in `frontend/`.

Alternatively, manually:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
npm install
cd frontend && npm install && cd ..
```

## Run

```bat
start.bat
```

This launches:

- API: `http://127.0.0.1:8000`  (uvicorn `server.app:app`)
- Frontend: `http://127.0.0.1:5173` (Vite dev server)

Or manually:

```bash
uvicorn server.app:app --host 127.0.0.1 --port 8000 --reload   # terminal 1
cd frontend && npm run dev                                      # terminal 2
```

The API auto-generates the synthetic dataset on first request if `data/` is empty.

## Blockchain (Hardhat)

```bash
npx hardhat compile            # compile contracts/SocialReputation.sol
npx hardhat node               # local chain on 127.0.0.1:8545
npx hardhat run scripts/deploy.js --network localhost
```

The contract is deployed with a designated oracle address. Production anchoring
would call `updateReputation()` from the analysis service; the included FastAPI
server simulates this ledger in-memory so the dashboard verifier works offline.

## Reproducible pipeline

```bash
python -m analysis.run_pipeline     # writes data/ + data/analysis_results.json
python tools/generate_report.py     # writes docs/figures/*.png + docs/Project_Report.docx
```

## API endpoints

| Method | Path                 | Description                                   |
|--------|----------------------|-----------------------------------------------|
| GET    | `/`                  | Pipeline summary                              |
| GET    | `/graph`             | Trimmed network graph for the dashboard       |
| GET    | `/reputation`        | Ranked reputation scores + evidence hashes    |
| GET    | `/bots`              | Detection evaluation, communities, flagged    |
| GET    | `/attacks`           | Attack simulation + resistance results        |
| GET    | `/onchain/{user}`    | Simulated on-chain reputation history         |
| POST   | `/anchor/{user}`     | Anchor latest score + evidence hash           |
| GET    | `/verify/{user}`     | Recompute hash and compare with on-chain      |

## Key findings the demo shows

- Bot pods are detected with high F1 thanks to temporal-synchrony signatures that
  look nothing like human activity.
- A 100-follower bot purchase or a 20-bot engagement pod moves an EigenTrust score
  by a few percent at most, while the naive follower-count metric jumps by ~100%.
- Every score ships with a cryptographic evidence hash, so any off-chain tampering
  is detectable by re-hashing and comparing on-chain.
