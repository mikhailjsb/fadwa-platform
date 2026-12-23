"""Ciclo comercial Fase 2: migración 0157, panel Chillán, captura y decisiones."""
from __future__ import annotations

import base64
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from servicio import vision, vision_carta
from servicio.cafeteria.ciclo_comercial import PANEL_CHILLAN, CicloComercial
from servicio.cafeteria.inteligencia_mercado import InteligenciaMercado
from servicio.cafeteria.operacion import TransicionInvalida
from servicio.cafeteria.radar_comercial import RadarComercial
from servicio.cafeteria.tests.test_abastecimiento import (  # noqa: F401
    EMP, URL_SERVIDOR, actor, c, k, sucursal, url,
)
from servicio.cafeteria.tests.test_radar_comercial import _carta_fadwa, _fuente_aprobada

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not URL_SERVIDOR, reason="define DATABASE_URL_TEST (servidor PostgreSQL)"),
]


def test_migracion_0157_crea_tablas_ciclo(c, sucursal):  # noqa: F811
    for tabla in ("mi_decisiones_comerciales", "mi_decision_eventos", "mi_panel_chillan_semillas"):
        assert c.execute("SELECT to_regclass(%s)", (f"public.{tabla}",)).fetchone()[0] == tabla
    assert c.execute(
        "SELECT 1 FROM information_schema.columns WHERE table_name = 'mi_fuentes' AND column_name = 'canal_captura'"
    ).fetchone()


def test_siembra_panel_chillan_idempotente(c, sucursal):  # noqa: F811
    cc = CicloComercial(c)
    admin = actor(c, "u-admin")
    r1 = cc.sembrar_panel_chillan(admin, EMP)
    assert r1["creados"] == 9
    assert r1["ya_existian"] == 0
    assert r1["total_panel"] == len(PANEL_CHILLAN)
    r2 = cc.sembrar_panel_chillan(admin, EMP)
    assert r2["creados"] == 0
    assert r2["ya_existian"] == 9
    nombres = {
        r[0] for r in c.execute(
            "SELECT nombre FROM mi_panel_chillan_semillas WHERE empresa_id = %s", (EMP,)
        ).fetchall()
    }
    assert "Nativo Roasters" in nombres and "Bocaccio" in nombres
    estado = cc.panel_chillan_estado(admin, EMP)
    assert estado["total"] == 9 and estado["sembrado"] is True


def test_captura_texto_guarda_precios_y_historial(c, sucursal):  # noqa: F811
    cc = CicloComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    cc.sembrar_panel_chillan(admin, EMP)
    cid = c.execute(
        "SELECT competidor_id FROM mi_panel_chillan_semillas WHERE empresa_id = %s AND clave = 'nativo-roasters'",
        (EMP,),
    ).fetchone()[0]
    texto = "Latte grande $3.500\nCapuccino chico $2.800\nPromo Flat white $2.900 2x1"
    r = cc.captura_texto(ger, EMP, competidor_id=cid, texto=texto, canal="instagram")
    assert r["precios_guardados"] >= 2
    # Segunda captura con precio distinto: historial A→B.
    r2 = cc.captura_texto(ger, EMP, competidor_id=cid, texto="Latte grande $3.900", canal="instagram")
    assert r2["precios_guardados"] >= 1
    precios = [
        p[0] for p in c.execute(
            "SELECT precio_clp FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s "
            "AND lower(producto_nombre) LIKE '%%latte%%' ORDER BY observado_en, id",
            (EMP, cid),
        ).fetchall()
    ]
    assert 3500 in precios and 3900 in precios


def test_captura_imagen_vista_previa_y_vision_apagada(c, sucursal):  # noqa: F811
    cc = CicloComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    cc.sembrar_panel_chillan(admin, EMP)
    cid = c.execute(
        "SELECT competidor_id FROM mi_panel_chillan_semillas WHERE empresa_id = %s LIMIT 1", (EMP,)
    ).fetchone()[0]

    with pytest.raises(vision.VisionNoConfigurada) as exc:
        cc.captura_imagen(
            ger, EMP, competidor_id=cid, contenido=b"fake", tipo_mime="image/jpeg",
            entorno={"VISION_PROVEEDOR": "ninguno"}, confirmar=True,
        )
    msg = str(exc.value)
    assert "no está habilitada" in msg
    assert "GEMINI" not in msg and "API_KEY" not in msg and "MERCADO_" not in msg

    payload = {
        "items": [
            {"producto": "Latte", "tamano": "grande", "precio_clp": 3600, "tipo_precio": "regular", "nota": None},
            {"producto": "Muffin", "tamano": None, "precio_clp": 2200, "tipo_precio": "regular", "nota": None},
        ]
    }

    def fake_post(url, cabeceras, cuerpo):
        return {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(payload)}]}}]}

    proveedor = vision.ProveedorGemini("clave-test", post=fake_post)
    proveedor.espera_reintento = 0
    carta = vision_carta.ProveedorCarta(proveedor)
    previa = cc.captura_imagen(
        ger, EMP, competidor_id=cid, contenido=b"\xff\xd8\xff", tipo_mime="image/jpeg",
        solo_vista_previa=True, confirmar=False, proveedor=carta,
    )
    assert previa["guardado"] is False
    assert previa["items_con_precio"] == 2
    assert c.execute(
        "SELECT count(*) FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s",
        (EMP, cid),
    ).fetchone()[0] == 0

    guardado = cc.captura_imagen(
        ger, EMP, competidor_id=cid, contenido=b"\xff\xd8\xff", tipo_mime="image/jpeg",
        solo_vista_previa=False, confirmar=True, proveedor=carta,
    )
    assert guardado["precios_guardados"] == 2


