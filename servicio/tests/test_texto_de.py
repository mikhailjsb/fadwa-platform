"""Los cuerpos libres (`dict`) no pueden romper el servidor con un tipo equivocado (hallazgo del fuzz: motivo numérico → 500)."""
import unittest

from fastapi import HTTPException

from servicio.rutas import comun


class TextoDeTest(unittest.TestCase):
    def test_devuelve_el_texto_o_el_valor_por_defecto(self):
        self.assertEqual(comun.texto_de({"motivo": "merma"}, "motivo"), "merma")
        self.assertEqual(comun.texto_de({}, "motivo"), "")
        self.assertEqual(comun.texto_de({"motivo": None}, "motivo", "x"), "x")

    def test_un_tipo_equivocado_responde_422(self):
        for malo in (1, 1.5, True, [], {}, ["a"]):
            with self.assertRaises(HTTPException) as e:
                comun.texto_de({"motivo": malo}, "motivo")
            self.assertEqual(e.exception.status_code, 422)
        with self.assertRaises(HTTPException) as e:
            comun.texto_de([1], "motivo")
        self.assertEqual(e.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
