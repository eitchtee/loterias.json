"""
Mega-Sena da Virada lottery data collection service.
Filters the saved Mega-Sena draws, so it must run after the mega-sena service.
"""

import json

from base import BaseService


class MegaSenaDaViradaService(BaseService):
    """Service for collecting Mega-Sena da Virada lottery results."""

    @property
    def name(self) -> str:
        return "mega-sena-da-virada"

    @property
    def base_url(self) -> str:
        return "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena"

    def _is_virada(self, draw: dict) -> bool:
        """
        Check if a draw is a Mega-Sena da Virada.

        It is held on 31/12 since 2008, sometimes postponed to 01/01 (e.g. draw 2955).
        No regular draw has ever been held on 01/01.
        """
        day, month, year = draw["data"].split("/")
        return (day, month) == ("01", "01") or (
            (day, month) == ("31", "12") and int(year) >= 2008
        )

    def run(self) -> None:
        """Filter Virada draws from the saved Mega-Sena draws."""
        path = self.data_dir / "mega-sena.json"
        draws = json.loads(path.read_text(encoding="utf-8"))
        self.save_json([draw for draw in draws if self._is_virada(draw)])


def main():
    """Entry point called by the orchestrator."""
    service = MegaSenaDaViradaService()
    service.run()