def _socio_con_visitas(c, fid, suc, *, dias_atras: int, visitas: int = 2, opt_out: bool = False):
    sid = f"SOC-{uuid.uuid4().hex[:8]}"
    c.execute(
        "INSERT INTO fidelizacion_socios (empresa_id, id, identificador, nombre, nivel, saldo_puntos, opt_out_campanas, codigo_socio) "
        "VALUES (%s, %s, %s, %s, 'plata', 500, %s, %s)",
        (EMP, sid, f"socio-{sid}@test.cl", f"Socio {sid[-4:]}", opt_out, f"CF-{sid[-6:].upper()}"),
    )
    for i in range(visitas):
        cuenta = f"CU-{uuid.uuid4().hex[:6]}"
        cuando = datetime.now(timezone.utc) - timedelta(days=dias_atras + i)
        c.execute(
            "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, estado, total_clp, pagado_clp, "
            "abierta_por, liquidada_en, socio_fidelizacion_id, comensales) "
            "VALUES (%s, %s, %s, 'ordinaria', 'liquidada', 4500, 4500, 'u-caja', %s, %s, 2)",
            (EMP, suc, cuenta, cuando, sid),
        )
        c.execute(
            "INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, "
            "precio_unitario_clp, cantidad, creado_por) VALUES (%s, %s, %s, %s, %s, 1, 4500, 1, 'u-caja')",
            (EMP, f"L-{uuid.uuid4().hex[:6]}", suc, cuenta, fid),
        )
    return sid


