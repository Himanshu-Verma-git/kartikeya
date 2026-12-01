"""Greedy priority-based edge scheduler.

Produces a 1-minute plan per cycle. Deterministic, production-friendly, no
local-search improvement pass. Enforces conflict matrix, clearance intervals,
and min/max green.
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

    def _conflicts(self, a: str, b: str) -> bool:
        for pair in self.conflict_matrix:
            if a in pair and b in pair:
                return True
        return False

    def plan(self, node: Node, edge_priorities: Dict[str, float],
             now: float) -> Plan:
        """Greedily assign green windows within the horizon."""
        plan = Plan(node_id=node.id, horizon_start=now,
                    horizon_duration=self.horizon_seconds)

        # Sort edges by priority descending
        ordered = sorted(node.edges.values(),
                         key=lambda e: edge_priorities.get(e.id, 0.0),
                         reverse=True)

        scheduled: Dict[str, GreenWindow] = {}
        cursor = 0.0  # seconds into horizon

        for edge in ordered:
            if cursor >= self.horizon_seconds:
                break

            # Skip if conflicts with an already-scheduled edge in this window
            conflict = False
            for gw in scheduled.values():
                if self._conflicts(edge.id, gw.edge_id):
                    # Non-overlapping check: only conflict if windows overlap
                    if not (cursor >= gw.start_time + gw.duration or
                            cursor + edge.min_green <= gw.start_time):
                        conflict = True
                        break
            if conflict:
                continue

            # Enforce min/max green within remaining horizon
            duration = min(edge.max_green,
                           self.horizon_seconds - cursor)
            duration = max(duration, edge.min_green)
            if duration < edge.min_green:
                continue  # not enough horizon left for min green

            gw = GreenWindow(edge_id=edge.id, start_time=cursor,
                             duration=duration)
            scheduled[edge.id] = gw
            plan.green_windows.append(gw)

            # Advance cursor: green + clearance
            cursor = gw.start_time + gw.duration + self.clearance_interval

        plan.published_at = now
        return plan

    def evaluate_cost(self, plan: Plan,
                      edge_priorities: Dict[str, float]) -> float:
        """Weighted multi-objective cost (lower is better) for tie-breaking."""
        total_wait = 0.0
        total_queue = 0.0
        total_stops = 0.0
        fairness_penalty = 0.0

        for gw in plan.green_windows:
            # Placeholder: actual values come from data_ingestion / state
            total_wait += gw.duration  # simplified

        return total_wait + total_queue + total_stops + fairness_penalty
