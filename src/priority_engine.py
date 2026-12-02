"""Modular edge-level dynamic priority engine.

Computes a weighted sum of normalized edge factors. Weights and normalization
bounds are loaded from per-intersection config and are pluggable.
"""

from __future__ import annotations

from typing import Dict

from models import Edge, Node


class PriorityEngine:
    DEFAULT_WEIGHTS = {
        "waiting_time": 0.20,
        "queue_length": 0.18,
        "waiting_vehicles": 0.12,
        "arrival_rate": 0.10,
        "edge_density": 0.10,
        "historical_demand": 0.10,
        "expected_platoon": 0.08,
        "downstream_congestion": 0.06,
        "time_since_last_green": 0.06,
    }

    # Factors that share the same normalization maxima table (data clump
    # consolidated: weights and maxima keyed by the same factor names).
    FACTORS = list(DEFAULT_WEIGHTS.keys())

    def __init__(self, weights: Optional[Dict[str, float]] = None,
                 historical_blend_weight: float = 0.30):
        self.weights = dict(self.DEFAULT_WEIGHTS)
        if weights:
            self.weights.update(weights)
        self.historical_blend_weight = historical_blend_weight

        # Running maxima for normalization (updated each cycle)
        self.maxima: Dict[str, float] = {factor: 1.0 for factor in self.FACTORS}

    def update_maxima(self, edges: Dict[str, Edge]) -> None:
        """Refresh normalization maxima from current edge population."""
        attr_map = {
            "waiting_time": "waiting_time",
            "queue_length": "queue_length",
            "waiting_vehicles": "waiting_vehicles",
            "arrival_rate": "arrival_rate",
            "edge_density": "density",
            "edge_occupancy": "occupancy",
            "historical_demand": "historical_demand",
            "expected_platoon": "expected_platoon",
            "downstream_congestion": "downstream_congestion",
            "time_since_last_green": "time_since_last_green",
        }
        for key, attr in attr_map.items():
            values = [getattr(e, attr) for e in edges.values()]
            self.maxima[key] = max(values) if values else 1.0
            if self.maxima[key] <= 0:
                self.maxima[key] = 1.0

    def edge_priority(self, edge: Edge) -> float:
        """Weighted sum of normalized factors for a single edge."""
        normalized = edge.normalized(self.maxima)
        score = 0.0
        for factor, weight in self.weights.items():
            score += weight * normalized.get(factor, 0.0)
        return score

    def compute_edge_priorities(self, edges: Dict[str, Edge]) -> Dict[str, float]:
        self.update_maxima(edges)
        return {eid: self.edge_priority(e) for eid, e in edges.items()}

    def _normalize_value(self, value: float, key: str) -> float:
        """Normalize a single raw value against its running maximum."""
        m = self.maxima.get(key, 1.0)
        if m <= 0:
            return 0.0
        return max(0.0, min(1.0, value / m))

    def node_priority(self, node: Node, edges: Dict[str, Edge]) -> float:
        """Aggregate edge priorities plus upstream inflow / historical demand.

        Historical demand is normalized before blending (30/70 weighted blend
        of normalized values) so the blend is scale-independent.
        """
        if not node.edges:
            return 0.0
        edge_scores = self.compute_edge_priorities(node.edges)
        agg = max(edge_scores.values()) if edge_scores else 0.0
        # Blend in normalized historical demand as a prior
        hist_raw = max((e.historical_demand for e in node.edges.values()), default=0.0)
        hist = self._normalize_value(hist_raw, "historical_demand")
        return (1.0 - self.historical_blend_weight) * agg + \
               self.historical_blend_weight * hist
