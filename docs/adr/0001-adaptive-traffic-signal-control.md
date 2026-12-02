# ADR-0001: Adaptive Traffic Signal Control System Architecture

Status: Accepted
Date: 2026-12-01

## Context
A hierarchical, distributed, network-coordinated adaptive traffic signal control system is required for Indian urban road networks. It must optimize flow at intersection level (dynamic edge prioritization, demand-responsive green allocation) and network level (rolling-horizon coordination across interconnected intersections).

## Decisions

### 1. Control unit: edge level
Plan and issue signals at SUMO edge level (one directional road of one or more lanes, to/from intersection), not lane level. Phase compatibility defined at edge level via per-node edge conflict matrix. Connections maintained at edge level.

### 2. Network architecture
Root-based hierarchy. Root node designated fixed by traffic engineering (centrality/volume), changed only offline. Exactly one `root: true` in `network.yaml`. Layers assigned by BFS from root; each node in exactly one layer; cycles resolved first-visit wins.

### 3. Non-signalized junctions
Mostly excluded from node graph. Selective major non-signalized junctions feeding significant platoons may be passive data contributors (counts/occupancy/queue on exit approaches); never plan, never priority, never signals.

### 4. Planning propagation
Async best-effort per layer. Root plans first; downstream nodes plan in layer order by node priority. A node plans with latest available neighbour plans even if upstream hasn't replanned (stale acceptable). New plan generated while current plan executes; last 25% of current overlaps first 25% of new. New plan supersedes current via clearance interval; hard preempt only on max-wait breach. TTL for neighbour plans = 60 s (2 cycles).

### 5. Horizon and cadence
1-minute plans, replanned every 30 seconds, fixed intervals. Each node on its own independent 30-second clock.

### 6. Node priority within layer
Aggregated from edge priorities (weighted sum/max of queue, waiting time, demand) plus upstream inflow and historical demand. Higher expected traffic → higher priority → plans earlier.

### 7. Edge priority formula
Modular weighted sum of normalized edge factors, stored in per-intersection config, replaceable without code changes. Default weights: waiting time 0.20, queue length 0.18, waiting vehicles 0.12, arrival rate 0.10, edge density 0.10, historical demand 0.10, expected platoon 0.08, downstream congestion 0.06, time since last green 0.06.

### 8. Historical data
Blended prior with real-time at fixed offline-tuned weight: default 30% historical + 70% real-time, refreshed each cycle.

### 9. Platoon travel time
Adaptive: distance / current measured speed on link; fallback distance / nominal speed per road class. Recomputed each cycle.

### 10. Scheduler
Practical greedy priority-based edge scheduler per cycle: read state, compute priorities, sort desc, greedily assign green windows in 1-min horizon, enforce hard conflict/clearance/min-max green, use cost to break ties. No local-search improvement pass.

### 11. Cost function
Weighted multi-objective: minimize total edge waiting time + queue length + stops + fairness/starvation term + small throughput term.

### 12. Constraints (hybrid)
Clearance/safety: hard. Min/max green, max waiting time: hard where feasible, soft-penalized when horizon too short. Always returns feasible safe schedule.

### 13. Green-time parameters
Configurable defaults per edge type (arterial vs local) per Indian norms, with safe hardcoded fallbacks. Online extension/early termination evaluated each control interval; immediate preempt only on starvation breach.

### 14. Starvation prevention
Waiting-time counters, priority grows with wait, max-wait triggers mandatory green, minimum green enforced, max continuous green cap.

### 15. Clearance intervals
Fixed per edge transition, offline per Indian norms (approach speed, intersection width, vehicle mix).

### 16. Pedestrians
Not considered in this version (deferred).

### 17. Failure modes / degraded operation
Missing sensor → last-known + historical. Missing neighbour plan → last published within TTL, else missing. Root down → isolated edge-level optimization. Watchdog → fixed-time safe plan after threshold.

### 18. Software structure
Modules: data_ingestion, priority_engine, planner, propagation, executor. Core data structures: Edge, Node, Plan, NeighbourPlan, NetworkGraph. Config: network.yaml + intersections/<id>.yaml. SUMO via TraCI.

## Consequences
- Production-friendly, deterministic, modular implementation on EC2 with SUMO/TraCI.
- Pedestrian support and local-search improvement are future work.