def test_generar_cuatro_tipos_sin_duplicar_y_transiciones(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    cc = CicloComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")

    # Carta + POS + costo.
    pid = _carta_fadwa(c, sucursal, nombre="Flat white", precio=2800)  # bajo mercado
    cuenta = f"CU-{uuid.uuid4().hex[:6]}"
    c.execute(
        "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, estado, total_clp, pagado_clp, abierta_por, liquidada_en, comensales) "
        "VALUES (%s, %s, %s, 'ordinaria', 'liquidada', 8400, 8400, 'u-caja', now(), 2)",
        (EMP, sucursal, cuenta),
    )
    c.execute(
        "INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, "
        "precio_unitario_clp, cantidad, creado_por) VALUES (%s, %s, %s, %s, %s, 1, 2800, 3, 'u-caja')",
        (EMP, f"L-{uuid.uuid4().hex[:6]}", sucursal, cuenta, pid),
    )

    # Competidor con precio alto (Fadwa bajo mediana) + promo.
    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="Rival Valle")
    rec = mi.ejecutar_recoleccion(admin, EMP, fid, items=[
        {"referencia_externa": "1", "texto": "Flat white · $3800", "fecha_publicacion": "2026-12-20T10:00:00+00:00"},
        {"referencia_externa": "2", "texto": "Promo Flat white · $2500 2x1", "fecha_publicacion": "2026-12-21T10:00:00+00:00"},
    ])
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=rec["recoleccion_id"],
        observacion_id=rec["observaciones"][0], producto_nombre="Flat white", precio_clp=3800,
        tipo_precio="regular", confianza=0.9,
    )
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=rec["recoleccion_id"],
        observacion_id=rec["observaciones"][1] if len(rec["observaciones"]) > 1 else rec["observaciones"][0],
        producto_nombre="Flat white", precio_clp=2500, tipo_precio="promocional", confianza=0.85,
    )
    emp = radar.listar_emparejamientos(admin, EMP)
    match = [e for e in emp["emparejamientos"] if e["producto_id"] == pid]
    if match:
        radar.confirmar_emparejamiento(ger, EMP, match[0]["emparejamiento_id"], aprobar=True)

    # Salón: parámetros + visitas en franja.
    c.execute(
        "INSERT INTO salon_parametros (empresa_id, sucursal_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (EMP, sucursal),
    )
    if c.execute(
        "SELECT 1 FROM mesas WHERE empresa_id = %s AND sucursal_id = %s AND id = 'M1'",
        (EMP, sucursal),
    ).fetchone() is None:
        c.execute(
            "INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, asientos) "
            "VALUES (%s, %s, 'M1', 'Mesa 1', 4)",
            (EMP, sucursal),
        )
    # Visitas concentradas en una hora pico y otra valle (pocas).
    for h, n in ((10, 8), (15, 1)):
        for i in range(n):
            cu = f"CU-H{h}-{i}-{uuid.uuid4().hex[:4]}"
            cuando = datetime.now(timezone.utc).replace(hour=h, minute=0, second=0, microsecond=0) - timedelta(days=2)
            c.execute(
                "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, estado, total_clp, pagado_clp, "
                "abierta_por, liquidada_en, comensales, mesa_id) "
                "VALUES (%s, %s, %s, 'ordinaria', 'liquidada', %s, %s, 'u-caja', %s, 2, 'M1')",
                (EMP, sucursal, cu, 5000 if h == 10 else 2000, 5000 if h == 10 else 2000, cuando),
            )

    # Club: socios recuperables + uno con opt-out.
    _socio_con_visitas(c, pid, sucursal, dias_atras=20, visitas=3, opt_out=False)
    _socio_con_visitas(c, pid, sucursal, dias_atras=25, visitas=2, opt_out=False)
    _socio_con_visitas(c, pid, sucursal, dias_atras=20, visitas=3, opt_out=True)

    gen = cc.generar_decisiones(admin, EMP, sucursal)
    tipos = {d["tipo"] for d in gen["decisiones"]}
    assert "ajuste_precio" in tipos
    assert "combo_hora_valle" in tipos
    assert "reactivacion_club" in tipos
    assert "contraoferta_promo" in tipos

    # Regenerar no duplica abiertas.
    n_antes = c.execute(
        "SELECT count(*) FROM mi_decisiones_comerciales WHERE empresa_id = %s AND estado = 'propuesta'",
        (EMP,),
    ).fetchone()[0]
    gen2 = cc.generar_decisiones(admin, EMP, sucursal)
    n_despues = c.execute(
        "SELECT count(*) FROM mi_decisiones_comerciales WHERE empresa_id = %s AND estado = 'propuesta'",
        (EMP,),
    ).fetchone()[0]
    assert n_despues == n_antes
    assert gen2["creadas"] == 0

    # Reactivación respeta opt-out.
    reac = next(d for d in gen["decisiones"] if d["tipo"] == "reactivacion_club")
    aud = cc.audiencia(admin, EMP, reac["decision_id"])
    assert aud["total"] == 2
    assert all(s["nombre"] for s in aud["socios"])

    # Transiciones.
    ajuste = next(d for d in gen["decisiones"] if d["tipo"] == "ajuste_precio")
    did = ajuste["decision_id"]
    r = cc.cambiar_estado(admin, EMP, did, nuevo_estado="aprobada")
    assert r["estado"] == "aprobada" and r["baseline"]
    with pytest.raises(TransicionInvalida):
        cc.cambiar_estado(admin, EMP, did, nuevo_estado="medida")
    cc.cambiar_estado(admin, EMP, did, nuevo_estado="en_ejecucion")
    med = cc.medir(admin, EMP, did)
    assert med["estado"] == "medida" and med["resultado_real"]

    # Descarte inválido sin motivo.
    otra = next(d for d in gen["decisiones"] if d["tipo"] == "combo_hora_valle" and d["estado"] == "propuesta")
    with pytest.raises(TransicionInvalida):
        cc.cambiar_estado(admin, EMP, otra["decision_id"], nuevo_estado="descartada", motivo="")
    cc.cambiar_estado(admin, EMP, otra["decision_id"], nuevo_estado="descartada", motivo="No aplica esta semana")

    lista = cc.listar_decisiones(admin, EMP, sucursal_id=sucursal)
    assert "impacto_estimado_mensual_clp" in lista["kpis"]
    assert "socios_recuperables_count" in lista["kpis"]
    assert lista["kpis"]["cobertura_panel_chillan"]["total_competidores_activos"] >= 0


def test_ajuste_sin_pos_no_inventa_impacto(c, sucursal):  # noqa: F811
    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    cc = CicloComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    pid = _carta_fadwa(c, sucursal, nombre="Americano ciclo", precio=2000)
    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="Mercado Americano")
    rec = mi.ejecutar_recoleccion(admin, EMP, fid, items=[
        {"referencia_externa": "a", "texto": "Americano · $3000", "fecha_publicacion": "2026-12-20T10:00:00+00:00"},
    ])
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=rec["recoleccion_id"],
        observacion_id=rec["observaciones"][0], producto_nombre="Americano", precio_clp=3000,
        tipo_precio="regular", confianza=0.9,
    )
    emp = radar.listar_emparejamientos(admin, EMP)
    match = [e for e in emp["emparejamientos"] if e["producto_id"] == pid]
    if match:
        radar.confirmar_emparejamiento(ger, EMP, match[0]["emparejamiento_id"], aprobar=True)
    gen = cc.generar_decisiones(admin, EMP, sucursal)
    ajustes = [d for d in gen["decisiones"] if d["tipo"] == "ajuste_precio" and d["producto_id"] == pid]
    assert ajustes
    assert ajustes[0]["impacto_mensual_estimado_clp"] is None
    assert ajustes[0]["base_calculo"] == "estimado_sin_pos"
    assert ajustes[0]["requiere_datos_pos"] is True
