"""Cierre de caja estructurado: ítems configurables, voucher validado, correcciones con historial, evidencia sin tocar, propinas por turno,
plantillas de impresión. Datos sintéticos, PostgreSQL real."""
from __future__ import annotations

import hashlib

import pytest

from servicio.cafeteria.caja import DatoInvalido
from servicio.cafeteria.cierre_estructurado import CierreEstructurado
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.tests.test_caja import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, cobrar, cuenta_con, k, sucursal, url,
)
from servicio.core.permisos import Denegado

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)")]

JPG = b"\xff\xd8\xff\xe0" + b"voucher-getnet-tal-como-llego" * 20


@pytest.fixture
def n(c):  # noqa: F811
    return CierreEstructurado(c)


def turno_con_ventas(n, c, sucursal):  # noqa: F811
    """Turno abierto con $20.000 en efectivo y $12.000 con tarjeta (2 operaciones)."""
    caja = actor(c, "u-caja")
    turno = n.abrir_turno(caja, EMP, sucursal, 50000, clave=k())["turno_id"]
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "cafe", "cantidad": 5}], mesa="M1"), "efectivo", 20000)
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "sandwich", "cantidad": 1}], mesa="M2"), "tarjeta", 6000)
    cobrar(n, c, cuenta_con(n, c, sucursal, [{"producto_id": "sandwich", "cantidad": 1}], mesa="M1"), "tarjeta", 6000)
    return turno


def test_el_cierre_se_arma_solo_con_lo_que_el_sistema_ya_sabe(n, c, sucursal):  # noqa: F811
    turno = turno_con_ventas(n, c, sucursal)
    e = n.estado(actor(c, "u-caja"), EMP, turno)
    assert e["efectivo"]["fondo_inicial_clp"] == 50000 and e["efectivo"]["ventas_efectivo_clp"] == 20000 and e["efectivo"]["esperado_clp"] == 70000
    assert e["tarjeta"]["sistema_clp"] == 12000 and e["tarjeta"]["sistema_cantidad"] == 2
    assert e["total_ventas_sistema_clp"] == 32000
    nombres = [x["nombre"] for x in e["tarjeta"]["voucher"]["componentes"]]
    assert nombres == ["Crédito", "Débito", "Prepago"], "los ítems de fábrica aparecen sin que nadie los cree"
    assert [v["codigo"] for v in e["validaciones"]] == ["voucher_falta"], "con tarjeta cobrada y sin voucher, avisa que falta"


def test_el_voucher_se_valida_contra_si_mismo_y_contra_el_sistema(n, c, sucursal):  # noqa: F811
    turno = turno_con_ventas(n, c, sucursal)
    caja = actor(c, "u-caja")
    n.registrar_partidas(caja, EMP, turno, [
        {"concepto_id": "tarjeta_credito", "monto_clp": 4000, "cantidad": 1}, {"concepto_id": "tarjeta_debito", "monto_clp": 8000, "cantidad": 1},
        {"concepto_id": "tarjeta_prepago", "monto_clp": 0, "cantidad": 0}, {"concepto_id": "tarjeta_total_voucher", "monto_clp": 12000, "cantidad": 2}],
        origen="voucher")
    v = {x["codigo"]: x for x in n.estado(caja, EMP, turno)["validaciones"]}
    assert v["voucher_suma"]["nivel"] == "ok" and v["voucher_vs_sistema"]["nivel"] == "ok" and "voucher_cantidad" not in v
    # El caso real de la foto: las partes no suman el total del voucher (20 pesos).
    n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "tarjeta_total_voucher", "monto_clp": 12020, "cantidad": 2}], nota="se leyó el total del voucher")
    v = {x["codigo"]: x for x in n.estado(caja, EMP, turno)["validaciones"]}
    assert v["voucher_suma"]["nivel"] == "error" and "$20" in v["voucher_suma"]["texto"]
    assert v["voucher_vs_sistema"]["nivel"] == "error" and "$12.020" in v["voucher_vs_sistema"]["texto"]
    # Si el total del voucher incluye las propinas, el sistema lo sugiere.
    n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "tarjeta_total_voucher", "monto_clp": 12900}, {"concepto_id": "propina_tarjeta", "monto_clp": 900, "cantidad": 1}],
                         nota="total con propinas")
    v = {x["codigo"]: x for x in n.estado(caja, EMP, turno)["validaciones"]}
    assert "propinas" in v["voucher_vs_sistema"]["texto"]
    # Cantidad distinta de operaciones: aviso.
    n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "tarjeta_total_voucher", "monto_clp": 12000, "cantidad": 3}], nota="se corrige el total")
    n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "propina_tarjeta", "monto_clp": 0, "cantidad": 0}], nota="sin propinas con tarjeta")
    assert {x["codigo"]: x["nivel"] for x in n.estado(caja, EMP, turno)["validaciones"]}["voucher_cantidad"] == "aviso"


