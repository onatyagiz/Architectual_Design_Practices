"""Deterministic conversion of a 2D survey drawing into a scene file."""

__version__ = "0.2.0"


class StopBuild(Exception):
    """The pipeline cannot proceed and a person has to act (REQ-003, REQ-012)."""

    def __init__(self, stage: str, reason: str, action: str):
        super().__init__(reason)
        self.stage = stage
        self.reason = reason
        self.action = action
