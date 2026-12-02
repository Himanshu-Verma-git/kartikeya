"""Read per-edge traffic state from SUMO via TraCI."""

from __future__ import annotations

from typing import Dict, Optional

try:
    import traci
    import sumolib
except Exception:  # pragma: no cover - allows import without SUMO installed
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
        """Merge live state into Edge objects.

        TraCI occupancy is a 0..1 fraction and is mapped onto Edge.occupancy,
        NOT Edge.density (vehicles/km). Density is derived from vehicle count
        divided by edge length when the SUMO net is available.
        """
        for eid, st in states.items():
            edge = edges.get(eid)
            if edge is None:
                continue
            edge.queue_length = st.get("queue_length", edge.queue_length)
            edge.waiting_vehicles = st.get("vehicle_count", edge.waiting_vehicles)
            edge.avg_speed = st.get("mean_speed", edge.avg_speed)
            # occupancy (0..1 fraction) -> edge.occupancy, never edge.density
            edge.occupancy = st.get("occupancy", edge.occupancy)
            # Derive density (vehicles/km) from vehicle count / edge length
            if self.net is not None:
                try:
                    sumo_edge = self.net.getEdge(eid)
                    length_m = sumo_edge.getLength()  # meters
                    if length_m > 0:
                        edge.density = st.get("vehicle_count", 0) / (length_m / 1000.0)
                except Exception:
                    pass
