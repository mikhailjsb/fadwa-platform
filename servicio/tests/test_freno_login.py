"""#389 (solo el freno de login): una IP ajena que falla no deja fuera al titular; el bloqueo es progresivo; los contadores se purgan."""
from __future__ import annotations

import pytest

from servicio.seguridad import FrenoDeLogins

T0 = 1_000_000.0


def _fallar(freno, ip, usuario, veces, t=T0):
    for i in range(veces):
        freno.registrar_fallo(ip, usuario, t + i)
        freno.registrar_fallo_usuario(usuario, t + i)


def test_seis_claves_malas_desde_otra_ip_no_bloquean_al_titular():
    f = FrenoDeLogins()
    _fallar(f, "198.51.100.7", "cajera", 6)
    assert f.bloqueado("198.51.100.7", "cajera", T0 + 10), "la IP que falló queda frenada"
    # el titular entra desde su IP: ni el contador por IP ni el global por usuario lo frenan
    assert not f.bloqueado("203.0.113.5", "cajera", T0 + 10)
    assert not f.bloqueado_usuario("cajera", T0 + 10, "203.0.113.5")


def test_un_ataque_distribuido_si_frena_a_ips_nuevas_pero_no_a_la_ip_que_ya_ingreso_bien():
    f = FrenoDeLogins()
    f.reiniciar("203.0.113.5", "cajera", T0 - 100)   # ingreso correcto previo: la IP queda como conocida del titular
    for i in range(15):                               # 15 fallos desde 15 IPs distintas
        f.registrar_fallo(f"198.51.100.{i}", "cajera", T0 + i)
        f.registrar_fallo_usuario("cajera", T0 + i)
    assert f.bloqueado_usuario("cajera", T0 + 20, "192.0.2.99"), "una IP desconocida queda frenada"
    assert not f.bloqueado_usuario("cajera", T0 + 20, "203.0.113.5"), "el titular desde su IP habitual sigue pudiendo entrar"
    assert not f.bloqueado("203.0.113.5", "cajera", T0 + 20)


def test_el_bloqueo_por_ip_y_usuario_es_progresivo_5_15_y_60_minutos():
    f = FrenoDeLogins()
    ip, u = "198.51.100.7", "cajera"
    _fallar(f, ip, u, 5, T0)
    assert f.bloqueado(ip, u, T0 + 10)
    assert f.bloqueado(ip, u, T0 + 299) and not f.bloqueado(ip, u, T0 + 320), "primer bloqueo: ~5 minutos"
    _fallar(f, ip, u, 5, T0 + 400)
    assert f.bloqueado(ip, u, T0 + 410)
    assert f.bloqueado(ip, u, T0 + 400 + 600) and not f.bloqueado(ip, u, T0 + 400 + 1000), "segundo bloqueo: ~15 minutos"
    _fallar(f, ip, u, 5, T0 + 3000)
    assert f.bloqueado(ip, u, T0 + 3010)
    assert f.bloqueado(ip, u, T0 + 3000 + 3000) and not f.bloqueado(ip, u, T0 + 3000 + 3700), "tercero: ~60 minutos"


def test_un_ingreso_correcto_reinicia_los_contadores_de_esa_ip():
    f = FrenoDeLogins()
    _fallar(f, "203.0.113.5", "cajera", 3)
    f.reiniciar("203.0.113.5", "cajera", T0 + 5)
    f.reiniciar_usuario("cajera")
    _fallar(f, "203.0.113.5", "cajera", 4, T0 + 10)
    assert not f.bloqueado("203.0.113.5", "cajera", T0 + 20), "los 3 fallos de antes ya no cuentan"


def test_los_contadores_vencidos_se_purgan_y_no_crecen_sin_limite():
    f = FrenoDeLogins()
    for i in range(3000):                              # usuarios al azar, como un escaneo de nombres
        f.registrar_fallo(f"10.0.{i // 250}.{i % 250}", f"usuario{i}", T0)
        f.registrar_fallo_usuario(f"usuario{i}", T0)
    assert len(f._fallos) >= 2000
    mucho_despues = T0 + 3 * 3600
    for i in range(300):                               # actividad posterior: dispara la purga de lo vencido
        f.registrar_fallo("10.9.9.9", f"otro{i}", mucho_despues)
        f.registrar_fallo_usuario(f"otro{i}", mucho_despues)
    assert len(f._fallos) < 400 and len(f._fallos_usuario) < 400, (len(f._fallos), len(f._fallos_usuario))


def test_las_ips_conocidas_tienen_tope():
    f = FrenoDeLogins()
    for i in range(50):
        f.reiniciar(f"203.0.113.{i}", "cajera", T0 + i)
    assert len(f._conocidas["cajera"]) <= 10
