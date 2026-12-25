"""
Federal lottery data collection service.
"""

from base import BaseService


class FederalService(BaseService):
    """Service for collecting Federal lottery results."""

    # The API responds 500 for these draws
    unavailable = frozenset([*range(5367, 5376), *range(5490, 5499)])

    @property
    def name(self) -> str:
        return "federal"

    @property
    def base_url(self) -> str:
        return "https://servicebus2.caixa.gov.br/portaldeloterias/api/federal"


def main():
    """Entry point called by the orchestrator."""
    service = FederalService()
    service.run()
