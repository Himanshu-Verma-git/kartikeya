"""Tests for planner module (greedy signal schedule)."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from planner import Planner
from models import Node, Edge, Plan


def make_node_with_edges():
    """Create a node with 4 edges and a conflict matrix."""
    node = Node(id="n1")
    node.add_edge(Edge(id="e_north", node_id="n1"))
    node.add_edge(Edge(id="e_south", node_id="n1"))
    node.add_edge(Edge(id="e_east", node_id="n1"))
    node.add_edge(Edge(id="e_west", node_id="n1"))
    return node


def test_planner_produces_plan_within_horizon():
    """Test that all green windows fit within the 60-second horizon."""
    planner = Planner(conflict_matrix=[["e_north", "e_south"]],
                      clearance_interval=4.0,
                      horizon_seconds=60.0)
    node = make_node_with_edges()
    priorities = {"e_north": 0.9, "e_south": 0.8, "e_east": 0.7, "e_west": 0.6}
    plan = planner.plan(node, priorities, now=100.0)

    assert isinstance(plan, Plan)
    assert plan.node_id == "n1"
    assert plan.horizon_duration == 60.0
    for gw in plan.green_windows:
        assert gw.start_time >= 0
        assert gw.start_time + gw.duration <= 60.0 + 1e-6


def test_conflicting_edges_not_simultaneous():
    """Test that conflicting edges never overlap green."""
    planner = Planner(conflict_matrix=[["e_north", "e_south"]],
                      clearance_interval=4.0,
                      horizon_seconds=60.0)
    node = make_node_with_edges()
    priorities = {"e_north": 0.9, "e_south": 0.9, "e_east": 0.9, "e_west": 0.9}
    plan = planner.plan(node, priorities, now=100.0)

    for i, gw1 in enumerate(plan.green_windows):
        for gw2 in plan.green_windows[i + 1:]:
            is_conflict = (gw1.edge_id in ["e_north", "e_south"] and
                          gw2.edge_id in ["e_north", "e_south"] and
                          gw1.edge_id != gw2.edge_id)
            if is_conflict:
                assert (gw1.start_time >= gw2.start_time + gw2.duration or
                        gw2.start_time >= gw1.start_time + gw1.duration), \
                    f"Conflicting edges {gw1.edge_id} and {gw2.edge_id} overlap"


def test_clearance_interval_applied():
    """Test that clearance interval separates conflicting green windows."""
    planner = Planner(conflict_matrix=[["e_north", "e_south"]],
                      clearance_interval=4.0,
                      horizon_seconds=60.0)
    node = make_node_with_edges()
    priorities = {"e_north": 0.9, "e_south": 0.9, "e_east": 0.1, "e_west": 0.1}
    plan = planner.plan(node, priorities, now=100.0)

    north_gw = next((gw for gw in plan.green_windows if gw.edge_id == "e_north"), None)
    south_gw = next((gw for gw in plan.green_windows if gw.edge_id == "e_south"), None)
    if north_gw and south_gw:
        if north_gw.start_time < south_gw.start_time:
            assert south_gw.start_time >= north_gw.start_time + north_gw.duration + 4.0 - 1e-6
        else:
            assert north_gw.start_time >= south_gw.start_time + south_gw.duration + 4.0 - 1e-6


def test_min_green_enforced():
    """Test that min green is enforced for scheduled edges."""
    planner = Planner(conflict_matrix=[],
                      clearance_interval=4.0,
                      horizon_seconds=60.0)
    node = make_node_with_edges()
    # Give all edges min_green of 10
    for edge in node.edges.values():
        edge.min_green = 10.0
        edge.max_green = 30.0
    priorities = {"e_north": 0.9, "e_south": 0.8, "e_east": 0.7, "e_west": 0.6}
    plan = planner.plan(node, priorities, now=100.0)

    for gw in plan.green_windows:
        assert gw.duration >= 10.0 - 1e-6


def test_max_green_enforced():
    """Test that max green is enforced."""
    planner = Planner(conflict_matrix=[],
                      clearance_interval=4.0,
                      horizon_seconds=60.0)
    node = make_node_with_edges()
    for edge in node.edges.values():
        edge.min_green = 5.0
        edge.max_green = 10.0
    priorities = {"e_north": 0.9, "e_south": 0.8, "e_east": 0.7, "e_west": 0.6}
    plan = planner.plan(node, priorities, now=100.0)

    for gw in plan.green_windows:
        assert gw.duration <= 10.0 + 1e-6


def test_higher_priority_scheduled_first():
    """Test that higher priority edges are scheduled earlier."""
    planner = Planner(conflict_matrix=[],
                      clearance_interval=4.0,
                      horizon_seconds=60.0)
    node = make_node_with_edges()
    # Set max_green low enough that all edges can fit in horizon
    for edge in node.edges.values():
        edge.max_green = 10.0
        edge.min_green = 5.0
    priorities = {"e_north": 0.95, "e_south": 0.50, "e_east": 0.30, "e_west": 0.10}
    plan = planner.plan(node, priorities, now=100.0)

    edge_order = [gw.edge_id for gw in plan.green_windows]
    # Highest priority edge should have the earliest start time
    start_times = {gw.edge_id: gw.start_time for gw in plan.green_windows}
    assert start_times["e_north"] < start_times["e_south"]
    assert start_times["e_south"] < start_times["e_east"]
    assert start_times["e_east"] < start_times["e_west"]


def test_empty_node_produces_empty_plan():
    """Test that a node with no edges produces an empty plan."""
    planner = Planner(conflict_matrix=[], clearance_interval=4.0, horizon_seconds=60.0)
    node = Node(id="n1")
    priorities = {}
    plan = planner.plan(node, priorities, now=100.0)
    assert len(plan.green_windows) == 0


if __name__ == '__main__':
    test_planner_produces_plan_within_horizon()
    test_conflicting_edges_not_simultaneous()
    test_clearance_interval_applied()
    test_min_green_enforced()
    test_max_green_enforced()
    test_higher_priority_scheduled_first()
    test_empty_node_produces_empty_plan()
    print('All planner tests passed.')
