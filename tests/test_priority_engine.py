"""Unit tests for the modular edge-priority engine."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from priority_engine import PriorityEngine
from tests import make_edge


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
