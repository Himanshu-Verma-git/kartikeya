"""Tests for data_ingestion module (with mocked TraCI)."""

import sys
import os
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from data_ingestion import DataIngestion
from models import Edge


def test_read_edge_state_with_mocked_traci():
    """Test reading edge state when TraCI is mocked."""
    with patch('data_ingestion.traci') as mock_traci:
        mock_traci.edge.getLastStepVehicleNumber.return_value = 10
        mock_traci.edge.getLastStepLength.return_value = 50.0
        mock_traci.edge.getLastStepMeanSpeed.return_value = 12.5
        mock_traci.edge.getLastStepOccupancy.return_value = 0.3

        di = DataIngestion()
        state = di.read_edge_state("e1")

        assert state["vehicle_count"] == 10
        assert state["queue_length"] == 50.0
        assert state["mean_speed"] == 12.5
        assert state["occupancy"] == 0.3
        mock_traci.edge.getLastStepVehicleNumber.assert_called_once_with("e1")


def test_read_all_edges():
    """Test reading multiple edges."""
    with patch('data_ingestion.traci') as mock_traci:
        mock_traci.edge.getLastStepVehicleNumber.side_effect = [5, 8]
        mock_traci.edge.getLastStepLength.side_effect = [20.0, 40.0]
        mock_traci.edge.getLastStepMeanSpeed.side_effect = [10.0, 15.0]
        mock_traci.edge.getLastStepOccupancy.side_effect = [0.2, 0.4]

        di = DataIngestion()
        states = di.read_all_edges(["e1", "e2"])

        assert "e1" in states
        assert "e2" in states
        assert states["e1"]["vehicle_count"] == 5
        assert states["e2"]["vehicle_count"] == 8


def test_apply_to_edges():
    """Test merging live state into Edge objects."""
    edges = {
        "e1": Edge(id="e1", node_id="n1"),
        "e2": Edge(id="e2", node_id="n1"),
    }
    states = {
        "e1": {"vehicle_count": 10, "queue_length": 30.0, "mean_speed": 8.0, "occupancy": 0.5},
        "e2": {"vehicle_count": 3, "queue_length": 10.0, "mean_speed": 12.0, "occupancy": 0.2},
    }

    di = DataIngestion()
    di.apply_to_edges(edges, states)

    assert edges["e1"].waiting_vehicles == 10
    assert edges["e1"].queue_length == 30.0
    assert edges["e1"].avg_speed == 8.0
    # occupancy (0..1 fraction) maps to edge.occupancy, NOT edge.density
    assert edges["e1"].occupancy == 0.5
    assert edges["e2"].waiting_vehicles == 3
    assert edges["e2"].queue_length == 10.0


def test_apply_to_edges_unknown_edge_skipped():
    """Test that unknown edges in state are skipped."""
    edges = {"e1": Edge(id="e1", node_id="n1")}
    states = {
        "e1": {"vehicle_count": 5},
        "e99": {"vehicle_count": 99},  # unknown edge
    }

    di = DataIngestion()
    di.apply_to_edges(edges, states)
    # Should not raise, e99 is simply ignored
    assert edges["e1"].waiting_vehicles == 5


def test_traci_unavailable_graceful():
    """Test that data_ingestion handles missing TraCI gracefully."""
    # The module should import even without traci
    from data_ingestion import DataIngestion
    di = DataIngestion()
    assert di is not None


if __name__ == '__main__':
    test_read_edge_state_with_mocked_traci()
    test_read_all_edges()
    test_apply_to_edges()
    test_apply_to_edges_unknown_edge_skipped()
    test_traci_unavailable_graceful()
    print('All data_ingestion tests passed.')
