"""Rolling-horizon control loop for one intersection node.

Each cycle (30 s): ingest state -> compute edge priorities -> plan ->
publish plan -> execute via TraCI. Runs per node on its own clock.
"""

from __future__ import annotations

import time

from config_loader import ConfigLoader
from data_ingestion import DataIngestion
from executor import Executor
from models import Plan
from planner import Planner
from priority_engine import PriorityEngine
from propagation import Propagation


class ControlLoop:
    def __init__(self, node_id: str, net_file: str = "",
                 sumo_config: str = ""):
        self.node_id = node_id
        loader = ConfigLoader()
        graph = loader.build_graph()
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

    def run_cycle(self, now: float) -> Plan:
        states = self.ingestion.read_all_edges(list(self.node.edges.keys()))
        self.ingestion.apply_to_edges(self.node.edges, states)

        edge_priorities = self.engine.compute_edge_priorities(self.node.edges)

        for nid in self.node.neighbours:
            np_ = self.propagation.get_latest_neighbour_plan(
                self.node, nid, now
            )
            if np_ is not None:
                for gw in np_.green_windows:
                    edge = self.node.get_edge(gw.edge_id)
                    if edge is not None:
                        edge.expected_platoon += 1.0

        plan = self.planner.plan(self.node, edge_priorities, now)
        self.node.current_plan = plan

        neighbour_plan = self.propagation.publish_plan(self.node, plan)

        self.executor.apply_plan(plan, now)
        return plan

    def run(self, sumo_config: str = "", steps: int = 0):
        if sumo_config:
            self.executor.start_sumo(sumo_config)
        try:
            now = time.time()
            count = 0
            while steps == 0 or count < steps:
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
