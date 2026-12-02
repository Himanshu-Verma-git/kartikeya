## Problem Statement

Indian urban road networks need a hierarchical, distributed, network-coordinated adaptive traffic signal control system that optimizes traffic flow at both the intersection level and the network level. Existing signal controllers operate per-intersection with fixed or semi-actuated timings, do not coordinate with neighbors, and ignore rolling-horizon replanning. The result is congestion, long vehicle waiting times, poor queue dissipation, and starvation of low-demand movements. A practical, production-ready implementation targeting Indian road conditions is required, tested in SUMO with TraCI on EC2.

## Solution

An edge-level adaptive traffic signal control algorithm built on three pillars: (1) hierarchical coordination where a fixed root node plans first and planning propagates layer-by-layer through downstream nodes using async best-effort propagation with stale-plan tolerance and a 25% current/new plan overlap; (2) dynamic edge-level prioritization using a modular weighted-sum of normalized traffic factors, with green-time allocation governed by min/max green, clearance intervals, and starvation-prevention constraints; (3) rolling-horizon optimization with 1-minute plans replanned every 30 seconds on each node's independent clock. The system degrades gracefully (last-known state, last published neighbor plans, fixed-time fallback) and is implemented as pluggable Python modules driving SUMO via TraCI.

## User Stories

1. As a traffic engineer, I want to designate a fixed root intersection in network.yaml so that network-level planning has a single starting point.
2. As a traffic engineer, I want to define non-signalized junctions as optional passive data contributors so that they feed counts/occupancy/queue data without planning or issuing signals.
3. As a traffic engineer, I want the network organized into BFS layers from the root so that planning order is deterministic and deadlock-free.
4. As an intersection node, I want to plan only after my upstream neighbors in the previous layer have published, using in-layer priority order to break ties, so that no two neighbors deadlock waiting on each other.
5. As an intersection node, I want to plan using the latest available neighbor plans even if upstream has not replanned this cycle, so that planning is not blocked by slow neighbors.
6. As an intersection node, I want my new plan to overlap the last 25% of the currently executing plan with the first 25% of the new plan, so that the transition is seamless and graceful.
7. As an intersection node, I want the new plan to supersede the current plan via a clearance interval during overlap, with hard preempt only on starvation breach, so that safety is preserved while remaining responsive.
8. As a traffic engineer, I want 1-minute plans replanned every 30 seconds on each node's independent clock so that the system adapts continuously to changing traffic.
9. As a traffic engineer, I want to plan and issue signals at SUMO edge level (one directional road of one or more lanes) rather than lane level, so that the implementation matches practical Indian deployment constraints.
10. As a traffic engineer, I want phase compatibility defined at edge level via a per-node conflict matrix so that conflicting edges are never green simultaneously.
11. As a traffic engineer, I want each edge's dynamic priority computed as a modular weighted sum of normalized factors (queue, waiting vehicles, density, arrival rate, waiting time, historical demand, expected platoon, downstream congestion, time since last green) so that prioritization reflects real-time and predicted demand.
12. As a traffic engineer, I want the priority formula and weights stored in per-intersection config and replaceable without code changes, so that I can tune for different Indian cities and scenarios.
13. As a traffic engineer, I want historical time-of-day demand blended with real-time state at a fixed offline-tuned weight (default 30% historical + 70% real-time) so that recurring patterns are anticipated.
14. As a traffic engineer, I want green-time allocation subject to min green, max green, and clearance intervals, with demand-responsive extension and early termination, so that green duration matches actual traffic waiting to be discharged.
15. As a traffic engineer, I want starvation prevention via waiting-time counters, priority growth with wait, max-wait mandatory green, minimum green per service, and max continuous green cap, so that no edge is indefinitely neglected.
16. As a traffic engineer, I want the rolling-horizon scheduler to use a weighted multi-objective cost (waiting time, queue length, stops, fairness, throughput) so that network-wide throughput is optimized fairly.
17. As a traffic engineer, I want hard constraints for clearance/safety and soft-penalized hard-where-feasible constraints for min/max green and max waiting time, so that the scheduler always returns a feasible safe schedule.
18. As a traffic engineer, I want platoon travel time estimated adaptively (distance / current measured speed, fallback to nominal speed per road class) so that downstream edges can anticipate incoming platoons.
19. As a system operator, I want the system to degrade gracefully when sensors fail, neighbor plans are missing, or the root goes down, so that intersections keep operating safely.
20. As a system operator, I want a watchdog that reverts to a fixed-time safe plan when no valid state persists beyond a threshold, so that a total failure does not leave signals uncontrolled.
21. As a deployment engineer, I want the system built as pluggable Python modules (data_ingestion, priority_engine, planner, propagation, executor) so that components can be swapped per scenario.
22. As a deployment engineer, I want SUMO integration via TraCI for per-cycle signal control and state reading so that the algorithm can be tested and operated in simulation.
23. As a deployment engineer, I want an EC2 cloud-init setup that installs SUMO, TraCI, Python, and xRDP so that I can run and monitor simulations remotely via RDP.
24. As a simulation engineer, I want an OSM-to-SUMO pipeline for an Indian city that removes buses, allows lane-changing freedom, and tunes edge types/speeds for Indian roads so that the simulation reflects practical Indian traffic.
25. As a simulation engineer, I want vehicles to change lanes freely as long as they reach their destination, with no hardcoded lane restrictions, so that Indian lane discipline is realistically modeled.
26. As a developer, I want unit tests for each module so that I can verify behavior independently and refactor with confidence.
27. As a developer, I want a TraCI smoke test that launches SUMO, steps simulation, reads edge state, and disconnects so that I can verify the simulation harness works end-to-end.

