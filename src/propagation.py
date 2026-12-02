"""Network propagation: BFS layering and neighbour plan exchange."""

from __future__ import annotations

from collections import deque
from typing import Dict, List, Optional

from models import Edge, NeighbourPlan, NetworkGraph, Node


class Propagation:
    def __init__(self, ttl_seconds: float = 60.0):
        self.ttl_seconds = ttl_seconds

    def compute_layers(self, graph: NetworkGraph) -> Dict[int, List[str]]:
        """BFS from root. Each node belongs to exactly one layer."""
        if graph.root_id is None:
            return {}

        layers: Dict[int, List[str]] = {}
        visited: Dict[str, int] = {graph.root_id: 0}
        queue: deque = deque([graph.root_id])

        while queue:
            current = queue.popleft()
            current_layer = visited[current]
            layers.setdefault(current_layer, []).append(current)

            node = graph.get_node(current)
            if node is None:
                continue
            for neighbour_id in node.neighbours:
                if neighbour_id not in visited:
                    visited[neighbour_id] = current_layer + 1
                    queue.append(neighbour_id)

        # Assign layer to each node
        for layer, node_ids in layers.items():
            for nid in node_ids:
                n = graph.get_node(nid)
                if n is not None:
                    n.layer = layer

        graph.layers = layers
        return layers

    def planning_order(self, graph: NetworkGraph,
                       node_priorities: Dict[str, float]) -> List[str]:
        """Nodes ordered by layer asc, then priority desc within layer."""
        ordered: List[str] = []
        for layer in sorted(graph.layers.keys()):
            layer_nodes = graph.layers[layer]
            layer_nodes_sorted = sorted(
                layer_nodes,
                key=lambda nid: node_priorities.get(nid, 0.0),
                reverse=True,
            )
            ordered.extend(layer_nodes_sorted)
        return ordered

    def publish_plan(self, publisher: Node, plan) -> NeighbourPlan:
        """Create a NeighbourPlan from a published plan (for consumption)."""
        return NeighbourPlan(
            node_id=publisher.id,
            green_windows=list(plan.green_windows),
            published_at=plan.published_at,
            ttl_seconds=self.ttl_seconds,
        )

    def consume_plan(self, node: Node, neighbour_id: str,
                     neighbour_plan: NeighbourPlan, now: float) -> None:
        """Store a neighbour's latest plan if not stale."""
        if neighbour_plan.is_stale(now):
            return
        node.neighbour_plans[neighbour_id] = neighbour_plan

    def get_latest_neighbour_plan(self, node: Node, neighbour_id: str,
                                  now: float) -> Optional[NeighbourPlan]:
        neighbour_plan = node.neighbour_plans.get(neighbour_id)
        if neighbour_plan is None or neighbour_plan.is_stale(now):
            return None
        return neighbour_plan
