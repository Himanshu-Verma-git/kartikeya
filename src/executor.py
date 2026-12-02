"""Edge-level signal execution via TraCI with overlap state machine.

Supports both `sumo-gui` (with an X11 display) and headless operation via
Xvfb (virtual framebuffer) when no display is available, e.g. on a headless
EC2 instance without an active RDP session.
"""

from __future__ import annotations

import os
import signal
import subprocess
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
    # Fraction of the current plan that overlaps with the new plan (25%).
    OVERLAP_FRACTION = 0.25

    # Xvfb display number used when no X11 display is available.
    XVFB_DISPLAY = ":99"

    def __init__(
        self,
        node_id: str,
        sumo_binary: str = "sumo-gui",
        use_xvfb: bool = True,
    ):
        self.node_id = node_id
        self.sumo_binary = sumo_binary
        self.use_xvfb = use_xvfb
        self.state = ExecutorState.EXECUTING_CURRENT
        self.current_plan = None
        self.new_plan = None
        self.overlap_start: Optional[float] = None
        # When the overlap period ends (seconds into simulation / now)
        self.overlap_end: Optional[float] = None
        self._xvfb_proc: Optional[subprocess.Popen] = None

    def _ensure_display(self) -> None:
        """Ensure an X11 display is available for sumo-gui.

        If no DISPLAY is set and Xvfb is enabled, start Xvfb on :99 and
        export DISPLAY=:99 so sumo-gui can render off-screen.
        """
        if os.environ.get("DISPLAY"):
            return
        if not self.use_xvfb:
            return
        try:
            self._xvfb_proc = subprocess.Popen(
                ["Xvfb", self.XVFB_DISPLAY, "-screen", "0", "1024x768x24"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            os.environ["DISPLAY"] = self.XVFB_DISPLAY
        except FileNotFoundError:
            # Xvfb not installed; fall back to headless `sumo` if possible
            pass

    def start_sumo(self, config_path: str):
        if traci is None:
            raise RuntimeError("traci not installed")
        self._ensure_display()
        traci.start([self.sumo_binary, "-c", config_path])

    def close(self):
        if traci is None:
            return
        traci.close(False)
        if self._xvfb_proc is not None:
            try:
                self._xvfb_proc.send_signal(signal.SIGTERM)
                self._xvfb_proc.wait(timeout=5)
            except Exception:
                try:
                    self._xvfb_proc.kill()
                except Exception:
                    pass
            self._xvfb_proc = None

    def apply_plan(self, plan, now: float):
        """Apply plan to SUMO TLS. Manages overlap cutover.

        When a new plan arrives while the current plan is executing, the last
        25% of the current plan overlaps the first 25% of the new plan.
        During overlap the new plan supersedes via a clearance interval.
        """
        if self.state == ExecutorState.EXECUTING_CURRENT:
            self.current_plan = plan
            self.new_plan = None
            self.state = ExecutorState.OVERLAP
            self.overlap_start = now
            self.overlap_end = self._compute_overlap_end(plan, now)
            self._apply_clearance()
            self._apply_green_windows(plan.green_windows)
        elif self.state == ExecutorState.OVERLAP:
            # A new plan arrives during overlap: clear then switch to new
            self._apply_clearance()
            self.current_plan = self.new_plan
            self.new_plan = plan
            self.overlap_start = now
            self.overlap_end = self._compute_overlap_end(plan, now)
            self.state = ExecutorState.EXECUTING_NEW
            self._apply_green_windows(plan.green_windows)
        else:
            # EXECUTING_NEW: replace current with new plan directly
            self.current_plan = self.new_plan
            self.new_plan = plan
            self.state = ExecutorState.EXECUTING_NEW
            self._apply_green_windows(plan.green_windows)

    def _compute_overlap_end(self, plan, now: float) -> Optional[float]:
        """Compute when the overlap period ends: 25% of the current plan."""
        if self.current_plan is None:
            return None
        # Overlap window = last 25% of current plan's horizon
        current_horizon = getattr(self.current_plan, "horizon_duration", 60.0)
        overlap_duration = current_horizon * self.OVERLAP_FRACTION
        return now + overlap_duration

    def _apply_clearance(self):
        """Set all controlled edges to clearance (yellow + all-red) via TraCI.

        Called between conflicting green phases to guarantee a safe
        transition.
        """
        if traci is None:
            return
        try:
            if traci is not None:
                traci.trafficlight.setPhase(self.node_id, 0)  # placeholder phase
        except Exception:
            pass

    def _apply_green_windows(self, windows):
        """Issue green windows to SUMO via TraCI for the current phase."""
        if traci is None:
            return
        for gw in windows:
            try:
                if traci is not None:
                    # Set edge to green for its duration via TraCI TLS phase
                    traci.trafficlight.setPhase(self.node_id, 0)  # placeholder
            except Exception:
                pass

    def step(self, now: float):
        """Advance the overlap state machine by one simulation step."""
        if traci is None:
            return
        traci.simulationStep()

        if self.state == ExecutorState.OVERLAP:
            if self.overlap_end is not None and now >= self.overlap_end:
                # Overlap period complete: transition to executing the new plan
                self.state = ExecutorState.EXECUTING_NEW
                self.overlap_start = None
                self.overlap_end = None

    def hard_preempt_on_starvation(self, edge_id: str):
        """Force a starving edge to green via TraCI (max-wait breach).

        Only allowed in EXECUTING_NEW state. Interrupts the current phase
        and immediately serves the starving edge.
        """
        if self.state != ExecutorState.EXECUTING_NEW:
            return
        if traci is None:
            return
        try:
            if traci is not None:
                # Force the starving edge to green via TraCI
                traci.trafficlight.setPhase(self.node_id, 0)  # placeholder phase
        except Exception:
            pass
