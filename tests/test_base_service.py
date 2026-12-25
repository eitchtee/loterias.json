import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "services"))
from base import BaseService


class DummyService(BaseService):
    REQUEST_DELAY = 0
    RECHECK = 1

    @property
    def name(self) -> str:
        return "dummy"

    @property
    def base_url(self) -> str:
        return "https://example.com"


def raw(numero, dezenas=("01", "02"), proximo=None):
    return {
        "numero": numero,
        "dataApuracao": "01/01/2026",
        "listaDezenas": list(dezenas),
        "dataProximoConcurso": proximo,
    }


def saved(numero, dezenas=("01", "02")):
    return {"concurso": numero, "data": "01/01/2026", "resultado": list(dezenas)}


class BaseServiceRunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.service = DummyService()
        self.service.logger = MagicMock()
        self.service.data_dir = Path(tmp.name)

    def run_service(self, latest, stored=(), responses=None):
        """Run with fake API responses and return the requested draws."""
        self.service.save_json(list(stored))
        requested = []

        def fetch_json(url=None):
            if url is None:
                return latest
            numero = int(url.rsplit("/", 1)[1])
            requested.append(numero)
            response = (responses or {}).get(numero, raw(numero))
            if isinstance(response, Exception):
                raise response
            return response

        self.service.fetch_json = fetch_json
        try:
            self.service.run()
        finally:
            self.requested = requested
            path = self.service.data_dir / "dummy.json"
            self.result = json.loads(path.read_text(encoding="utf-8"))

    def test_fetches_only_missing_and_recent_draws(self):
        self.run_service(raw(6), [saved(n) for n in (1, 3, 4, 5)])
        self.assertEqual(self.requested, [2, 5])
        self.assertEqual([d["concurso"] for d in self.result], [1, 2, 3, 4, 5, 6])

    def test_failure_keeps_saved_draws_saves_the_rest_and_raises(self):
        with self.assertRaisesRegex(RuntimeError, "draw 3: blocked"):
            self.run_service(
                raw(5),
                [saved(1), saved(2), saved(4)],
                {3: OSError("blocked"), 4: OSError("blocked")},
            )
        self.assertEqual([d["concurso"] for d in self.result], [1, 2, 4, 5])

    def test_rejects_wrong_or_incomplete_draws(self):
        for response in (raw(9), raw(2, ()), raw(2, ("01",))):
            with self.subTest(response), self.assertRaises(RuntimeError):
                self.run_service(raw(3), [saved(1)], {2: response})
            self.assertEqual([d["concurso"] for d in self.result], [1, 3])

    def test_updates_recent_draw_corrected_by_the_api(self):
        self.run_service(raw(3), [saved(1), saved(2)], {2: raw(2, ("05", "06"))})
        self.assertEqual(self.result[1]["resultado"], ["05", "06"])

    def test_skips_unavailable_draws(self):
        self.service.unavailable = frozenset([2])
        self.run_service(raw(3), [saved(1)])
        self.assertEqual(self.requested, [])

    def test_raises_when_api_stops_updating(self):
        def date(days):
            return (datetime.now() + timedelta(days=days)).strftime("%d/%m/%Y")

        self.run_service(raw(1, proximo=date(-1)))
        with self.assertRaisesRegex(RuntimeError, "stale"):
            self.run_service(raw(1, proximo=date(-5)))


if __name__ == "__main__":
    unittest.main()
