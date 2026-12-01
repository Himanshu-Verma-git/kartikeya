"""Tests for config_loader module."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from config_loader import ConfigLoader
from models import NetworkGraph, Node, Edge


def test_load_network_returns_root_and_nodes():
    loader = ConfigLoader()
    data = loader.load_network()
    assert 'root' in data
    assert 'nodes' in data
    assert 'edges' in data
    assert data['root'] == 'central_avenue_main_st'
    assert len(data['nodes']) > 0


def test_build_graph_returns_networkgraph():
    loader = ConfigLoader()
    graph = loader.build_graph()
    assert isinstance(graph, NetworkGraph)
    assert graph.root_id == 'central_avenue_main_st'
    assert len(graph.nodes) > 0


def test_root_node_is_root():
    loader = ConfigLoader()
    graph = loader.build_graph()
    root = graph.get_node('central_avenue_main_st')
    assert root is not None
    assert root.is_root is True


def test_non_root_nodes_not_root():
    loader = ConfigLoader()
    graph = loader.build_graph()
    for nid, node in graph.nodes.items():
        if nid != 'central_avenue_main_st':
            assert node.is_root is False


def test_edges_attached_to_from_node():
    loader = ConfigLoader()
    graph = loader.build_graph()
    # Find an edge from network.yaml
    data = loader.load_network()
    for ed in data['edges']:
        from_node = ed['from_node']
        edge_id = ed['id']
        node = graph.get_node(from_node)
        assert node is not None, f"Node {from_node} not found for edge {edge_id}"
        assert edge_id in node.edges, f"Edge {edge_id} not attached to node {from_node}"
        assert node.edges[edge_id].node_id == from_node


def test_intersection_config_loads():
    loader = ConfigLoader()
    cfg = loader.load_intersection_config('central_avenue_main_st')
    assert 'conflict_matrix' in cfg
    assert 'priority_weights' in cfg
    assert 'min_green' in cfg
    assert 'max_green' in cfg


def test_priority_weights_sum_to_one():
    loader = ConfigLoader()
    cfg = loader.load_intersection_config('central_avenue_main_st')
    weights = cfg['priority_weights']
    total = sum(weights.values())
    assert abs(total - 1.0) < 1e-9


def test_missing_intersection_config_returns_empty():
    loader = ConfigLoader()
    cfg = loader.load_intersection_config('nonexistent_node')
    assert cfg == {}


def test_node_ids():
    loader = ConfigLoader()
    graph = loader.build_graph()
    ids = graph.node_ids()
    assert 'central_avenue_main_st' in ids
    assert len(ids) == len(graph.nodes)


if __name__ == '__main__':
    test_load_network_returns_root_and_nodes()
    test_build_graph_returns_networkgraph()
    test_root_node_is_root()
    test_non_root_nodes_not_root()
    test_edges_attached_to_from_node()
    test_intersection_config_loads()
    test_priority_weights_sum_to_one()
    test_missing_intersection_config_returns_empty()
    test_node_ids()
    print('All config_loader tests passed.')
