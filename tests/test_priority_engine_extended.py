"""Extended tests for priority_engine module."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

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


def test_default_weights_sum_to_one():
    eng = PriorityEngine()
    total = sum(eng.weights.values())
    assert abs(total - 1.0) < 1e-9


def test_higher_waiting_time_yields_higher_priority():
    eng = PriorityEngine()
    edges = {
        "a": make_edge("a", waiting_time=100),
        "b": make_edge("b", waiting_time=10),
    }
    scores = eng.compute_edge_priorities(edges)
    assert scores["a"] > scores["b"]


def test_higher_queue_yields_higher_priority():
    eng = PriorityEngine()
    edges = {
        "a": make_edge("a", queue_length=50),
        "b": make_edge("b", queue_length=5),
    }
    scores = eng.compute_edge_priorities(edges)
    assert scores["a"] > scores["b"]


def test_empty_edges_returns_empty():
    eng = PriorityEngine()
    scores = eng.compute_edge_priorities({})
    assert scores == {}


def test_single_edge_returns_score():
    eng = PriorityEngine()
    edges = {"a": make_edge("a", waiting_time=30)}
    scores = eng.compute_edge_priorities(edges)
    assert "a" in scores
    assert 0 <= scores["a"] <= 1


def test_custom_weights():
    custom = {
        "waiting_time": 0.5,
        "queue_length": 0.5,
        "waiting_vehicles": 0.0,
        "arrival_rate": 0.0,
        "edge_density": 0.0,
        "historical_demand": 0.0,
        "expected_platoon": 0.0,
        "downstream_congestion": 0.0,
        "time_since_last_green": 0.0,
    }
    eng = PriorityEngine(weights=custom)
    edges = {
        "a": make_edge("a", waiting_time=100, queue_length=0),
        "b": make_edge("b", waiting_time=0, queue_length=100),
    }
    scores = eng.compute_edge_priorities(edges)
    # With equal weights on waiting_time and queue_length, and normalized values,
    # both should have similar scores if waiting_time=100 and queue_length=100 normalize similarly
    assert "a" in scores
    assert "b" in scores


def test_node_priority_aggregation():
    eng = PriorityEngine()
    from models import Node
    node = Node(id="n1")
    node.add_edge(make_edge("e1", waiting_time=50, queue_length=30))
    node.add_edge(make_edge("e2", waiting_time=10, queue_length=5))
    priority = eng.node_priority(node, node.edges)
    assert 0 <= priority <= 1


def test_priority_bounded_0_to_1():
    eng = PriorityEngine()
    edges = {
        "a": make_edge("a", waiting_time=10000, queue_length=10000),
        "b": make_edge("b", waiting_time=0, queue_length=0),
    }
    scores = eng.compute_edge_priorities(edges)
    for s in scores.values():
        assert 0 <= s <= 1


if __name__ == '__main__':
    test_default_weights_sum_to_one()
    test_higher_waiting_time_yields_higher_priority()
    test_higher_queue_yields_higher_priority()
    test_empty_edges_returns_empty()
    test_single_edge_returns_score()
    test_custom_weights()
    test_node_priority_aggregation()
    test_priority_bounded_0_to_1()
    print('All priority_engine tests passed.')