def test_corregir_exige_motivo_y_deja_historial_sin_pisar_nada(n, c, sucursal):  # noqa: F811
    turno = turno_con_ventas(n, c, sucursal)
    caja = actor(c, "u-caja")
    n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 1500}])
    with pytest.raises(DatoInvalido, match="motivo"):
        n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 1800}])
    r = n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 1800}], nota="se contó de nuevo")
    assert r["partidas"][0]["corregida"] is True
    assert n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 1800}])["partidas"][0]["sin_cambio"] is True
    e = n.estado(caja, EMP, turno)
    assert e["propinas"]["efectivo_clp"] == 1800 and e["correcciones"] == 1
    assert c.execute("SELECT count(*) FROM caja_cierre_partidas WHERE turno_id = %s AND concepto_id = 'propina_efectivo'", (turno,)).fetchone()[0] == 2, \
        "las dos versiones siguen guardadas"
    with pytest.raises(Exception, match="solo inserción|solo se inserta|no se"):
        c.execute("UPDATE caja_cierre_partidas SET monto_clp = 1 WHERE turno_id = %s", (turno,))
    assert c.execute("SELECT count(*) FROM auditoria_operaciones WHERE accion IN ('anotar_partida_cierre', 'corregir_partida_cierre') AND entidad_id IN "
                     "(SELECT id FROM caja_cierre_partidas WHERE turno_id = %s)", (turno,)).fetchone()[0] == 2
    for malo in ({"concepto_id": "no_existe", "monto_clp": 1}, {"concepto_id": "propina_efectivo", "monto_clp": -5}, {"concepto_id": "propina_efectivo", "monto_clp": 1, "cantidad": 2},
                 {"concepto_id": "propina_efectivo", "monto_clp": True}):
        with pytest.raises(DatoInvalido):
            n.registrar_partidas(caja, EMP, turno, [malo], nota="intento inválido")
    with pytest.raises(DatoInvalido, match="dos veces"):
        n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 1}, {"concepto_id": "propina_efectivo", "monto_clp": 2}], nota="repetido")


def test_quien_puede_anotar_y_corregir_el_cierre(n, c, sucursal):  # noqa: F811
    turno = turno_con_ventas(n, c, sucursal)
    with pytest.raises(Denegado):   # otra cajera no edita el turno ajeno
        n.registrar_partidas(actor(c, "u-caja2"), EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 1}])
    with pytest.raises(Denegado):   # producción no opera la caja
        n.estado(actor(c, "u-prod"), EMP, turno)
    n.cerrar_turno(actor(c, "u-caja"), EMP, turno, {"10000": 7}, justificacion=None, clave=k())
    with pytest.raises(Denegado, match="Administración"):   # cerrado: la cajera ya no corrige
        n.registrar_partidas(actor(c, "u-caja"), EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 1}])
    n.registrar_partidas(actor(c, "u-admin"), EMP, turno, [{"concepto_id": "propina_efectivo", "monto_clp": 900}])   # Administración sí
    assert n.estado(actor(c, "u-audit"), EMP, turno)["propinas"]["efectivo_clp"] == 900


def test_la_evidencia_del_voucher_se_guarda_tal_cual_y_no_se_modifica(n, c, sucursal):  # noqa: F811
    turno = turno_con_ventas(n, c, sucursal)
    caja = actor(c, "u-caja")
    r = n.subir_evidencia(caja, EMP, turno, "voucher_resumen", "cierre-23-12.jpg", "image/jpeg", JPG, "sin censurar")
    assert r["sha256"] == hashlib.sha256(JPG).hexdigest() and r["tamano"] == len(JPG)
    e = n.evidencia(actor(c, "u-audit"), EMP, turno, r["evidencia_id"])
    assert e["contenido"] == JPG and e["mime"] == "image/jpeg", "los bytes salen idénticos a los que entraron"
    assert n.estado(caja, EMP, turno)["evidencias"][0]["sha256"] == r["sha256"]
    with pytest.raises(Exception):
        c.execute("UPDATE caja_evidencias SET contenido = %s WHERE turno_id = %s", (b"x", turno))
    for args in (("voucher_resumen", "a.exe", "application/x-msdownload", JPG), ("voucher_resumen", "a.jpg", "image/jpeg", b"no es una imagen"),
                 ("voucher_resumen", "a.jpg", "image/jpeg", b""), ("otra_cosa", "a.jpg", "image/jpeg", JPG),
                 ("voucher_resumen", "a.jpg", "image/jpeg", JPG + b"0" * (10 * 1024 * 1024))):
        with pytest.raises(DatoInvalido):
            n.subir_evidencia(caja, EMP, turno, args[0], args[1], args[2], args[3])
    assert c.execute("SELECT count(*) FROM auditoria_operaciones WHERE accion = 'ver_evidencia_cierre'").fetchone()[0] >= 1, "quién la vio queda anotado"


