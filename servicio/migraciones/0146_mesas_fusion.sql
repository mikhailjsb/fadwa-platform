-- Juntar mesas (eventos, grupos): la mesa resultante recuerda de cuáles viene (`fusion_de`) y cada original recuerda en cuál está (`fusionada_en`),
-- de modo que se pueden separar sin perder nada. Las originales quedan guardadas (inactivas); sus cuentas, QR e historial no se tocan.
ALTER TABLE mesas
    ADD COLUMN fusion_de TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN fusionada_en TEXT;
