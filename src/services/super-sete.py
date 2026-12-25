"""
Super Sete lottery data collection service.
"""

from base import BaseService


class SuperSeteService(BaseService):
    """Service for collecting Super Sete lottery results."""

    # servicebus3 has a stricter rate limit
    REQUEST_DELAY = 5

    @property
    def name(self) -> str:
        return "super-sete"

    @property
    def base_url(self) -> str:
        # servicebus2 responds 500 for this lottery since October 2026
        return "https://servicebus3.caixa.gov.br/portaldeloterias/api/supersete"


def main():
    """Entry point called by the orchestrator."""
    service = SuperSeteService()
    service.run()
