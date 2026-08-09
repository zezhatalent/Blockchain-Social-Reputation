"""Blockchain + Graph-Analysis Bot-Resistant Social Reputation — analysis package.

Modules:
    synthetic_network   -- Module 1 (data): generate a synthetic social network
                           with embedded coordinated bot clusters.
    graph_builder       -- Module 1 (graph): build the NetworkX interaction graph.
    bot_detector        -- Module 2: community detection + temporal synchrony
                           analysis that flags coordinated bot behavior.
    reputation          -- Module 3: EigenTrust-inspired manipulation-resistant
                           reputation scoring with per-user evidence hashes.
    attack_simulator    -- Module 6: bot-follower and engagement-pod attack
                           injection with resistance measurement.
    run_pipeline        -- convenience end-to-end runner.
"""
