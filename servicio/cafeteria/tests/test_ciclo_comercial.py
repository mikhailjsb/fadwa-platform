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
    n_panel = len(PANEL_CHILLAN)
    r1 = cc.sembrar_panel_chillan(admin, EMP)
    assert r1["creados"] == n_panel
    assert r1["ya_existian"] == 0
    assert r1["total_panel"] == n_panel
    r2 = cc.sembrar_panel_chillan(admin, EMP)
    assert r2["creados"] == 0
    assert r2["ya_existian"] == n_panel
    nombres = {
        r[0] for r in c.execute(
            "SELECT nombre FROM mi_panel_chillan_semillas WHERE empresa_id = %s", (EMP,)
        ).fetchall()
    }
    assert "Nativo Roasters" in nombres and "Bocaccio" in nombres
    estado = cc.panel_chillan_estado(admin, EMP)
    assert estado["total"] == n_panel and estado["sembrado"] is True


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
    # Clave fija distinta de nativo-roasters: independiente del orden de tests y de LIMIT sin ORDER BY.
    cid = c.execute(
        "SELECT competidor_id FROM mi_panel_chillan_semillas "
        "WHERE empresa_id = %s AND clave = 'farol-cafeteria'",
        (EMP,),
    ).fetchone()[0]
    jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 16

    with pytest.raises(vision.VisionNoConfigurada) as exc:
        cc.captura_imagen(
            ger, EMP, competidor_id=cid, contenido=jpeg, tipo_mime="image/jpeg",
            entorno={"VISION_PROVEEDOR": "ninguno"}, confirmar=True,
        )
    msg = str(exc.value)
    assert "no está habilitada" in msg
    assert "GEMINI" not in msg and "API_KEY" not in msg and "MERCADO_" not in msg

    # Magic bytes vs tipo declarado → VisionFallida (ruta HTTP lo traduce a 422).
    with pytest.raises(vision.VisionFallida) as bad:
        cc.captura_imagen(
            ger, EMP, competidor_id=cid, contenido=b"no-es-imagen", tipo_mime="image/jpeg",
            entorno={"VISION_PROVEEDOR": "ninguno"}, confirmar=True,
        )
    assert "No se pudo leer el archivo" in str(bad.value)

    items_esperados = [
        {"producto": "Latte", "tamano": "grande", "precio_clp": 3600, "tipo_precio": "regular", "nota": None},
        {"producto": "Muffin", "tamano": None, "precio_clp": 2200, "tipo_precio": "regular", "nota": None},
    ]
    payload = {"items": items_esperados}

    def fake_post(url, cabeceras, cuerpo):
        return {"candidates": [{"content": {"parts": [{"text": __import__("json").dumps(payload)}]}}]}

    def _count_precios():
        return c.execute(
            "SELECT count(*) FROM mi_precios_observados WHERE empresa_id = %s AND competidor_id = %s",
            (EMP, cid),
        ).fetchone()[0]

    proveedor = vision.ProveedorGemini("clave-test", post=fake_post)
    proveedor.espera_reintento = 0
    carta = vision_carta.ProveedorCarta(proveedor)
    antes = _count_precios()
    previa = cc.captura_imagen(
        ger, EMP, competidor_id=cid, contenido=jpeg, tipo_mime="image/jpeg",
        solo_vista_previa=True, confirmar=False, proveedor=carta,
    )
    assert previa["guardado"] is False
    assert previa["items_con_precio"] == len(items_esperados)
    despues_preview = _count_precios()
    assert despues_preview == antes

    guardado = cc.captura_imagen(
        ger, EMP, competidor_id=cid, contenido=jpeg, tipo_mime="image/jpeg",
        solo_vista_previa=False, confirmar=True, proveedor=carta,
    )
    assert guardado["precios_guardados"] == len(items_esperados)
    despues_guardar = _count_precios()
    assert despues_guardar == antes + len(items_esperados)


def test_vision_carta_json_malformado_y_pdf_corrupto():
    assert vision_carta.normalizar_items_carta({"items": 5}) == []
    assert vision_carta.normalizar_items_carta([1, 2, 3]) == []
    assert vision_carta.normalizar_items_carta(None) == []
    assert vision_carta.normalizar_items_carta({"items": [{"producto": "X", "precio_clp": 1000}]})

    def fake_post_malo(url, cabeceras, cuerpo):
        return {"candidates": [{"content": {"parts": [{"text": '{"items": 5}'}]}}]}

    proveedor = vision.ProveedorGemini("clave-test", post=fake_post_malo)
    proveedor.espera_reintento = 0
    carta = vision_carta.ProveedorCarta(proveedor)
    jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 16
    # items no-lista → normalizar vacía, sin TypeError.
    assert vision_carta.extraer_de_imagen(jpeg, "image/jpeg", proveedor=carta) == []

    def fake_post_nodict(url, cabeceras, cuerpo):
        return {"candidates": [{"content": {"parts": [{"text": "[1,2,3]"}]}}]}

    carta2 = vision_carta.ProveedorCarta(vision.ProveedorGemini("clave-test", post=fake_post_nodict))
    carta2.proveedor.espera_reintento = 0
    with pytest.raises(vision.VisionFallida):
        vision_carta.extraer_de_imagen(jpeg, "image/jpeg", proveedor=carta2)

    pdf_corrupto = b"%PDF-1.4\n%not-a-real-pdf"
    with pytest.raises(vision.VisionFallida) as exc:
        vision_carta.extraer_de_imagen(pdf_corrupto, "application/pdf", proveedor=carta)
    assert "No se pudo leer el archivo" in str(exc.value)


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


