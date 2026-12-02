"""Shared test helpers for the Adaptive Traffic Signal Control test suite.

Provides a canonical `make_edge` helper so the same edge-construction logic is
reused across all test modules instead of being duplicated in each file.
"""

from models import Edge


def make_edge(eid, waiting_time=0, queue_length=0, waiting_vehicles=0,
              arrival_rate=0, density=0, historical_demand=0,
              expected_platoon=0, downstream_congestion=0,
              time_since_last_green=0, min_green=5.0, max_green=60.0,
              max_waiting_time=120.0, occupancy=0.0, continuous_green_seconds=0.0):
    """Build an Edge with the standard set of traffic-state attributes."""
    return Edge(
        id=eid,
        node_id="n1",
        waiting_time=waiting_time,
        queue_length=queue_length,
        waiting_vehicles=waiting_vehicles,
        arrival_rate=arrival_rate,
        density=density,
        historical_demand=historical_demand,
        expected_platoon=expected_platoon,
        downstream_congestion=downstream_congestion,
        time_since_last_green=time_since_last_green,
        min_green=min_green,
        max_green=max_green,
        max_waiting_time=max_waiting_time,
        occupancy=occupancy,
        continuous_green_seconds=continuous_green_seconds,
    )
