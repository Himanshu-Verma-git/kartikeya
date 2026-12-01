"""Unit tests for the modular edge-priority engine."""

from priority_engine import PriorityEngine
from models import Edge


def make_edge(eid, waiting_time=0, queue_length=0, waiting_vehicles=0,
              arrival_rate=0, density=0, historical_demand=0,
              expected_platoon=0, downstream_congestion=0,
              time_since_last_green=0):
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
    )


def test_higher_waiting_time_yields_higher_priority():
    eng = PriorityEngine()
    edges = {
        "a": make_edge("a", waiting_time=100),
        "b": make_edge("b", waiting_time=10),
    }
    scores = eng.compute_edge_priorities(edges)
    assert scores["a"] > scores["b"]


def test_weights_sum_to_one():
    eng = PriorityEngine()
    total = sum(eng.weights.values())
    assert abs(total - 1.0) < 1e-9


def test_empty_edges_returns_empty():
    eng = PriorityEngine()
    scores = eng.compute_edge_priorities({})
    assert scores == {}
