"""El contrato OpenAPI es parte del producto: está completo, es coherente y no se desincroniza del código."""
import importlib.util
import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from servicio.aplicacion import crear_app
from servicio.rutas import comun

RAIZ = Path(__file__).resolve().parents[2]
METODOS = {"get", "post", "put", "patch", "delete"}


def _exportador():
    spec = importlib.util.spec_from_file_location("exportar_openapi", RAIZ / "scripts" / "exportar_openapi.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class ContratoApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = crear_app()
        cls.esquema = cls.app.openapi()
        cls.operaciones = [(r, m, o) for r, ms in cls.esquema["paths"].items() for m, o in ms.items() if m in METODOS]

    def test_es_openapi_3_1_con_seguridad_declarada(self):
        self.assertTrue(self.esquema["openapi"].startswith("3.1"))
        self.assertEqual(self.esquema["components"]["securitySchemes"]["cookieSesion"]["in"], "cookie")
        self.assertIn("Idempotency-Key", self.esquema["info"]["description"])

    def test_toda_operacion_tiene_dominio_y_resumen(self):
        for ruta, metodo, op in self.operaciones:
            self.assertEqual(len(op.get("tags", [])), 1, f"{metodo} {ruta} sin dominio")
            self.assertNotEqual(op["tags"][0], "Otros", f"{metodo} {ruta} no tiene dominio asignado en contrato_api.DOMINIOS")
            self.assertTrue(op.get("summary"), f"{metodo} {ruta} sin resumen")
            self.assertIn("security", op, f"{metodo} {ruta} no declara si exige sesión")

    def test_las_rutas_sin_autenticacion_son_pocas_y_conocidas(self):
        abiertas = {r for r, m, o in self.operaciones if not o["security"]}
        for esperada in ("/salud", "/readiness", "/version", "/sesion", "/publico/club/mis-puntos"):
            self.assertIn(esperada, abiertas)
        # Una ruta de negocio nunca debe quedar abierta por descuido.
        for ruta in abiertas:
            self.assertFalse(ruta.startswith(("/cafeteria/caja", "/cafeteria/custodia", "/cafeteria/cierre", "/accesos", "/cuenta")), ruta)
        self.assertLessEqual(len(abiertas), 20, "se abrieron rutas nuevas sin autenticación: revisa que sea intencional")

    def test_cada_mecanismo_de_autenticacion_esta_en_su_ruta(self):
        seg = {(m.upper(), r): o["security"] for r, m, o in self.operaciones}
        self.assertEqual(seg[("GET", "/api/v1/public/catalog")], [{"bearerServicio": []}])
        self.assertEqual(seg[("POST", "/api/v1/public/webhooks/pasarelas/{proveedor}")], [{"firmaHmacPasarelas": []}])
        self.assertEqual(seg[("POST", "/integraciones/webhooks/getnet")], [{"firmaHmacGetnet": []}])
        self.assertEqual(seg[("GET", "/cafeteria/custodia")], [{"cookieSesion": []}])

    def test_el_contrato_versionado_esta_al_dia(self):
        texto, referencia = _exportador().generar()
        actual = json.loads((RAIZ / "docs/api/openapi.json").read_text(encoding="utf-8"))
        self.assertEqual(actual, json.loads(texto),
                         "docs/api/openapi.json está desactualizado: ejecuta scripts/exportar_openapi.py")
        self.assertEqual((RAIZ / "docs/api/REFERENCIA.md").read_text(encoding="utf-8").replace("\r\n", "\n"), referencia,
                         "docs/api/REFERENCIA.md está desactualizado: ejecuta scripts/exportar_openapi.py")

    def test_los_textos_a_mano_apuntan_a_operaciones_que_existen(self):
        from servicio.contrato_api import TEXTOS
        existentes = {(m.upper(), r) for r, m, _ in self.operaciones}
        for clave in TEXTOS:
            self.assertIn(clave, existentes, f"contrato_api.TEXTOS describe {clave}, que ya no existe")

    def test_la_vista_del_contrato_exige_sesion(self):
        app = crear_app()
        app.dependency_overrides[comun.conexion] = lambda: None  # la sesión se rechaza antes de tocar la base
        self.assertEqual(TestClient(app).get("/contrato/openapi.json").status_code, 401)

    def test_no_se_expone_en_la_documentacion_publica(self):
        self.assertNotIn("/contrato/openapi.json", self.esquema["paths"])


if __name__ == "__main__":
    unittest.main()