def test_sin_visitas_salon_no_inventa_horas_valle(c, sucursal):  # noqa: F811
    """Sin visitas liquidadas: no franjas valle, KPI null y sin combo_hora_valle."""
    cc = CicloComercial(c)
    admin = actor(c, "u-admin")
    _carta_fadwa(c, sucursal, nombre="Latte sin salon", precio=3200)
    c.execute(
        "INSERT INTO salon_parametros (empresa_id, sucursal_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        (EMP, sucursal),
    )
    salon = cc._revpash_horas_valle(EMP, sucursal)
    assert salon["con_datos_salon"] is False
    assert salon["franjas_valle"] == []
    assert salon["revpash_horas_valle_clp"] is None
    gen = cc.generar_decisiones(admin, EMP, sucursal)
    assert not any(d["tipo"] == "combo_hora_valle" for d in gen["decisiones"])
    lista = cc.listar_decisiones(admin, EMP, sucursal_id=sucursal)
    assert lista["kpis"]["revpash_horas_valle_clp"] is None


def test_dow_hora_en_zona_santiago_lunes_2330(c, sucursal):  # noqa: F811
    """Lunes 23:30 CLT con TZ=UTC no debe caer en martes."""
    cc = CicloComercial(c)
    _carta_fadwa(c, sucursal, nombre="Té CLT", precio=2500)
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
    # Lunes 2026-12-21 23:30 America/Santiago = 2026-12-22 02:30 UTC.
    cuando = datetime(2026, 12, 22, 2, 30, tzinfo=timezone.utc)
    cu = f"CU-CLT-{uuid.uuid4().hex[:6]}"
    c.execute(
        "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, estado, total_clp, pagado_clp, "
        "abierta_por, liquidada_en, comensales, mesa_id) "
        "VALUES (%s, %s, %s, 'ordinaria', 'liquidada', 4000, 4000, 'u-caja', %s, 2, 'M1')",
        (EMP, sucursal, cu, cuando),
    )
    filas = c.execute(
        "SELECT EXTRACT(DOW FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int, "
        "EXTRACT(HOUR FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int "
        "FROM cuentas WHERE empresa_id = %s AND sucursal_id = %s AND id = %s",
        (EMP, sucursal, cu),
    ).fetchone()
    assert filas is not None
    dia_lun = (int(filas[0]) - 1) % 7
    assert dia_lun == 0 and int(filas[1]) == 23  # lunes 23:00 CLT, no martes
    # Sin AT TIME ZONE en DOW, UTC haría martes (DOW=2) a las 02:00.
    filas_utc = c.execute(
        "SELECT EXTRACT(DOW FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'UTC'))::int, "
        "EXTRACT(HOUR FROM (COALESCE(liquidada_en, abierta_en) AT TIME ZONE 'America/Santiago'))::int "
        "FROM cuentas WHERE id = %s",
        (cu,),
    ).fetchone()
    assert int(filas_utc[0]) == 2 and int(filas_utc[1]) == 23  # contraste: DOW UTC = martes
    salon = cc._revpash_horas_valle(EMP, sucursal)
    assert salon["con_datos_salon"] is True
    admin = actor(c, "u-admin")
    gen = cc.generar_decisiones(admin, EMP, sucursal)
    combos = [d for d in gen["decisiones"] if d["tipo"] == "combo_hora_valle"]
    for d in combos:
        # No inventar martes 02:00 por mezclar DOW UTC con hora Chile.
        assert not (d.get("franja_dia") == 1 and d.get("franja_hora") == 2)


