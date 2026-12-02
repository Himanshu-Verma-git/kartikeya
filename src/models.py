"""Core data structures for the Adaptive Traffic Signal Control System.

All scheduling and prioritization operates at edge level (SUMO edge semantics).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Edge:
    """A controlled approach / movement group at a node (SUMO edge)."""

    id: str
    node_id: str
    lanes: int = 1
    edge_type: str = "local"          # arterial | local
    priority_score: float = 0.0
    queue_length: float = 0.0         # vehicles
    waiting_vehicles: int = 0
    density: float = 0.0              # vehicles / km
    arrival_rate: float = 0.0         # vehicles / s
    waiting_time: float = 0.0         # seconds since last green
    avg_speed: float = 0.0            # m/s
    state: str = "red"                # red | yellow | green
    remaining_green: float = 0.0      # seconds left in current green budget
    time_since_last_green: float = 0.0
    historical_demand: float = 0.0
    expected_platoon: float = 0.0     # expected arriving vehicles from upstream
    downstream_congestion: float = 0.0
    min_green: float = 5.0
    max_green: float = 60.0
    max_waiting_time: float = 120.0
    occupancy: float = 0.0          # occupancy fraction 0..1 (TraCI), NOT density
    continuous_green_seconds: float = 0.0  # seconds this edge has been continuously green

    def normalized(self, maxima: Dict[str, float]) -> Dict[str, float]:
        """Normalize each factor to 0..1 against observed maxima."""
        def norm(value: float, key: str) -> float:
            m = maxima.get(key, 1.0)
            if m <= 0:
                return 0.0
            return max(0.0, min(1.0, value / m))

        return {
            "waiting_time": norm(self.waiting_time, "waiting_time"),
            "queue_length": norm(self.queue_length, "queue_length"),
            "waiting_vehicles": norm(self.waiting_vehicles, "waiting_vehicles"),
            "arrival_rate": norm(self.arrival_rate, "arrival_rate"),
            "edge_density": norm(self.density, "edge_density"),
            "edge_occupancy": norm(self.occupancy, "edge_occupancy"),
            "historical_demand": norm(self.historical_demand, "historical_demand"),
            "expected_platoon": norm(self.expected_platoon, "expected_platoon"),
            "downstream_congestion": norm(self.downstream_congestion, "downstream_congestion"),
            "time_since_last_green": norm(self.time_since_last_green, "time_since_last_green"),
        }


@dataclass
class GreenWindow:
    """Committed green allocation for one edge within a plan horizon."""

    edge_id: str
    start_time: float   # seconds into the horizon
    duration: float     # seconds


@dataclass
class Plan:
    """Per-edge signal schedule generated for one 1-minute horizon."""

    node_id: str
    horizon_start: float
    horizon_duration: float = 60.0
    green_windows: List[GreenWindow] = field(default_factory=list)
    published_at: float = 0.0
    soft_penalty: float = 0.0

    def window_for_edge(self, edge_id: str) -> Optional[GreenWindow]:
        for gw in self.green_windows:
            if gw.edge_id == edge_id:
                return gw
        return None


@dataclass
class NeighbourPlan:
    """Latest published schedule consumed from an adjacent node."""

    node_id: str
    green_windows: List[GreenWindow] = field(default_factory=list)
    published_at: float = 0.0
    ttl_seconds: float = 60.0

    def is_stale(self, now: float) -> bool:
        return (now - self.published_at) > self.ttl_seconds


@dataclass
class Node:
    """Signalized intersection node in the network graph."""

    id: str
    is_root: bool = False
    layer: int = 0
    neighbours: List[str] = field(default_factory=list)
    edges: Dict[str, Edge] = field(default_factory=dict)
    priority: float = 0.0
    current_plan: Optional[Plan] = None
    neighbour_plans: Dict[str, NeighbourPlan] = field(default_factory=dict)

    def add_edge(self, edge: Edge) -> None:
        self.edges[edge.id] = edge

    def get_edge(self, edge_id: str) -> Optional[Edge]:
        return self.edges.get(edge_id)

    def increment_waiting_times(self, dt: float) -> None:
        """Increment waiting_time and time_since_last_green for all edges."""
        for edge in self.edges.values():
            edge.waiting_time += dt
            edge.time_since_last_green += dt

    def mark_edge_green(self, edge_id: str, dt: float) -> None:
        """Mark an edge as green: reset its waiting-time counter and track continuous green."""
        edge = self.get_edge(edge_id)
        if edge is None:
            return
        edge.waiting_time = 0.0
        edge.time_since_last_green = 0.0
        edge.continuous_green_seconds += dt

    def mark_edge_not_green(self, edge_id: str) -> None:
        """Mark an edge as not green: stop continuous-green tracking."""
        edge = self.get_edge(edge_id)
        if edge is None:
            return
        edge.continuous_green_seconds = 0.0

    def is_at_max_continuous_green(self, edge_id: str, cap: float) -> bool:
        """Return True if an edge has been continuously green beyond the cap."""
        edge = self.get_edge(edge_id)
        if edge is None:
            return False
        return edge.continuous_green_seconds >= cap


@dataclass
class NetworkGraph:
    """Holds nodes, edges, layers, and the root designation."""

    nodes: Dict[str, Node] = field(default_factory=dict)
    root_id: Optional[str] = None
    layers: Dict[int, List[str]] = field(default_factory=dict)

    def add_node(self, node: Node) -> None:
        self.nodes[node.id] = node
        if node.is_root:
            self.root_id = node.id

    def get_node(self, node_id: str) -> Optional[Node]:
        return self.nodes.get(node_id)

    def node_ids(self) -> List[str]:
        return list(self.nodes.keys())
