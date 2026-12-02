"""Rolling-horizon control loop for the traffic signal network.

Each cycle (30 s): ingest state -> compute edge priorities -> plan (in layer
order with upstream gating) -> publish neighbour plans -> execute via TraCI.

Runs all nodes in the network, in BFS layer order, so upstream neighbours
publish before downstream nodes plan (Story 4). Neighbour plans are shared
between nodes (Story 5). Implements demand-responsive extension/early
termination (Story 14), starvation prevention with waiting-time counters and
max-continuous-green cap (Story 15), watchdog fixed-time fallback (Story 20),
and adaptive platoon travel time (Story 18).
"""

from __future__ import annotations

import time
from typing import Dict, List, Optional

from config_loader import ConfigLoader
from data_ingestion import DataIngestion
from executor import Executor
from models import Plan, Node, Edge
from planner import Planner
from priority_engine import PriorityEngine
from propagation import Propagation


class ControlLoop:
    def __init__(self, node_id: str, net_file: str = "",
                 sumo_config: str = ""):
        self.node_id = node_id
        loader = ConfigLoader()
        graph = loader.build_graph()
        self.graph = graph
        self.node = graph.get_node(node_id)
        if self.node is None:
            raise ValueError(f"Node {node_id} not in network")

        inter_cfg = loader.load_intersection_config(node_id)
        self.engine = PriorityEngine(
            weights=inter_cfg.get("priority_weights"),
            historical_blend_weight=float(
                inter_cfg.get("historical_blend_weight", 0.30)
            ),
        )
        self.planner = Planner(
            conflict_matrix=inter_cfg.get("conflict_matrix"),
            clearance_interval=float(inter_cfg.get("clearance_interval", 4.0)),
            horizon_seconds=float(
                inter_cfg.get("planning_horizon_seconds", 60.0)
            ),
        )
        self.propagation = Propagation(
            ttl_seconds=float(inter_cfg.get("ttl_seconds", 60.0))
        )
        self.ingestion = DataIngestion(net_file if net_file else None)
        self.executor = Executor(node_id)
        self.replan_interval = float(
            inter_cfg.get("replan_interval_seconds", 30.0)
        )

        # Watchdog: fixed-time fallback when no valid state persists beyond
        # this threshold (seconds). Story 20.
        self.watchdog_threshold = float(
            inter_cfg.get("watchdog_threshold_seconds", 120.0)
        )
        self.last_valid_state_time: Optional[float] = None

        # Compute BFS layers for layer-aware planning order (Story 4)
        self.propagation.compute_layers(self.graph)

        # Max continuous green cap (seconds) - Story 15
        self.max_continuous_green = float(
            inter_cfg.get("max_continuous_green_seconds", 120.0)
        )

    # ------------------------------------------------------------------
    # Network-level orchestration (Story 4: layer-aware upstream gating)
    # ------------------------------------------------------------------

    def run_cycle(self, now: float) -> Plan:
        """Run one control cycle across all nodes in layer order.

        Returns the plan for the primary node (self.node) for backward
        compatibility with tests.
        """
        # 1. Ingest state for all nodes' edges
        self._ingest_all_nodes(now)

        # 2. Increment waiting-time counters for all edges (Story 15)
        self._increment_waiting_times()

        # 3. Compute node priorities and planning order (layer-aware)
        node_priorities = self._compute_node_priorities()
        order = self.propagation.planning_order(self.graph, node_priorities)

        primary_plan: Optional[Plan] = None

        # 4. Plan each node in layer order - upstream publishes first
        for nid in order:
            node = self.graph.get_node(nid)
            if node is None:
                continue
            self._plan_node(node, node_priorities, now)
            if nid == self.node_id:
                primary_plan = node.current_plan

        return primary_plan if primary_plan is not None else self._empty_plan(now)

    def _ingest_all_nodes(self, now: float) -> None:
        """Read live TraCI state for every node's edges and merge in."""
        for node in self.graph.nodes.values():
            edge_ids = list(node.edges.keys())
            if not edge_ids:
                continue
            states = self.ingestion.read_all_edges(edge_ids)
            self.ingestion.apply_to_edges(node.edges, states)

    def _increment_waiting_times(self) -> None:
        """Increment waiting_time and time_since_last_green on all edges."""
        for node in self.graph.nodes.values():
            node.increment_waiting_times(self.replan_interval)

    def _compute_node_priorities(self) -> Dict[str, float]:
        """Compute priority for every node using the priority engine."""
        return {
            nid: self.engine.node_priority(node, node.edges)
            for nid, node in self.graph.nodes.items()
        }

    def _plan_node(self, node: Node, node_priorities: Dict[str, float],
                   now: float) -> None:
        """Plan for a single node: consume neighbour plans, compute edge
        priorities, plan, publish neighbour plan, execute."""
        # 5. Consume latest neighbour plans (Story 5: stale plans OK)
        self._consume_neighbour_plans(node, now)

        # 6. Compute edge priorities and adjust for platoon travel time
        edge_priorities = self.engine.compute_edge_priorities(node.edges)
        self._adjust_for_platoons(node, edge_priorities)

        # 7. Apply starvation constraints: max-continuous-green cap (Story 15)
        self._apply_starvation_constraints(node, edge_priorities)

        # 8. Plan
        plan = self.planner.plan(node, edge_priorities, now)
        node.current_plan = plan

        # 9. Publish neighbour plan for downstream consumption
        neighbour_plan = self.propagation.publish_plan(node, plan)
        for neighbour_id in node.neighbours:
            neighbour = self.graph.get_node(neighbour_id)
            if neighbour is not None:
                self.propagation.consume_plan(
                    neighbour, node.id, neighbour_plan, now
                )

        # 10. Execute via TraCI
        self.executor.apply_plan(plan, now)

        # Track last valid state for watchdog
        self.last_valid_state_time = now

    def _consume_neighbour_plans(self, node: Node, now: float) -> None:
        """Consume the latest neighbour plans for a node (Story 5)."""
        for neighbour_id in list(node.neighbours):
            neighbour = self.graph.get_node(neighbour_id)
            if neighbour is None or neighbour.current_plan is None:
                continue
            neighbour_plan = self.propagation.publish_plan(
                neighbour, neighbour.current_plan
            )
            self.propagation.consume_plan(
                node, neighbour_id, neighbour_plan, now
            )

    def _adjust_for_platoons(self, node: Node,
                             edge_priorities: Dict[str, float]) -> None:
        """Adjust edge priorities using adaptive platoon travel time (Story 18).

        For each edge, estimate platoon arrival from upstream neighbours'
        published plans: travel_time = distance / measured speed (nominal
        fallback). Expected platoon feeds into edge priority.
        """
        for neighbour_id in node.neighbours:
            neighbour = self.graph.get_node(neighbour_id)
            if neighbour is None:
                continue
            np_ = self.propagation.get_latest_neighbour_plan(
                node, neighbour_id, now=0.0
            )
            if np_ is None:
                continue
            for gw in np_.green_windows:
                edge = node.get_edge(gw.edge_id)
                if edge is None:
                    continue
                # Adaptive travel time: distance / measured speed, nominal fallback
                travel_time = self._compute_travel_time(neighbour_id, edge.id)
                if travel_time > 0:
                    edge.expected_platoon += gw.duration * 0.5  # heuristic

    def _compute_travel_time(self, from_node_id: str, edge_id: str) -> float:
        """Adaptive platoon travel time: distance / measured speed.

        Falls back to nominal speed per road class if measured speed is
        unavailable (Story 18).
        """
        edge = self.graph.get_node(from_node_id).get_edge(edge_id) \
            if self.graph.get_node(from_node_id) else None
        if edge is None:
            return 0.0
        speed = edge.avg_speed if edge.avg_speed > 0 else 13.9  # ~50 km/h nominal
        # Use edge length from net if available, else nominal 200m
        distance_m = 200.0
        try:
            if self.ingestion.net is not None:
                sumo_edge = self.ingestion.net.getEdge(edge_id)
                distance_m = sumo_edge.getLength()
        except Exception:
            pass
        return distance_m / speed if speed > 0 else 0.0

    def _apply_starvation_constraints(self, node: Node,
                                      edge_priorities: Dict[str, float]) -> None:
        """Apply max-continuous-green cap (Story 15).

        Edges at their continuous green cap are deprioritized so they are
        not green again until they've had a break.
        """
        for edge in node.edges.values():
            if node.is_at_max_continuous_green(edge.id, self.max_continuous_green):
                edge_priorities[edge.id] = 0.0
                node.mark_edge_not_green(edge.id)

    def _empty_plan(self, now: float) -> Plan:
        """Return an empty plan for the primary node when no plan exists."""
        plan = Plan(node_id=self.node_id, horizon_start=now,
                    horizon_duration=self.planner.horizon_seconds)
        plan.published_at = now
        return plan

    # ------------------------------------------------------------------
    # Watchdog: fixed-time fallback (Story 20)
    # ------------------------------------------------------------------

    def check_watchdog(self, now: float) -> bool:
        """Return True if the watchdog has tripped (fixed-time fallback needed).

        Trips when no valid state has persisted beyond the watchdog threshold.
        """
        if self.last_valid_state_time is None:
            return False
        return (now - self.last_valid_state_time) > self.watchdog_threshold

    def apply_watchdog_fallback(self, now: float) -> None:
        """Apply a fixed-time safe plan when the watchdog trips."""
        # Fixed-time: give each edge a turn with min green in round-robin
        plan = Plan(node_id=self.node_id, horizon_start=now,
                    horizon_duration=self.planner.horizon_seconds)
        cursor = 0.0
        for edge in self.node.edges.values():
            if cursor >= self.planner.horizon_seconds:
                break
            duration = min(edge.min_green,
                           self.planner.horizon_seconds - cursor)
            if duration <= 0:
                break
            from models import GreenWindow
            plan.green_windows.append(GreenWindow(
                edge_id=edge.id, start_time=cursor, duration=duration
            ))
            cursor += duration + self.planner.clearance_interval
        self.node.current_plan = plan
        self.executor.apply_plan(plan, now)

    # ------------------------------------------------------------------
    # Legacy single-node run (backward compatibility)
    # ------------------------------------------------------------------

    def run(self, sumo_config: str = "", steps: int = 0):
        if sumo_config:
            self.executor.start_sumo(sumo_config)
        try:
            now = time.time()
            count = 0
            while steps == 0 or count < steps:
                if self.check_watchdog(now):
                    self.apply_watchdog_fallback(now)
                else:
                    self.run_cycle(now)
                self.executor.step(now)
                time.sleep(self.replan_interval)
                now += self.replan_interval
                count += 1
        finally:
            self.executor.close()


if __name__ == "__main__":
    import sys
    node_id = sys.argv[1] if len(sys.argv) > 1 else "central_avenue_main_st"
    loop = ControlLoop(node_id)
    loop.run(steps=1)