def test_las_propinas_se_cuentan_por_turno_y_se_reparten_en_el_mes_entre_quienes_trabajaron(n, c, sucursal):  # noqa: F811
    caja = actor(c, "u-caja")
    t1 = n.abrir_turno(caja, EMP, sucursal, 0, clave=k())["turno_id"]
    n.registrar_partidas(caja, EMP, t1, [{"concepto_id": "propina_tarjeta", "monto_clp": 9194, "cantidad": 7}, {"concepto_id": "propina_efectivo", "monto_clp": 1000}])
    n.definir_personas(caja, EMP, t1, ["u-caja", "u-caja2"])
    n.cerrar_turno(caja, EMP, t1, {}, clave=k()) if False else None
    mes = n.estado(caja, EMP, t1)["turno"]["fecha_negocio"][:7]
    r = n.propinas_mes(actor(c, "u-admin"), EMP, sucursal, mes)
    assert r["total_clp"] == 10194 and r["sin_asignar_clp"] == 0
    partes = {p["nombre"]: p["total_clp"] for p in r["personas"]}
    assert sorted(partes.values()) == [5097, 5097] and sum(partes.values()) == 10194, "10.194 entre 2 = 5.097 cada una"
    # Resto de pesos: con 3 personas, 10.194 = 3.398 × 3 exacto; con 2 personas y un monto impar sobra 1 y va a la primera.
    n.registrar_partidas(caja, EMP, t1, [{"concepto_id": "propina_efectivo", "monto_clp": 1001}], nota="se contó de nuevo")
    r = n.propinas_mes(actor(c, "u-admin"), EMP, sucursal, mes)
    assert sorted(p["total_clp"] for p in r["personas"]) == [5097, 5098] and r["total_clp"] == 10195, "la suma cuadra exacta, sin perder pesos"
    # Sin personas asignadas: queda a la vista, no se reparte.
    n.definir_personas(caja, EMP, t1, [])
    r = n.propinas_mes(actor(c, "u-admin"), EMP, sucursal, mes)
    assert r["sin_asignar_clp"] == 10195 and r["personas"] == []
    assert "propinas_sin_personas" in [x["codigo"] for x in n.estado(caja, EMP, t1)["validaciones"]]
    with pytest.raises(DatoInvalido):
        n.propinas_mes(actor(c, "u-admin"), EMP, sucursal, "2026-13")
    with pytest.raises(DatoInvalido):
        n.definir_personas(caja, EMP, t1, ["u-caja", "u-caja"])
    with pytest.raises(DatoInvalido):
        n.definir_personas(caja, EMP, t1, ["no-existe"])


def test_el_mantenedor_de_items_es_de_quien_configura_y_respeta_los_de_fabrica(n, c, sucursal):  # noqa: F811
    ger, caja = actor(c, "u-ger"), actor(c, "u-caja")
    base = {x["concepto_id"]: x for x in n.conceptos(caja, EMP, sucursal)}
    assert "fundacion" in base and base["fundacion"]["naturaleza"] == "venta_tercero" and base["propina_efectivo"]["naturaleza"] == "propina"
    with pytest.raises(Denegado):
        n.definir_concepto(caja, EMP, "fundacion", "La Fundación")      # la cajera no configura
    with pytest.raises(Denegado):
        n.definir_concepto(actor(c, "u-audit"), EMP, "fundacion", "La Fundación")
    r = n.definir_concepto(ger, EMP, "fundacion", "Corporación Fundación", orden=5)
    assert r["nombre"] == "Corporación Fundación" and r["rol"] == "fundacion" and r["base"] is True
    with pytest.raises(DatoInvalido, match="de fábrica"):
        n.definir_concepto(ger, EMP, "fundacion", "x", naturaleza="propina")
    nuevo = n.definir_concepto(ger, EMP, "tarjeta_mercadopago", "Mercado Pago", grupo="tarjeta", naturaleza="informativo", rol="componente_tarjeta", con_cantidad=True, orden=35)
    assert nuevo["base"] is False
    assert "Mercado Pago" in [x["nombre"] for x in n.estado(caja, EMP, turno_con_ventas(n, c, sucursal))["tarjeta"]["voucher"]["componentes"]], \
        "un ítem nuevo con rol de componente entra en las validaciones del voucher"
    n.definir_concepto(ger, EMP, "tarjeta_prepago", "Prepago", activo=False)
    assert "tarjeta_prepago" not in [x["concepto_id"] for x in n.conceptos(caja, EMP, sucursal)]
    assert "tarjeta_prepago" in [x["concepto_id"] for x in n.conceptos(caja, EMP, sucursal, incluir_inactivos=True)]
    for malo in ("Mayúsculas", "a", "x" * 41, "con espacio"):
        with pytest.raises(DatoInvalido):
            n.definir_concepto(ger, EMP, malo, "Algo")
    with pytest.raises(DatoInvalido):
        n.definir_concepto(ger, EMP, "otro_item", "Algo", grupo="inventado")


