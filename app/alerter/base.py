from abc import ABC, abstractmethod
from typing import Dict, Any

class Alerter(ABC):
    """
    Abstract base class for all alerters.
    """
    @abstractmethod
    def send_alert(self, policy_decision: Dict[str, Any], risk_report: Dict[str, Any]):
        """
        Sends an alert with the given policy decision and risk report.

        Args:
            policy_decision: The policy decision dictionary.
            risk_report: The risk report dictionary.
        """
        pass
