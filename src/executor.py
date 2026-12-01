"""Edge-level signal execution via TraCI with overlap state machine."""

from __future__ import annotations

from typing import Optional

try:
    import traci
except Exception:  # pragma: no cover - allows import without SUMO installed
    traci = None


class ExecutorState:
    EXECUTING_CURRENT = "executing_current"
    OVERLAP = "overlap"
    EXECUTING_NEW = "executing_new"


class Executor:
    def __init__(self, node_id: str, sumo_binary: str = "sumo-gui"):
        self.node_id = node_id
        self.sumo_binary = sumo_binary
        self.state = ExecutorState.EXECUTING_CURRENT
        self.current_plan = None
        self.new_plan = None
        self.overlap_start: Optional[float] = None

    def start_sumo(self, config_path: str):
        if traci is None:
            raise RuntimeError("traci not installed")
        traci.start([self.sumo_binary, "-c", config_path])

    def close(self):
        if traci is None:
            return
        traci.close(False)

    def apply_plan(self, plan, now: float):
        """Apply plan to SUMO TLS. Manages overlap cutover."""
        if self.state == ExecutorState.EXECUTING_CURRENT:
            self.current_plan = plan
            self.state = ExecutorState.OVERLAP
            self.overlap_start = now
            self._apply_green_windows(plan.green_windows)
        elif self.state == ExecutorState.OVERLAP:
            self._apply_clearance()
            self.new_plan = plan
            self.state = ExecutorState.EXECUTING_NEW
            self._apply_green_windows(plan.green_windows)
        else:
            self.current_plan = plan
            self.state = ExecutorState.EXECUTING_NEW
            self._apply_green_windows(plan.green_windows)

    def _apply_clearance(self):
        if traci is None:
            return
        pass

    def _apply_green_windows(self, windows):
        if traci is None:
            return
        for gw in windows:
            pass

    def step(self, now: float):
        if traci is None:
            return
        traci.simulationStep()
        if self.state == ExecutorState.OVERLAP and self.overlap_start is not None:
            if self.new_plan is not None:
                self.state = ExecutorState.EXECUTING_NEW

    def hard_preempt_on_starvation(self, edge_id: str):
        if self.state != ExecutorState.EXECUTING_NEW:
            return
        if traci is None:
            return
        pass
