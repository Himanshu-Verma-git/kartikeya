"""Greedy priority-based edge scheduler.

Produces a 1-minute plan per cycle. Deterministic, production-friendly, no
local-search improvement pass. Enforces conflict matrix, clearance intervals,
and min/max green. Supports soft-penalized constraints when the horizon is
too short for all edges, always returning a feasible safe schedule.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from models import Edge, GreenWindow, Node, Plan


class Planner:
    def __init__(self, conflict_matrix: Optional[List[List[str]]] = None,
                 clearance_interval: float = 4.0,
                 horizon_seconds: float = 60.0):
        self.conflict_matrix = conflict_matrix or []
        self.clearance_interval = clearance_interval
        self.horizon_seconds = horizon_seconds

        # Weights for the weighted multi-objective cost (lower is better)
        self.cost_weights = {
            "waiting_time": 0.30,
            "queue_length": 0.25,
            "stops": 0.20,
            "fairness": 0.15,
            "throughput": 0.10,
        }

    def _conflicts(self, a: str, b: str) -> bool:
        for pair in self.conflict_matrix:
            if a in pair and b in pair:
                return True
        return False

    def plan(self, node: Node, edge_priorities: Dict[str, float],
             now: float) -> Plan:
        """Greedily assign green windows within the horizon.

        Uses assigned `gw.duration` (not edge.min_green) for the non-overlap
        check, so conflicting windows never overlap. Respects the horizon:
        never assigns a green window that would extend past the horizon.
        When the horizon is too short for all edges, returns a feasible
        schedule with a soft penalty instead of hard-skipping edges.
        """
        plan = Plan(node_id=node.id, horizon_start=now,
                    horizon_duration=self.horizon_seconds)

        # Sort edges by priority descending
        ordered = sorted(node.edges.values(),
                         key=lambda e: edge_priorities.get(e.id, 0.0),
                         reverse=True)

        scheduled: Dict[str, GreenWindow] = {}
        cursor = 0.0  # seconds into horizon

        soft_penalty = 0.0

        for edge in ordered:
            remaining = self.horizon_seconds - cursor
            if remaining <= 0:
                # Horizon exhausted: remaining unserved edges incur soft penalty
                soft_penalty += edge_priorities.get(edge.id, 0.0) * edge.min_green
                continue

            # Skip if conflicts with an already-scheduled edge in this window.
            # Use gw.duration (assigned green length) for the overlap check,
            # not edge.min_green.
            conflict = False
            for gw in scheduled.values():
                if self._conflicts(edge.id, gw.edge_id):
                    # Non-overlapping check: conflict only if windows overlap
                    if not (cursor >= gw.start_time + gw.duration or
                            cursor + edge.min_green <= gw.start_time):
                        conflict = True
                        break
            if conflict:
                soft_penalty += edge_priorities.get(edge.id, 0.0) * edge.min_green
                continue

            # Enforce min/max green within remaining horizon.
            # Never assign a green that would exceed the horizon.
            duration = min(edge.max_green, remaining)
            if duration < edge.min_green:
                # Not enough horizon for min green: soft-penalize, don't schedule
                soft_penalty += edge_priorities.get(edge.id, 0.0) * edge.min_green
                continue

            gw = GreenWindow(edge_id=edge.id, start_time=cursor,
                             duration=duration)
            scheduled[edge.id] = gw
            plan.green_windows.append(gw)

            # Advance cursor: green + clearance
            cursor = gw.start_time + gw.duration + self.clearance_interval

        # Attach soft-penalty metadata to the plan for downstream consumers
        plan.soft_penalty = soft_penalty
        plan.published_at = now
        return plan

    def evaluate_cost(self, plan: Plan,
                      edge_priorities: Dict[str, float],
                      edges: Optional[Dict[str, Edge]] = None) -> float:
        """Weighted multi-objective cost (lower is better) for tie-breaking.

        Components:
          - waiting time: sum of edge waiting time for green-served edges
          - queue length: sum of queue length for green-served edges
          - stops: sum of waiting vehicles (proxy for stops) for green-served edges
          - fairness: variance of green duration across edges (starvation term)
          - throughput: negative of total vehicles discharged (green * arrival rate)
        Includes any soft penalty from the plan.
        """
        if not plan.green_windows:
            return plan.soft_penalty if hasattr(plan, 'soft_penalty') else 0.0

        edges = edges or {}
        total_wait = 0.0
        total_queue = 0.0
        total_stops = 0.0
        total_throughput = 0.0
        durations: List[float] = []

        for gw in plan.green_windows:
            edge = edges.get(gw.edge_id)
            if edge is None:
                continue
            total_wait += edge.waiting_time
            total_queue += edge.queue_length
            total_stops += edge.waiting_vehicles
            total_throughput += edge.arrival_rate * gw.duration
            durations.append(gw.duration)

        # Fairness: variance of green durations (higher variance = less fair)
        if durations:
            mean_dur = sum(durations) / len(durations)
            fairness_penalty = sum((d - mean_dur) ** 2 for d in durations) / len(durations)
        else:
            fairness_penalty = 0.0

        cost = (
            self.cost_weights["waiting_time"] * total_wait
            + self.cost_weights["queue_length"] * total_queue
            + self.cost_weights["stops"] * total_stops
            + self.cost_weights["fairness"] * fairness_penalty
            - self.cost_weights["throughput"] * total_throughput
        )

        # Add soft penalty for unserved / constrained-out edges
        cost += getattr(plan, 'soft_penalty', 0.0)
        return cost
