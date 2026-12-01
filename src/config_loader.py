"""Load network.yaml and per-intersection YAML configurations."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import yaml

from models import Edge, Node, NetworkGraph


class ConfigLoader:
    def __init__(self, network_path: str = "network.yaml",
                 intersections_dir: str = "config/intersections"):
        self.network_path = network_path
        self.intersections_dir = intersections_dir

    def load_network(self) -> Dict[str, Any]:
        with open(self.network_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def load_intersection_config(self, intersection_id: str) -> Dict[str, Any]:
        path = os.path.join(self.intersections_dir, f"{intersection_id}.yaml")
        if not os.path.exists(path):
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def build_graph(self) -> NetworkGraph:
        data = self.load_network()
        graph = NetworkGraph()
        graph.root_id = data.get("root")

        nodes_data: List[Dict[str, Any]] = data.get("nodes", [])
        edges_data: List[Dict[str, Any]] = data.get("edges", [])

        # Create nodes
        for nd in nodes_data:
            node = Node(
                id=nd["id"],
                is_root=bool(nd.get("root", False)),
                neighbours=list(nd.get("neighbours", [])),
            )
            graph.add_node(node)

        # Create edges and attach to from_node
        for ed in edges_data:
            edge = Edge(
                id=ed["id"],
                node_id=ed["from_node"],
                lanes=ed.get("lanes", 1),
                edge_type=ed.get("edge_type", "local"),
            )
            node = graph.get_node(ed["from_node"])
            if node is not None:
                node.add_edge(edge)

        # Load per-intersection config for operational params & weights
        for nd in nodes_data:
            node = graph.get_node(nd["id"])
            if node is None:
                continue
            cfg = self.load_intersection_config(nd["id"])
            if not cfg:
                continue
            for edge in node.edges.values():
                edge.min_green = float(cfg.get("min_green", edge.min_green))
                edge.max_green = float(cfg.get("max_green", edge.max_green))
                edge.max_waiting_time = float(
                    cfg.get("max_waiting_time", edge.max_waiting_time)
                )

        return graph
