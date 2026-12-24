-- Cierre de caja estructurado y configurable (specs/cierre-caja-getnet-fundacion-propinas.md).
-- Los ítems del cierre (crédito, débito, prepago, propinas, Fundación…) son un mantenedor por empresa; cada monto del cierre se anota como una
-- partida de solo inserción (corregir = anotar otra que reemplaza a la anterior, con su motivo); la evidencia del voucher se guarda tal cual,
-- sin censurar; quiénes trabajaron cada turno sirve para repartir las propinas del mes; y la forma de imprimir (papel, textos, campos) se configura.
-- Reversión: servicio/migraciones/reversiones/0161_cierre_estructurado.sql
CREATE TABLE caja_conceptos (
    empresa_id TEXT NOT NULL REFERENCES empresas (id),
    id TEXT NOT NULL CHECK (id ~ '^[a-z0-9_]{2,40}$'),
    nombre TEXT NOT NULL CHECK (length(btrim(nombre)) BETWEEN 1 AND 60),
    grupo TEXT NOT NULL CHECK (grupo IN ('tarjeta', 'transferencia', 'tercero', 'propina', 'otro')),
    -- Qué es el dinero: venta propia, venta de un tercero (Fundación: se recauda y se rinde), propina (del personal) o solo informativo.
    naturaleza TEXT NOT NULL CHECK (naturaleza IN ('venta_propia', 'venta_tercero', 'propina', 'informativo')),
    -- Papel en las validaciones automáticas (NULL = no valida nada, solo se informa).
    rol TEXT CHECK (rol IN ('componente_tarjeta', 'total_tarjeta', 'anulaciones', 'propina_tarjeta', 'propina_efectivo', 'vueltos', 'fundacion')),
    con_cantidad BOOLEAN NOT NULL DEFAULT false,   -- también se anota cuántas operaciones fueron
    orden INTEGER NOT NULL DEFAULT 0,
    activo BOOLEAN NOT NULL DEFAULT true,
    base BOOLEAN NOT NULL DEFAULT false,           -- viene de fábrica: se puede renombrar y ocultar, no borrar
    PRIMARY KEY (empresa_id, id)
);

CREATE TABLE caja_cierre_partidas (
    empresa_id TEXT NOT NULL,
    id TEXT NOT NULL,
    turno_id TEXT NOT NULL,
    concepto_id TEXT NOT NULL,
    monto_clp BIGINT NOT NULL CHECK (monto_clp >= 0),
    cantidad INTEGER CHECK (cantidad IS NULL OR cantidad >= 0),
    origen TEXT NOT NULL DEFAULT 'manual' CHECK (origen IN ('sistema', 'voucher', 'manual')),
    nota TEXT,
    creado_por TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    reemplaza_id TEXT,
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, turno_id) REFERENCES caja_turnos (empresa_id, id),
    FOREIGN KEY (empresa_id, concepto_id) REFERENCES caja_conceptos (empresa_id, id),
    FOREIGN KEY (empresa_id, reemplaza_id) REFERENCES caja_cierre_partidas (empresa_id, id)
);
CREATE UNIQUE INDEX caja_cierre_partidas_un_reemplazo ON caja_cierre_partidas (empresa_id, reemplaza_id) WHERE reemplaza_id IS NOT NULL;
CREATE INDEX caja_cierre_partidas_turno ON caja_cierre_partidas (empresa_id, turno_id, concepto_id);
CREATE TRIGGER caja_cierre_partidas_inmutable BEFORE UPDATE OR DELETE ON caja_cierre_partidas
    FOR EACH ROW EXECUTE FUNCTION nucleo_solo_insercion();

CREATE TABLE caja_evidencias (
    empresa_id TEXT NOT NULL,
    id TEXT NOT NULL,
    turno_id TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('voucher_resumen', 'voucher_detalle', 'comprobante_deposito', 'otro')),
    nombre TEXT NOT NULL,
    mime TEXT NOT NULL,
    tamano INTEGER NOT NULL CHECK (tamano > 0),
    sha256 TEXT NOT NULL,
    contenido BYTEA NOT NULL,       -- tal como llegó: nunca se recorta, tacha ni censura
    nota TEXT,
    subido_por TEXT NOT NULL,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, id),
    FOREIGN KEY (empresa_id, turno_id) REFERENCES caja_turnos (empresa_id, id)
);
CREATE INDEX caja_evidencias_turno ON caja_evidencias (empresa_id, turno_id);
CREATE TRIGGER caja_evidencias_inmutable BEFORE UPDATE OR DELETE ON caja_evidencias
    FOR EACH ROW EXECUTE FUNCTION nucleo_solo_insercion();

-- Quiénes trabajaron el turno: el conteo de propinas es por turno y el reparto es mensual entre estas personas.
CREATE TABLE caja_turno_personas (
    empresa_id TEXT NOT NULL,
    turno_id TEXT NOT NULL,
    usuario_id TEXT NOT NULL,
    registrado_por TEXT NOT NULL,
    registrado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, turno_id, usuario_id),
    FOREIGN KEY (empresa_id, turno_id) REFERENCES caja_turnos (empresa_id, id)
);

-- Cómo se imprime cada documento: papel (térmica 80 o 58 mm, A4), textos y qué secciones llevan.
CREATE TABLE documento_plantillas (
    empresa_id TEXT NOT NULL REFERENCES empresas (id),
    tipo TEXT NOT NULL CHECK (tipo IN ('corte_x', 'corte_z', 'cierre')),
    config JSONB NOT NULL,
    actualizado_por TEXT NOT NULL,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (empresa_id, tipo)
);
