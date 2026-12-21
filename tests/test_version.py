"""La versión vive en un solo archivo (`VERSION`) y todo lo que la muestra debe coincidir. Sin base de datos."""
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
V = (RAIZ / "VERSION").read_text(encoding="utf-8").strip()


class VersionTest(unittest.TestCase):
    def test_es_semver(self):
        self.assertRegex(V, r"^\d+\.\d+\.\d+$")

    def test_la_api_la_declara_y_la_expone(self):
        from servicio.version import VERSION
        from servicio.aplicacion import crear_app
        self.assertEqual(VERSION, V)
        # /version no pide sesión ni base de datos: solo la versión (sin commit, sin rutas internas)
        from fastapi.testclient import TestClient
        self.assertEqual(TestClient(crear_app()).get("/version").json(), {"version": V})

    def test_el_frontend_coincide(self):
        self.assertEqual(json.loads((RAIZ / "frontend" / "package.json").read_text(encoding="utf-8"))["version"], V)

    def test_el_readme_muestra_la_misma_version(self):
        readme = (RAIZ / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"versi%C3%B3n-{V}%20pre--release", readme)
        self.assertIn(f"`v{V}`", readme)

    def test_el_changelog_tiene_su_seccion_fechada(self):
        self.assertRegex((RAIZ / "CHANGELOG.md").read_text(encoding="utf-8"), rf"(?m)^## \[{re.escape(V)}\] - \d{{4}}-\d{{2}}-\d{{2}}$")

    def test_el_contrato_publico_se_versiona_aparte(self):
        yaml = (RAIZ / "contracts" / "public-api.yaml").read_text(encoding="utf-8")
        self.assertRegex(yaml, r"(?m)^  version: \d+\.\d+\.\d+")


if __name__ == "__main__":
    unittest.main()
