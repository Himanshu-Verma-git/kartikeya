"""Tests for propagation module (BFS layers, planning order, neighbour plans)."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from propagation import Propagation
from models import NetworkGraph, Node, Edge, Plan, GreenWindow


def build_test_graph():
    """Build a simple graph: root -> A, B -> C, D"""
    graph = NetworkGraph()
    graph.root_id = "root"

    root = Node(id="root", is_root=True, neighbours=["A", "B"])
    a = Node(id="A", neighbours=["root", "C"])
    b = Node(id="B", neighbours=["root", "D"])
    c = Node(id="C", neighbours=["A"])
    d = Node(id="D", neighbours=["B"])

    for n in [root, a, b, c, d]:
        graph.add_node(n)
    return graph


def test_compute_layers_bfs_from_root():
    prop = Propagation()
    graph = build_test_graph()
    layers = prop.compute_layers(graph)

    assert 0 in layers
    assert "root" in layers[0]
    assert 1 in layers
    assert "A" in layers[1]
    assert "B" in layers[1]
    assert 2 in layers
    assert "C" in layers[2]
    assert "D" in layers[2]


def test_each_node_in_exactly_one_layer():
    prop = Propagation()
    graph = build_test_graph()
    prop.compute_layers(graph)

    all_nodes = []
    for layer_nodes in graph.layers.values():
        all_nodes.extend(layer_nodes)
    assert len(all_nodes) == len(graph.nodes)
    assert len(set(all_nodes)) == len(graph.nodes)


def test_root_layer_zero():
    prop = Propagation()
    graph = build_test_graph()
    prop.compute_layers(graph)
    root = graph.get_node("root")
    assert root.layer == 0


def test_planning_order_layer_asc():
    prop = Propagation()
    graph = build_test_graph()
    prop.compute_layers(graph)

    # Set priorities: B higher than A in layer 1
    graph.get_node("A").priority = 0.3
    graph.get_node("B").priority = 0.8

    node_priorities = {"root": 1.0, "A": 0.3, "B": 0.8, "C": 0.1, "D": 0.2}
    order = prop.planning_order(graph, node_priorities)

    # Root first (layer 0)
    assert order[0] == "root"
    # Layer 1: B before A (higher priority first)
    b_idx = order.index("B")
    a_idx = order.index("A")
    assert b_idx < a_idx
    # Layer 2 after layer 1
    c_idx = order.index("C")
    d_idx = order.index("D")
    assert c_idx > b_idx and c_idx > a_idx
    assert d_idx > b_idx and d_idx > a_idx


def test_planning_order_empty_graph():
    prop = Propagation()
    graph = NetworkGraph()
    order = prop.planning_order(graph, {})
    assert order == []


def test_publish_plan_creates_neighbour_plan():
    prop = Propagation()
    graph = build_test_graph()
    root = graph.get_node("root")
    plan = Plan(node_id="root", horizon_start=0.0, horizon_duration=60.0)
    plan.green_windows.append(GreenWindow(edge_id="e1", start_time=0.0, duration=30.0))
    plan.published_at = 100.0

    np_ = prop.publish_plan(root, plan)
    assert np_.node_id == "root"
    assert len(np_.green_windows) == 1
    assert np_.green_windows[0].edge_id == "e1"
    assert np_.published_at == 100.0


def test_consume_and_get_latest_neighbour_plan():
    prop = Propagation(ttl_seconds=60.0)
    graph = build_test_graph()
    node_a = graph.get_node("A")

    np_ = Propagation().publish_plan(
        graph.get_node("root"),
        Plan(node_id="root", horizon_start=0.0, horizon_duration=60.0, published_at=100.0)
    )
    prop.consume_plan(node_a, "root", np_, now=120.0)

    retrieved = prop.get_latest_neighbour_plan(node_a, "root", now=120.0)
    assert retrieved is not None
    assert retrieved.node_id == "root"


def test_neighbour_plan_stale_after_ttl():
    prop = Propagation(ttl_seconds=60.0)
    graph = build_test_graph()
    node_a = graph.get_node("A")

    np_ = Propagation().publish_plan(
        graph.get_node("root"),
        Plan(node_id="root", horizon_start=0.0, horizon_duration=60.0, published_at=10.0)
    )
    prop.consume_plan(node_a, "root", np_, now=100.0)

    # now=80, published_at=10, diff=70 > ttl=60, so stale
    retrieved = prop.get_latest_neighbour_plan(node_a, "root", now=80.0)
    assert retrieved is None


if __name__ == '__main__':
    test_compute_layers_bfs_from_root()
    test_each_node_in_exactly_one_layer()
    test_root_layer_zero()
    test_planning_order_layer_asc()
    test_planning_order_empty_graph()
    test_publish_plan_creates_neighbour_plan()
    test_consume_and_get_latest_neighbour_plan()
    test_neighbour_plan_stale_after_ttl()
    print('All propagation tests passed.')
