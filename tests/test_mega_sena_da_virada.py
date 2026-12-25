import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SERVICES = Path(__file__).resolve().parents[1] / "src" / "services"
sys.path.insert(0, str(SERVICES))
spec = importlib.util.spec_from_file_location(
    "mega_sena_da_virada", SERVICES / "mega-sena-da-virada.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class MegaSenaDaViradaTests(unittest.TestCase):
    def test_keeps_only_virada_draws(self):
        draws = [
            {"concurso": 931, "data": "31/12/2007"},
            {"concurso": 1035, "data": "31/12/2008"},
            {"concurso": 2955, "data": "01/01/2026"},
            {"concurso": 3010, "data": "24/05/2026"},
        ]
        service = module.MegaSenaDaViradaService()
        with tempfile.TemporaryDirectory() as tmp:
            service.data_dir = Path(tmp)
            service.save_json(draws, "mega-sena.json")
            service.run()
            path = service.data_dir / "mega-sena-da-virada.json"
            result = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual([d["concurso"] for d in result], [1035, 2955])


if __name__ == "__main__":
    unittest.main()
