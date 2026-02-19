import requests
from typing import Dict, Any
from app.alerter.base import Alerter

class WebhookAlerter(Alerter):
    """
    An alerter that sends notifications to a webhook URL.
    """
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    def send_alert(self, policy_decision: Dict[str, Any], risk_report: Dict[str, Any]):
        """
        Sends the alert to the configured webhook URL.

        Args:
            policy_decision: The policy decision dictionary.
            risk_report: The risk report dictionary.
        """
        payload = {
            "policy_decision": policy_decision,
            "risk_report": risk_report
        }
        try:
            response = requests.post(self.webhook_url, json=payload, timeout=10)
            response.raise_for_status()  # Raise an exception for bad status codes
        except requests.exceptions.RequestException as e:
            # Handle exceptions for network errors, timeouts, etc.
            print(f"Failed to send webhook alert: {e}")
