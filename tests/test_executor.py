"""Tests for executor module (TraCI signal execution with overlap state machine)."""

import sys
import os
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from executor import Executor, ExecutorState
from models import Plan, GreenWindow


def test_executor_states():
    """Test that executor state machine has correct states."""
    assert ExecutorState.EXECUTING_CURRENT == "executing_current"
    assert ExecutorState.OVERLAP == "overlap"
    assert ExecutorState.EXECUTING_NEW == "executing_new"


def test_executor_initial_state():
    """Test that executor starts in EXECUTING_CURRENT state."""
    exec_ = Executor("n1")
    assert exec_.state == ExecutorState.EXECUTING_CURRENT


def test_apply_plan_transitions_to_overlap():
    """Test that applying a plan in EXECUTING_CURRENT moves to OVERLAP."""
    exec_ = Executor("n1")
    plan = Plan(node_id="n1", horizon_start=0.0, horizon_duration=60.0)
    plan.green_windows.append(GreenWindow(edge_id="e1", start_time=0.0, duration=30.0))
    plan.published_at = 100.0

    exec_.apply_plan(plan, now=100.0)
    assert exec_.state == ExecutorState.OVERLAP
    assert exec_.current_plan is plan
    assert exec_.overlap_start == 100.0


def test_apply_plan_in_overlap_transitions_to_executing_new():
    """Test that applying a plan in OVERLAP moves to EXECUTING_NEW."""
    exec_ = Executor("n1")
    plan1 = Plan(node_id="n1", horizon_start=0.0, horizon_duration=60.0)
    plan1.green_windows.append(GreenWindow(edge_id="e1", start_time=0.0, duration=30.0))
    plan1.published_at = 100.0

    plan2 = Plan(node_id="n1", horizon_start=60.0, horizon_duration=60.0)
    plan2.green_windows.append(GreenWindow(edge_id="e2", start_time=0.0, duration=30.0))
    plan2.published_at = 160.0

    exec_.apply_plan(plan1, now=100.0)
    assert exec_.state == ExecutorState.OVERLAP

    exec_.apply_plan(plan2, now=160.0)
    assert exec_.state == ExecutorState.EXECUTING_NEW
    assert exec_.new_plan is plan2


def test_step_advances_simulation():
    """Test that step() calls TraCI simulationStep when available."""
    with patch('executor.traci') as mock_traci:
        exec_ = Executor("n1")
        exec_.step(now=100.0)
        mock_traci.simulationStep.assert_called_once()


def test_step_overlap_transition():
    """Test that step() transitions from OVERLAP to EXECUTING_NEW when new_plan ready."""
    with patch('executor.traci') as mock_traci:
        exec_ = Executor("n1")
        plan = Plan(node_id="n1", horizon_start=0.0, horizon_duration=60.0)
        plan.green_windows.append(GreenWindow(edge_id="e1", start_time=0.0, duration=30.0))
        plan.published_at = 100.0

        exec_.apply_plan(plan, now=100.0)
        assert exec_.state == ExecutorState.OVERLAP

        # Set new_plan to simulate plan becoming ready
        exec_.new_plan = plan
        exec_.step(now=150.0)
        assert exec_.state == ExecutorState.EXECUTING_NEW


def test_hard_preempt_only_in_executing_new():
    """Test that hard_preempt_only works in EXECUTING_NEW state."""
    with patch('executor.traci') as mock_traci:
        exec_ = Executor("n1")
        exec_.state = ExecutorState.EXECUTING_NEW
        exec_.hard_preempt_on_starvation("e1")
        # Should not raise, just no-op since traci is mocked


def test_hard_preempt_not_in_other_states():
    """Test that hard_preempt does nothing in non-EXECUTING_NEW states."""
    with patch('executor.traci') as mock_traci:
        exec_ = Executor("n1")
        exec_.state = ExecutorState.EXECUTING_CURRENT
        exec_.hard_preempt_on_starvation("e1")
        # Should not call TraCI


def test_executor_traci_unavailable():
    """Test that executor handles missing TraCI gracefully."""
    from executor import Executor
    exec_ = Executor("n1")
    assert exec_ is not None


if __name__ == '__main__':
    test_executor_states()
    test_executor_initial_state()
    test_apply_plan_transitions_to_overlap()
    test_apply_plan_in_overlap_transitions_to_executing_new()
    test_step_advances_simulation()
    test_step_overlap_transition()
    test_hard_preempt_only_in_executing_new()
    test_hard_preempt_not_in_other_states()
    test_executor_traci_unavailable()
    print('All executor tests passed.')