def test_dedup_multi_sucursal_no_colisiona(c, sucursal, url):  # noqa: F811
    """Dos sucursales generan sus propias decisiones; dedup incluye sucursal_id."""
    cc = CicloComercial(c)
    admin, ger = actor(c, "u-admin"), actor(c, "u-ger")
    mi = InteligenciaMercado(c)
    radar = RadarComercial(c)
    suc2 = f"SUC-{uuid.uuid4().hex[:6]}"
    c.execute(
        "INSERT INTO sucursales (empresa_id, id, unidad_id, nombre, pos_habilitado) "
        "VALUES (%s, %s, 'CAFETERIA', %s, true) ON CONFLICT DO NOTHING",
        (EMP, suc2, suc2),
    )
    for uid, rol in url[1].items():
        c.execute(
            "INSERT INTO membresias (usuario_id, empresa_id, sucursal_id, rol) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (uid, EMP, None if rol in ("administracion", "finanzas", "gerencia", "compras") else suc2, rol),
        )
    c.execute("INSERT INTO mesas (empresa_id, sucursal_id, id, nombre, asientos) VALUES (%s, %s, 'M1', 'Mesa 1', 4)",
              (EMP, suc2))
    for suc in (sucursal, suc2):
        c.execute(
            "INSERT INTO salon_parametros (empresa_id, sucursal_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (EMP, suc),
        )
        pid = _carta_fadwa(c, suc, nombre=f"Flat {suc[-4:]}", precio=2700)
        cu = f"CU-{suc[-4:]}-{uuid.uuid4().hex[:4]}"
        cuando = datetime.now(timezone.utc).replace(hour=15, minute=0, second=0, microsecond=0) - timedelta(days=1)
        c.execute(
            "INSERT INTO cuentas (empresa_id, sucursal_id, id, modalidad, estado, total_clp, pagado_clp, "
            "abierta_por, liquidada_en, comensales, mesa_id) "
            "VALUES (%s, %s, %s, 'ordinaria', 'liquidada', 2700, 2700, 'u-caja', %s, 1, 'M1')",
            (EMP, suc, cu, cuando),
        )
        c.execute(
            "INSERT INTO lineas_cuenta (empresa_id, id, sucursal_id, cuenta_id, producto_id, producto_version, "
            "precio_unitario_clp, cantidad, creado_por) VALUES (%s, %s, %s, %s, %s, 1, 2700, 1, 'u-caja')",
            (EMP, f"L-{uuid.uuid4().hex[:6]}", suc, cu, pid),
        )
    cid, fid = _fuente_aprobada(mi, admin, ger, nombre="Rival Multi")
    rec = mi.ejecutar_recoleccion(admin, EMP, fid, items=[
        {"referencia_externa": "m1", "texto": "Flat white · $3600", "fecha_publicacion": "2026-12-20T10:00:00+00:00"},
    ])
    radar.registrar_precio_observado(
        EMP, competidor_id=cid, fuente_id=fid, recoleccion_id=rec["recoleccion_id"],
        observacion_id=rec["observaciones"][0], producto_nombre="Flat white", precio_clp=3600,
        tipo_precio="regular", confianza=0.9,
    )
    gen1 = cc.generar_decisiones(admin, EMP, sucursal)
    gen2 = cc.generar_decisiones(admin, EMP, suc2)
    assert gen1["creadas"] >= 1 and gen2["creadas"] >= 1
    l1 = cc.listar_decisiones(admin, EMP, sucursal_id=sucursal)
    l2 = cc.listar_decisiones(admin, EMP, sucursal_id=suc2)
    assert l1["decisiones"] and l2["decisiones"]
    ids1 = {d["decision_id"] for d in l1["decisiones"]}
    ids2 = {d["decision_id"] for d in l2["decisiones"]}
    assert ids1.isdisjoint(ids2)
    claves = [
        r[0] for r in c.execute(
            "SELECT dedup_clave FROM mi_decisiones_comerciales WHERE empresa_id = %s AND sucursal_id = ANY(%s)",
            (EMP, [sucursal, suc2]),
        ).fetchall()
    ]
    assert all(sucursal in k or suc2 in k for k in claves)
    assert any(sucursal in k for k in claves) and any(suc2 in k for k in claves)


def test_audiencia_opt_out_tras_congelar_baseline(c, sucursal):  # noqa: F811
    """Socio en baseline que luego marca opt-out sale de la audiencia exportable."""
    cc = CicloComercial(c)
    admin = actor(c, "u-admin")
    pid = _carta_fadwa(c, sucursal, nombre="Club OptOut", precio=3000)
    sid = _socio_con_visitas(c, pid, sucursal, dias_atras=20, visitas=3, opt_out=False)
    gen = cc.generar_decisiones(admin, EMP, sucursal)
    reac = next((d for d in gen["decisiones"] if d["tipo"] == "reactivacion_club"), None)
    assert reac is not None
    did = reac["decision_id"]
    cc.cambiar_estado(admin, EMP, did, nuevo_estado="aprobada")
    aud1 = cc.audiencia(admin, EMP, did)
    assert any(s["socio_id"] == sid for s in aud1["socios"])
    c.execute(
        "UPDATE fidelizacion_socios SET opt_out_campanas = true WHERE empresa_id = %s AND id = %s",
        (EMP, sid),
    )
    # Fuera de ventana recuperable (última visita hace 60 días) + opt-out.
    c.execute(
        "UPDATE cuentas SET liquidada_en = %s WHERE empresa_id = %s AND socio_fidelizacion_id = %s",
        (datetime.now(timezone.utc) - timedelta(days=60), EMP, sid),
    )
    aud2 = cc.audiencia(admin, EMP, did)
    assert all(s["socio_id"] != sid for s in aud2["socios"])
    assert aud2["opt_out_respetado"] is True
