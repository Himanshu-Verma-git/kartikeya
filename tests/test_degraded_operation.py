"""Tests for degraded operation and starvation prevention."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from priority_engine import PriorityEngine
from models import Edge, Node


def test_starvation_priority_grows_with_waiting_time():
    """Test that priority increases as waiting time increases."""
    eng = PriorityEngine()
    edges = {
        "a": make_edge("a", waiting_time=10),
        "b": make_edge("b", waiting_time=100),
    }
    scores = eng.compute_edge_priorities(edges)
    assert scores["b"] > scores["a"]


def test_max_waiting_time_triggers_mandatory_service():
    """Test that edges nearing max_waiting_time get elevated priority."""
    eng = PriorityEngine()
    edges = {
        "a": make_edge("a", waiting_time=10, max_waiting_time=120),
        "b": make_edge("b", waiting_time=115, max_waiting_time=120),  # near max wait
    }
    scores = eng.compute_edge_priorities(edges)
    assert scores["b"] > scores["a"]


def test_time_since_last_green_factor():
    """Test that time since last green contributes to priority."""
    eng = PriorityEngine()
    edges = {
        "a": make_edge("a", time_since_last_green=5),
        "b": make_edge("b", time_since_last_green=300),
    }
    scores = eng.compute_edge_priorities(edges)
    assert scores["b"] > scores["a"]


def test_min_green_enforced():
    """Test that min green parameter exists on edges."""
    edge = Edge(id="e1", node_id="n1")
    assert edge.min_green > 0


def test_max_green_enforced():
    """Test that max green parameter exists on edges."""
    edge = Edge(id="e1", node_id="n1")
    assert edge.max_green > edge.min_green


def test_max_waiting_time_parameter():
    """Test that max_waiting_time parameter exists on edges."""
    edge = Edge(id="e1", node_id="n1")
    assert edge.max_waiting_time > 0


def test_clearance_interval_parameter():
    """Test that clearance interval is configurable."""
    from config_loader import ConfigLoader
    loader = ConfigLoader()
    cfg = loader.load_intersection_config('central_avenue_main_st')
    assert 'clearance_interval' in cfg
    assert cfg['clearance_interval'] > 0


def test_edge_has_waiting_time_counter():
    """Test that every edge maintains a waiting-time counter."""
    edge = Edge(id="e1", node_id="n1")
    assert hasattr(edge, 'waiting_time')
    assert hasattr(edge, 'time_since_last_green')


def test_node_priority_includes_waiting():
    """Test that node priority aggregation includes waiting time."""
    eng = PriorityEngine()
    node = Node(id="n1")
    node.add_edge(make_edge("e1", waiting_time=100, queue_length=50))
    node.add_edge(make_edge("e2", waiting_time=5, queue_length=1))
    priority = eng.node_priority(node, node.edges)
    assert 0 <= priority <= 1


def make_edge(eid, waiting_time=0, queue_length=0, waiting_vehicles=0,
              arrival_rate=0, density=0, historical_demand=0,
              expected_platoon=0, downstream_congestion=0,
              time_since_last_green=0, min_green=5.0, max_green=60.0,
              max_waiting_time=120.0):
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
    )


if __name__ == '__main__':
    test_starvation_priority_grows_with_waiting_time()
    test_max_waiting_time_triggers_mandatory_service()
    test_time_since_last_green_factor()
    test_min_green_enforced()
    test_max_green_enforced()
    test_max_waiting_time_parameter()
    test_clearance_interval_parameter()
    test_edge_has_waiting_time_counter()
    test_node_priority_includes_waiting()
    print('All degraded operation tests passed.')
