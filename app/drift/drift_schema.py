from typing import Dict, Any

class DriftSignal:
    def __init__(
        self,
        metric: str,
        baseline: float,
        current: float,
        delta: float,
        threshold: float,
        drifted: bool
    ):
        self.metric = metric
        self.baseline = baseline
        self.current = current
        self.delta = delta
        self.threshold = threshold
        self.drifted = drifted

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metric": self.metric,
            "baseline": self.baseline,
            "current": self.current,
            "delta": self.delta,
            "threshold": self.threshold,
            "drifted": self.drifted
        }


class DriftReport:
    def __init__(self, run_id: str, signals: Dict[str, DriftSignal]):
        self.run_id = run_id
        self.signals = signals
        self.has_drift = any(s.drifted for s in signals.values())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "has_drift": self.has_drift,
            "signals": {k: v.to_dict() for k, v in self.signals.items()}
        }
