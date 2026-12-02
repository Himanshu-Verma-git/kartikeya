"""Tests for control_loop module (rolling-horizon orchestrator)."""

import sys
import os
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from control_loop import ControlLoop
from models import Plan, GreenWindow


def test_control_loop_initializes():
    """Test that ControlLoop initializes with a valid node."""
    loop = ControlLoop("central_avenue_main_st")
    assert loop.node is not None
    assert loop.node.id == "central_avenue_main_st"
    assert loop.node.is_root is True
    assert loop.engine is not None
    assert loop.planner is not None
    assert loop.propagation is not None
    assert loop.ingestion is not None
    assert loop.executor is not None


def test_control_loop_unknown_node_raises():
    """Test that unknown node ID raises ValueError."""
    try:
        ControlLoop("nonexistent_node")
        assert False, "Should have raised ValueError"
    except ValueError:
        pass


def test_run_cycle_returns_plan():
    """Test that run_cycle produces a valid Plan."""
    loop = ControlLoop("central_avenue_main_st")
    plan = loop.run_cycle(now=100.0)
    assert isinstance(plan, Plan)
    assert plan.node_id == "central_avenue_main_st"
    assert plan.horizon_start == 100.0
    assert plan.horizon_duration == 60.0


def test_run_cycle_publishes_neighbour_plan():
    """Test that run_cycle publishes a neighbour plan."""
    loop = ControlLoop("central_avenue_main_st")
    plan = loop.run_cycle(now=200.0)
    assert plan.published_at == 200.0
    # Verify the plan was stored as current_plan
    assert loop.node.current_plan is plan


def test_green_windows_respect_horizon():
    """Test that green windows fit within the 60-second horizon."""
    loop = ControlLoop("central_avenue_main_st")
    plan = loop.run_cycle(now=300.0)
    for gw in plan.green_windows:
        assert gw.start_time >= 0
        assert gw.start_time + gw.duration <= 60.0 + 1e-6


def test_no_conflicting_green_windows():
    """Test that conflicting edges are not green simultaneously."""
    loop = ControlLoop("central_avenue_main_st")
    plan = loop.run_cycle(now=400.0)
    conflict_matrix = loop.planner.conflict_matrix
    for i, gw1 in enumerate(plan.green_windows):
        for gw2 in plan.green_windows[i+1:]:
            conflicts = any(
                gw1.edge_id in pair and gw2.edge_id in pair
                for pair in conflict_matrix
            )
            if conflicts:
                # Non-overlapping check
                assert (gw1.start_time >= gw2.start_time + gw2.duration or
                        gw2.start_time >= gw1.start_time + gw1.duration), \
                    f"Conflicting edges {gw1.edge_id} and {gw2.edge_id} overlap"


def test_executor_apply_plan_called():
    """Test that executor.apply_plan is called during run_cycle."""
    loop = ControlLoop("central_avenue_main_st")
    with patch.object(loop.executor, 'apply_plan') as mock_apply:
        loop.run_cycle(now=500.0)
        # apply_plan is called once per node in the network (layer-aware planning)
        assert mock_apply.call_count >= 1


if __name__ == '__main__':
    test_control_loop_initializes()
    test_control_loop_unknown_node_raises()
    test_run_cycle_returns_plan()
    test_run_cycle_publishes_neighbour_plan()
    test_green_windows_respect_horizon()
    test_no_conflicting_green_windows()
    test_executor_apply_plan_called()
    print('All control_loop tests passed.')
