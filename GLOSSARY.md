# Glossary — Adaptive Traffic Signal Control System

Single-context domain vocabulary for this repo. Use these terms exactly in code, issues, ADRs, and tests. Do not drift to synonyms.

| Term | Definition |
|------|------------|
| Root node | Designated intersection that starts network-level planning. Fixed designation chosen once by traffic engineering; reviewed only offline. Exactly one node carries `root: true` in `network.yaml`. |
| Downstream node | Any signalized intersection other than the root. Plans after its upstream neighbours in its layer. |
| Node / Intersection | Signalized junction treated as a node in the network graph. Has id, edges, layer, priority, neighbours. |
| Edge | SUMO edge: one directional road of one or more lanes, to or from an intersection. The unit of planning, prioritization, and signal issuance. |
| Layer | BFS depth from the root node over the signalized graph. Each node belongs to exactly one layer. Nodes plan once per cycle, in layer order, by node priority. |
| Edge conflict matrix | Per-node relation declaring which edges conflict (cannot be green together). Non-conflicting edges may be served together. |
| Plan | Per-edge green windows with start time and duration, generated per 1-minute horizon. |
| NeighbourPlan | Latest published schedule from an adjacent node. Consumed within a 60 s TTL. |
| Planning horizon | 1-minute forward window optimized at each planning cycle. |
| Replan cadence | Every 30 seconds, per node, on its own independent clock. |
| Overlap | Last 25% of current plan overlaps first 25% of new plan. New plan supersedes current via clearance interval; hard preempt only on starvation breach. |
| Clearance interval | Fixed yellow + all-red transition between conflicting edges, set offline per Indian norms. |
| Edge priority score | Weighted sum of normalized edge factors (queue, waiting vehicles, density, arrival rate, waiting time, historical demand, expected platoon, downstream congestion, time since last green). |
| Starvation prevention | Waiting-time counters, priority growth with wait, max-wait mandatory green, minimum green, max continuous green cap. |
| Degraded operation | Missing sensor → last-known + historical; missing neighbour plan → last published within TTL; root down → isolated edge-level optimization; watchdog → fixed-time safe plan. |
| Data ingestion | Module converting sensor / SUMO (TraCI) input into per-edge traffic state. |
| Priority engine | Module computing modular edge-priority scores from config weights. |
| Planner | Greedy priority-based edge scheduler producing a 1-minute plan per cycle. |
| Propagation | Module computing BFS layers and publishing / consuming neighbour plans. |
| Executor | Module issuing edge-level signals to SUMO via TraCI and managing overlap state machine. |
| TTL | Time-to-live for a neighbour's last published plan; 2 planning cycles = 60 s. |
