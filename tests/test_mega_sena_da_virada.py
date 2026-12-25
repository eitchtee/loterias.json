import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock

SERVICES = Path(__file__).resolve().parents[1] / "src" / "services"
sys.path.insert(0, str(SERVICES))
spec = importlib.util.spec_from_file_location(
    "mega_sena_da_virada", SERVICES / "mega-sena-da-virada.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def draw(numero, data, indicador):
    return {
        "numero": numero,
        "dataApuracao": data,
        "indicadorConcursoEspecial": indicador,
        "listaDezenas": ["01"],
    }


class MegaSenaDaViradaTests(unittest.TestCase):
    def setUp(self):
        self.service = object.__new__(module.MegaSenaDaViradaService)
        self.service.logger = MagicMock()
        self.service.session = MagicMock()

    def test_is_virada(self):
        for args, expected in [
            ((931, "31/12/2007", 1), False),
            ((1035, "31/12/2008", 1), True),
            ((2810, "31/12/2024", 2), True),
            ((2955, "01/01/2026", 2), True),
            ((3010, "24/05/2026", 2), False),
            ((3099, "15/12/2026", 1), False),
        ]:
            with self.subTest(args):
                self.assertIs(self.service._is_virada(draw(*args)), expected)

    def test_latest_draw_bypasses_cache(self):
        cache_ctx = self.service.session.cache_disabled.return_value

        def fetch_json():
            cache_ctx.__enter__.assert_called_once_with()
            cache_ctx.__exit__.assert_not_called()
            return draw(1, "31/12/2026", 2)

        self.service.fetch_json = fetch_json
        self.service.save_json = MagicMock()

        self.service.run()

        cache_ctx.__exit__.assert_called_once()
        self.assertEqual(self.service.save_json.call_args.args[0][0]["concurso"], 1)


if __name__ == "__main__":
    unittest.main()