def test_la_plantilla_de_impresion_se_configura_y_valida(n, c, sucursal):  # noqa: F811
    ger, caja = actor(c, "u-ger"), actor(c, "u-caja")
    p = n.plantilla(caja, EMP, "cierre", sucursal)
    assert p["papel"] == "termico80" and p["copias"] == 1 and all(p["secciones"].values())
    with pytest.raises(Denegado):
        n.definir_plantilla(caja, EMP, "cierre", {"papel": "a4"})
    r = n.definir_plantilla(ger, EMP, "cierre", {"papel": "termico58", "copias": 2, "encabezado": ["Cafetería Fadwa", "Herencia SpA", "Chillán"],
                                                 "secciones": {"validaciones": False}, "etiquetas": {"efectivo.contado": "Conteo del cajón"}})
    assert (r["papel"], r["copias"], r["encabezado"], r["secciones"]["validaciones"], r["secciones"]["efectivo"]) == ("termico58", 2, ["Cafetería Fadwa", "Herencia SpA", "Chillán"], False, True)
    assert n.plantilla(caja, EMP, "cierre", sucursal)["etiquetas"] == {"efectivo.contado": "Conteo del cajón"}
    assert n.plantilla(caja, EMP, "corte_x", sucursal)["papel"] == "termico80", "cada documento tiene su configuración"
    for malo in ({"papel": "carta"}, {"copias": 0}, {"copias": 9}, {"encabezado": ["x"] * 7}, {"pie": ["y" * 81]}, {"secciones": {"inventada": True}},
                 {"secciones": {"efectivo": "si"}}, {"etiquetas": {"Mal Clave": "x"}}, {"etiquetas": {"ok": ""}}, {"otro": 1}):
        with pytest.raises(DatoInvalido):
            n.definir_plantilla(ger, EMP, "cierre", malo)
    with pytest.raises(DatoInvalido):
        n.plantilla(caja, EMP, "inventado", sucursal)


def test_la_planilla_en_papel_sale_calculada_del_sistema(n, c, sucursal):  # noqa: F811
    turno = turno_con_ventas(n, c, sucursal)
    caja = actor(c, "u-caja")
    n.registrar_partidas(caja, EMP, turno, [{"concepto_id": "tarjeta_total_voucher", "monto_clp": 12000, "cantidad": 2}, {"concepto_id": "fundacion", "monto_clp": 3000}], origen="voucher")
    n.cerrar_turno(caja, EMP, turno, {"20000": 3, "10000": 1}, declarado={"tarjeta": 12000}, retiro_al_cierre={"monto_clp": 50000, "custodio_receptor": "Enrique"}, clave=k())
    p = n.estado(actor(c, "u-admin"), EMP, turno)["planilla"]
    assert (p["inicio_caja_conteo_clp"], p["efectivo_clp"], p["getnet_clp"], p["fundacion_clp"], p["deposito_clp"]) == (70000, 20000, 12000, 3000, 50000)
    assert p["venta_segun_caja_clp"] == 20000 + 12000 + 0 + 3000 == 35000, "efectivo + Getnet + transferencia + Fundación (lo que da la planilla restando el conteo)"
    assert p["total_clp"] == 35000 + 70000
    e = n.estado(actor(c, "u-admin"), EMP, turno)["efectivo"]
    assert (e["esperado_clp"], e["contado_clp"], e["diferencia_clp"], e["retiro_al_cierre_clp"], e["queda_para_manana_clp"]) == (70000, 70000, 0, 50000, 20000)
