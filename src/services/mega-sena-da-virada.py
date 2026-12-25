"""
Mega-Sena da Virada lottery data collection service.
Filters Mega-Sena draws held on 31/12 (2008+), or on 01/01 when flagged as special.
Uses cached API responses shared with mega-sena service.
"""

from base import BaseService


class MegaSenaDaViradaService(BaseService):
    """Service for collecting Mega-Sena da Virada lottery results."""

    @property
    def name(self) -> str:
        return "mega-sena-da-virada"

    @property
    def base_url(self) -> str:
        return "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena"

    @property
    def cache_name(self) -> str:
        # Share cache with mega-sena service
        return "mega-sena"

    def _is_virada(self, raw_data: dict) -> bool:
        """
        Check if a draw is a Mega-Sena da Virada.

        A draw is considered Virada if:
        - Date is 31/12 and year is 2008 or later (first Virada was 2008), OR
        - Date is 01/01 and indicadorConcursoEspecial == 2 (e.g. draw 2955)

        The indicator alone is not enough: other special draws also use it (e.g. 3010).
        """
        day, month, year = raw_data["dataApuracao"].split("/")
        if (day, month) == ("31", "12"):
            return int(year) >= 2008

        return (day, month) == ("01", "01") and raw_data.get(
            "indicadorConcursoEspecial"
        ) == 2

    def run(self) -> None:
        """Fetch all Mega-Sena draws and filter Virada draws."""
        self.logger.info("Starting Mega-Sena da Virada data collection...")

        # Get the latest draw to find the current max concurso
        # Always bypass cache so new concursos can be detected on every run
        with self.session.cache_disabled():
            latest_raw = self.fetch_json()
        latest_concurso = latest_raw["numero"]
        self.logger.info(f"Latest concurso is {latest_concurso}")

        # Collect all virada draws
        virada_draws = []

        # Check if the latest is a virada
        if self._is_virada(latest_raw):
            virada_draws.append(self.transform_draw(latest_raw))

        # Fetch all draws and filter for virada
        # Most requests will be served from cache
        for concurso in range(1, latest_concurso):
            try:
                raw_data = self.fetch_json(f"{self.base_url}/{concurso}")
                if self._is_virada(raw_data):
                    virada_draws.append(self.transform_draw(raw_data))
            except Exception as e:
                self.logger.warning(f"Could not fetch draw {concurso}: {e}")
                continue

        # Sort by concurso
        virada_draws.sort(key=lambda x: x["concurso"])

        self.save_json(virada_draws)

        self.logger.info(
            f"Mega-Sena da Virada data collection finished. "
            f"Found {len(virada_draws)} Virada draws."
        )


def main():
    """Entry point called by the orchestrator."""
    service = MegaSenaDaViradaService()
    service.run()
