"""Read per-edge traffic state from SUMO via TraCI."""

from __future__ import annotations

from typing import Dict

try:
    import traci
    import sumolib
except Exception:  # pragma: no cover
    traci = None
    sumolib = None

from models import Edge


class DataIngestion:
    def __init__(self, net_file: Optional[str] = None):
        self.net = sumolib.net.readNet(net_file) if (sumolib and net_file) else None

    def read_edge_state(self, edge_id: str) -> Dict:
        """Query live TraCI values for one edge."""
        if traci is None:
            return {}
        try:
            return {
                "vehicle_count": traci.edge.getLastStepVehicleNumber(edge_id),
                "queue_length": traci.edge.getLastStepLength(edge_id),
                "mean_speed": traci.edge.getLastStepMeanSpeed(edge_id),
                "occupancy": traci.edge.getLastStepOccupancy(edge_id),
            }
        except Exception:
            return {}

    def read_all_edges(self, edge_ids: list) -> Dict[str, Dict]:
        return {eid: self.read_edge_state(eid) for eid in edge_ids}

    def apply_to_edges(self, edges: Dict[str, Edge],
                       states: Dict[str, Dict]) -> None:
        """Merge live state into Edge objects."""
        for eid, st in states.items():
            edge = edges.get(eid)
            if edge is None:
                continue
            edge.queue_length = st.get("queue_length", edge.queue_length)
            edge.waiting_vehicles = st.get("vehicle_count", edge.waiting_vehicles)
            edge.avg_speed = st.get("mean_speed", edge.avg_speed)
            edge.density = st.get("occupancy", edge.density)