## Implementation Decisions

- Control unit: SUMO edge level; connections and phase compatibility maintained at edge level.
- Root node: fixed designation via `root: true` in network.yaml, validated at startup; changed only offline.
- Network graph: signalized intersections as nodes; BFS layers from root; each node in exactly one layer; cycles resolved first-visit wins.
- Non-signalized junctions: mostly excluded; selective passive data contributors only.
- Propagation: async best-effort per layer; root plans first; in-layer priority order; stale neighbor plans acceptable within 60s TTL (2 cycles).
- Overlap: 25% current/new plan overlap; new plan supersedes via clearance interval; hard preempt only on max-wait breach.
- Horizon/cadence: 1-minute plans, replanned every 30 seconds, per-node independent clock.
- Node priority: aggregated from edge priorities plus upstream inflow and historical demand; higher expected traffic plans earlier.
- Edge priority: modular weighted sum of normalized factors; default weights (waiting time 0.20, queue 0.18, waiting vehicles 0.12, arrival rate 0.10, density 0.10, historical demand 0.10, expected platoon 0.08, downstream congestion 0.06, time since last green 0.06); pluggable via per-intersection config.
- Historical demand: blended prior at fixed weight (default 30% historical + 70% real-time).
- Platoon travel time: adaptive (distance / measured speed) with nominal-speed fallback.
- Scheduler: practical greedy priority-based edge scheduler; no local-search improvement pass.
- Cost function: weighted multi-objective (waiting time + queue length + stops + fairness + throughput).
- Constraints: hybrid hard/soft; clearance/safety hard; min/max green and max waiting time hard where feasible, soft-penalized otherwise.
- Clearance intervals: fixed per edge transition, offline per Indian norms.
- Green-time parameters: configurable per edge type (arterial/local) per Indian norms, with safe hardcoded fallbacks.
- Online green: extend while queue/discharge justifies; terminate early if queue empty with no arrivals; preempt only on starvation.
- Starvation prevention: waiting-time counters, priority growth, max-wait mandatory green, minimum green, max continuous green cap.
- Failure modes: missing sensor → last-known + historical; missing neighbor plan → last published within TTL; root down → isolated edge-level optimization; watchdog → fixed-time safe plan.
- Pedestrians: out of scope for v1.
- Modules: data_ingestion, priority_engine, planner, propagation, executor, control_loop, models, config_loader.
- Data structures: Edge, Node, Plan, NeighbourPlan, GreenWindow, NetworkGraph.
- Config: network.yaml + intersections/<id>.yaml.
- SUMO: TraCI for per-cycle control and state reading.
- Seams: The highest seam for testing is the public interface of each module (priority_engine.compute_edge_priorities, planner.plan, propagation.compute_layers/planning_order, data_ingestion.read_all_edges/apply_to_edges, executor.apply_plan, control_loop.run_cycle). These are the integration points between modules and the natural test boundary. No new seams are needed beyond these existing module interfaces.

## Testing Decisions

- Test external behavior only, not implementation details; assert on outputs (priority scores, green windows, layer assignments, plan validity) not internal state.
- Modules tested: priority_engine, planner, propagation, data_ingestion (with mocked TraCI), executor (with mocked TraCI), control_loop (integration), config_loader.
- Prior art: existing tests/test_priority_engine.py follows the same style (plain Python asserts, no framework dependencies beyond stdlib).
- Acceptance: each module's unit tests must pass; the TraCI smoke test must launch SUMO, step simulation, read edge state, and disconnect without error.

## Out of Scope

- Pedestrian demand modeling (deferred to a later phase).
- Local-search improvement pass on the greedy scheduler (deferred).
- Real inter-node network messaging (neighbor plans shared in-process in v1; message bus is future work).
- Hand-editing net.xml; all network changes go through netconvert or Python XML patching with validation.

## Further Notes

- The SUMO network pipeline (OSM download → netconvert → trips → patch → validate) is a prerequisite for running the control loop against a real Indian city network but is separable from the algorithm core.
- cloud-init user-data.txt provisions an Ubuntu EC2 with SUMO, TraCI, Python venv, and xRDP for RDP access.
- `gh` CLI is not installed in this environment; ticket publishing to GitHub must be done after `gh` is installed and authenticated against https://github.com/Himanshu-Verma-git/kartikeya.git.
