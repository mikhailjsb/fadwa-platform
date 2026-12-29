"""Las sesiones vencidas o revocadas hace más de 30 días se purgan; las vigentes y las recientes no se tocan."""
import unittest

import psycopg

from servicio import seguridad
from servicio.tests.base_desechable import URL_SERVIDOR, BaseDesechable


@unittest.skipUnless(URL_SERVIDOR, "define DATABASE_URL_TEST")
class PurgaSesionesTest(BaseDesechable, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from servicio.migracion import aplicar_migraciones
        aplicar_migraciones(cls.crear_base("purga"))

    @classmethod
    def tearDownClass(cls):
        cls.soltar_base()

    def test_purga_solo_lo_viejo(self):
        with psycopg.connect(self.url) as c:
            c.execute("INSERT INTO empresas (id, rut, razon_social) VALUES ('E1', '76000009-9', 'E') ON CONFLICT DO NOTHING")
            c.execute("INSERT INTO usuarios (id, empresa_id, nombre, rol, clave_hash) VALUES ('u1', 'E1', 'u1', 'caja', 'x')")
            for sid, expira, revoca in (("vieja", "now() - interval '40 days'", None), ("revocada", "now() + interval '1 day'", "now() - interval '40 days'"),
                                        ("reciente", "now() - interval '2 days'", None), ("vigente", "now() + interval '5 hours'", None)):
                c.execute(f"INSERT INTO sesiones (id, usuario_id, empresa_id, expira_en, revocada_en) VALUES (%s, 'u1', 'E1', {expira}, {revoca or 'NULL'})", (sid,))
            borradas = seguridad.purgar_sesiones_viejas(c)
            quedan = {f[0] for f in c.execute("SELECT id FROM sesiones").fetchall()}
        self.assertEqual(borradas, 2)
        self.assertEqual(quedan, {"reciente", "vigente"})


if __name__ == "__main__":
    unittest.main()
