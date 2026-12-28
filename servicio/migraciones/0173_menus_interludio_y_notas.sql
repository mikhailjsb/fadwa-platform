-- Sincronización idempotente carta + menú Interludio desde snapshot prod 2026-12-28.
-- Aplica a toda empresa que ya tenga carta comercial. No publica revisión pública.
-- Reversión: servicio/migraciones/reversiones/0173_menus_interludio_y_notas.sql

DO $mig$
DECLARE
  emp TEXT;
  suc TEXT;
  ver INTEGER;
BEGIN
  -- Restringe menu a valores conocidos (si aún no hay check).
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'carta_categorias_menu_chk'
  ) THEN
    ALTER TABLE carta_categorias
      ADD CONSTRAINT carta_categorias_menu_chk
      CHECK (menu IN ('carta', 'interludio'));
  END IF;

  FOR emp IN SELECT DISTINCT empresa_id FROM carta_categorias
  LOOP


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'salado', 'Salado', 'Sabores para acompañar tu día.',
            'Consultar disponibilidad.', '', 0, 'carta')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'sandwiches', 'Sándwiches', 'Entre panes, a tu manera.',
            '', '$500 pesos adicional para cambiar pan a Semilla de Amapola; $1000 pesos adicional a pan Ciabatta.', 1, 'carta')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'fajitas', 'Fajitas', 'Una vuelta de sabor.',
            '', 'Salsa adicional · $300', 2, 'carta')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'dulces', 'Dulces', 'El lado dulce de la mesa.',
            '', '', 3, 'carta')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'frios', 'Fríos', 'Una pausa refrescante.',
            '', '', 4, 'carta')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'calientes', 'Calientes', 'Para disfrutar sin prisa.',
            '', '', 5, 'carta')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'para-llevar', 'Para Llevar', 'Tus favoritos, listos para el camino.',
            '', '', 6, 'carta')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'interludio-salado', 'Salado', 'Para acompañar la pausa.',
            '', '', 0, 'interludio')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'interludio-cafe', 'Café', 'Tradición en cada taza.',
            'Precios en tamaño normal; el tamaño grande se indica en cada producto.', '', 1, 'interludio')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'interludio-frios', 'Fríos', 'Cafés, tés y batidos bien helados.',
            '', '', 2, 'interludio')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'interludio-bebidas', 'Bebidas', 'Una pausa refrescante.',
            '', '', 3, 'interludio')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'interludio-dulces', 'Bocados dulces', 'El lado dulce del interludio.',
            '', '', 4, 'interludio')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'interludio-helados', 'Helados', 'Cremosos, por porción.',
            '', '', 5, 'interludio')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO carta_categorias (empresa_id, id, title, subtitle, note, extra, position, menu)
    VALUES (emp, 'interludio-despensa', 'Despensa Fadwa', 'Sabores de Palestina para llevar a casa.',
            '', '', 6, 'interludio')
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, note = EXCLUDED.note,
      extra = EXCLUDED.extra, position = EXCLUDED.position, menu = EXCLUDED.menu;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'salado-1', 'Sopa del día', 'Acompañada de una rebanada de pancito crujiente.',
            '', 0, 'salado', 'salado-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'salado-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'salado-1', 1, 1500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'salado-1' AND version = ver
            AND precio_clp = 1500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'salado-1', ver + 1, 1500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'salado-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'salado-2', 'Empanada árabe', 'Carne, cebolla, queso y pimentón.',
            '', 1, 'salado', 'salado-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'salado-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'salado-2', 1, 3500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'salado-2' AND version = ver
            AND precio_clp = 3500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'salado-2', ver + 1, 3500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'salado-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'salado-3', 'Falafel con ensalada árabe y pan pita', '3 croquetas de garbanzo fritas con ensalada de tomate, pepino y salsa tahini.',
            '', 2, 'salado', 'salado-3', FALSE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'salado-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'salado-3', 1, 4500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'salado-3' AND version = ver
            AND precio_clp = 4500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'salado-3', ver + 1, 4500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;
      DELETE FROM carta_sucursal WHERE empresa_id = emp AND sucursal_id = suc AND producto_id = 'salado-3';

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'salado-4', 'Hummus con galletas/ pan pita', 'Garbanzos cocidos con zumo de limón y tahini.',
            '', 3, 'salado', 'salado-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'salado-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'salado-4', 1, 4500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'salado-4' AND version = ver
            AND precio_clp = 4500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'salado-4', ver + 1, 4500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'salado-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'salado-5', 'Falafel con hummus, ensalada árabe y pan árabe', '2 croquetas de garbanzo.',
            '', 4, 'salado', 'salado-5', FALSE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'salado-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'salado-5', 1, 6500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'salado-5' AND version = ver
            AND precio_clp = 6500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'salado-5', ver + 1, 6500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;
      DELETE FROM carta_sucursal WHERE empresa_id = emp AND sucursal_id = suc AND producto_id = 'salado-5';

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'salado-6', 'Shakshuka', 'Huevos cocinados a fuego lento en una aromática salsa de tomate, pimientos, cebolla y especias. Acompañado de pan árabe.',
            '', 5, 'salado', 'salado-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'salado-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'salado-6', 1, 5000, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'salado-6' AND version = ver
            AND precio_clp = 5000 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'salado-6', ver + 1, 5000, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'salado-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '1a542008-47df-40a8-8c37-ce222951c53f', 'Hojas de Parra', '12 tiernas hojas de parra rellenas de una sabrosa mezcla de arroz, hierbas aromáticas, un toque de limón y aceite de oliva virgen extra. Servidas frías.',
            '', 6, 'salado', '1a542008-47df-40a8-8c37-ce222951c53f', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '1a542008-47df-40a8-8c37-ce222951c53f'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '1a542008-47df-40a8-8c37-ce222951c53f', 1, 6590, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '1a542008-47df-40a8-8c37-ce222951c53f' AND version = ver
            AND precio_clp = 6590 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '1a542008-47df-40a8-8c37-ce222951c53f', ver + 1, 6590, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '1a542008-47df-40a8-8c37-ce222951c53f', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-1', 'Sándwich pizza', 'Pan molde, doble queso derretido, jamón, tomate y orégano.',
            '', 0, 'sandwiches', 'sandwiches-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-1', 1, 2800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-1' AND version = ver
            AND precio_clp = 2800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-1', ver + 1, 2800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-2', 'Sándwich avocado', 'Pan molde, huevo, palta y aceite de oliva.',
            '', 1, 'sandwiches', 'sandwiches-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-2', 1, 3500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-2' AND version = ver
            AND precio_clp = 3500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-2', ver + 1, 3500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-3', 'Sándwich pan semilla', 'Huevo, palta y aceite de oliva.',
            '', 2, 'sandwiches', 'sandwiches-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-3', 1, 3500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-3' AND version = ver
            AND precio_clp = 3500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-3', ver + 1, 3500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-4', 'Sándwich pasta de huevo y mayo', 'Pan molde integral o blanco',
            '', 3, 'sandwiches', 'sandwiches-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-4', 1, 2300, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-4' AND version = ver
            AND precio_clp = 2300 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-4', ver + 1, 2300, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-5', 'Sándwich jamón y palta', 'Pan molde integral o blanco',
            '', 4, 'sandwiches', 'sandwiches-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-5', 1, 2600, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-5' AND version = ver
            AND precio_clp = 2600 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-5', ver + 1, 2600, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-6', 'Sándwich solo palta', 'Pan molde integral o blanco',
            '', 5, 'sandwiches', 'sandwiches-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-6', 1, 2500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-6' AND version = ver
            AND precio_clp = 2500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-6', ver + 1, 2500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-7', 'Selladito jamón y queso', '',
            '', 6, 'sandwiches', 'sandwiches-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-7', 1, 1800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-7' AND version = ver
            AND precio_clp = 1800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-7', ver + 1, 1800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-8', 'Sándwich pollo y palta', 'Pan semilla de amapola',
            '', 7, 'sandwiches', 'sandwiches-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-8', 1, 3800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-8' AND version = ver
            AND precio_clp = 3800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-8', ver + 1, 3800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-9', 'Sándwich pan ciabatta', 'Pollo, tomate, palta y mayo.',
            '', 8, 'sandwiches', 'sandwiches-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-9', 1, 4800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-9' AND version = ver
            AND precio_clp = 4800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-9', ver + 1, 4800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-10', 'Sándwich pan molde', 'Pan, palta, tomate, huevo y jamón.',
            '', 9, 'sandwiches', 'sandwiches-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-10', 1, 3400, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-10' AND version = ver
            AND precio_clp = 3400 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-10', ver + 1, 3400, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-11', 'Sándwich pollo, tomate y mayo', '',
            '', 10, 'sandwiches', 'sandwiches-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-11', 1, 4000, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-11' AND version = ver
            AND precio_clp = 4000 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-11', ver + 1, 4000, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-12', 'Sándwich árabe', 'Pan semilla, doble queso y pollo con especias palestinas.',
            '', 11, 'sandwiches', 'sandwiches-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-12', 1, 4000, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-12' AND version = ver
            AND precio_clp = 4000 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-12', ver + 1, 4000, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-13', 'Sándwich huevo revuelto', 'Clásico sándwich calentito con un huevo revuelto cremoso, preparado al momento.',
            '', 12, 'sandwiches', 'sandwiches-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-13', 1, 1500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-13' AND version = ver
            AND precio_clp = 1500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-13', ver + 1, 1500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'sandwiches-13', 'sandwiches-13::v0:doble-huevo', 'Doble huevo', 1800, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-14', 'Sándwich huevo revuelto más jamón', 'Pan molde integral o blanco',
            '', 13, 'sandwiches', 'sandwiches-14', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-14'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-14', 1, 2000, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-14' AND version = ver
            AND precio_clp = 2000 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-14', ver + 1, 2000, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-14', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-15', 'Sándwich huevo revuelto más jamón y queso', '',
            '', 14, 'sandwiches', 'sandwiches-15', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-15'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-15', 1, 2200, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-15' AND version = ver
            AND precio_clp = 2200 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-15', ver + 1, 2200, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-15', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-16', 'Sándwich huevo revuelto más queso', 'Pan molde integral o blanco',
            '', 15, 'sandwiches', 'sandwiches-16', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-16'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-16', 1, 1800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-16' AND version = ver
            AND precio_clp = 1800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-16', ver + 1, 1800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-16', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-17', 'Sándwich pan amapola', 'Ave y mayo.',
            '', 16, 'sandwiches', 'sandwiches-17', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-17'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-17', 1, 3800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-17' AND version = ver
            AND precio_clp = 3800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-17', ver + 1, 3800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-17', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'sandwiches-18', 'Fadwich', 'Pan pita, carne con especias, lechuga, tomate y salsa de tahini y yoghurt.',
            '', 17, 'sandwiches', 'sandwiches-18', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'sandwiches-18'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'sandwiches-18', 1, 5990, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'sandwiches-18' AND version = ver
            AND precio_clp = 5990 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'sandwiches-18', ver + 1, 5990, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'sandwiches-18', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fajitas-1', 'Fajita chicken', 'Choclo, tomate, pollo y mayo.',
            '', 0, 'fajitas', 'fajitas-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fajitas-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fajitas-1', 1, 3000, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fajitas-1' AND version = ver
            AND precio_clp = 3000 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fajitas-1', ver + 1, 3000, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fajitas-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fajitas-2', 'Fajita palestina', 'Choclo, lechuga, tomate, pollo con especias árabes y salsa árabe.',
            '', 1, 'fajitas', 'fajitas-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fajitas-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fajitas-2', 1, 3990, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fajitas-2' AND version = ver
            AND precio_clp = 3990 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fajitas-2', ver + 1, 3990, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fajitas-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fajitas-3', 'Fajita mediterránea', 'Tomate, choclo, palta, lechuga, pollo y mayo.',
            '', 2, 'fajitas', 'fajitas-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fajitas-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fajitas-3', 1, 3990, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fajitas-3' AND version = ver
            AND precio_clp = 3990 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fajitas-3', ver + 1, 3990, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fajitas-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fajitas-4', 'Fajita vegana', 'Choclo, champiñón, pimentón, cebolla, porotos negros y mayo.',
            '', 3, 'fajitas', 'fajitas-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fajitas-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fajitas-4', 1, 3600, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fajitas-4' AND version = ver
            AND precio_clp = 3600 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fajitas-4', ver + 1, 3600, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fajitas-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fajitas-5', 'Fajita de la casa', 'Champiñón, choclo, palta, pollo y salsa golf.',
            '', 4, 'fajitas', 'fajitas-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fajitas-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fajitas-5', 1, 3500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fajitas-5' AND version = ver
            AND precio_clp = 3500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fajitas-5', ver + 1, 3500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fajitas-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fajitas-6', 'Fajita Fadwa', 'Carne con especias árabes, lechuga, tomate, pimiento y salsa de tahini y yogurt.',
            '', 5, 'fajitas', 'fajitas-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fajitas-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fajitas-6', 1, 5500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fajitas-6' AND version = ver
            AND precio_clp = 5500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fajitas-6', ver + 1, 5500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fajitas-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-1', 'Crumble de manzana', '',
            '', 0, 'dulces', 'dulces-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-1', 1, 3800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-1' AND version = ver
            AND precio_clp = 3800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-1', ver + 1, 3800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-2', 'Torta de zanahoria y nuez', '',
            '', 1, 'dulces', 'dulces-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-2', 1, 4000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-2' AND version = ver
            AND precio_clp = 4000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-2', ver + 1, 4000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-3', 'Muffin de vainilla, relleno dulce de leche', '',
            '', 2, 'dulces', 'dulces-3', FALSE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-3', 1, 1800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-3' AND version = ver
            AND precio_clp = 1800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-3', ver + 1, 1800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;
      DELETE FROM carta_sucursal WHERE empresa_id = emp AND sucursal_id = suc AND producto_id = 'dulces-3';

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-4', 'Muffin de limón glaseado', '',
            '', 3, 'dulces', 'dulces-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-4', 1, 1800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-4' AND version = ver
            AND precio_clp = 1800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-4', ver + 1, 1800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-5', 'Muffin marmoleado', '',
            '', 4, 'dulces', 'dulces-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-5', 1, 1500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-5' AND version = ver
            AND precio_clp = 1500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-5', ver + 1, 1500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-7', 'Waffle solo', '',
            '', 5, 'dulces', 'dulces-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-7', 1, 1900, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-7' AND version = ver
            AND precio_clp = 1900 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-7', ver + 1, 1900, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'dulces-7', 'dulces-7::v0:helado-crema-y-topping-chispitas-de-choc', 'Helado, crema y topping  (chispitas de chocolate, frutos secos o fruta congelada)', 4000, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'dulces-7', 'dulces-7::v1:waffle-con-salsa', 'Waffle con salsa', 2200, 1, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-8', 'Porción halawa', 'Tradicional dulce árabe elaborado a base de sésamo, de textura suave y ligeramente desmenuzable, con un delicado sabor dulce y tostado. Disponible en sabores avellana, chocolate y pistacho.',
            '', 6, 'dulces', 'dulces-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-8', 1, 850, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-8' AND version = ver
            AND precio_clp = 850 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-8', ver + 1, 850, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-9', 'Choco Dubai', 'Masa filo, cacao, relleno de pasta de pistacho y chips de chocolate.',
            '', 7, 'dulces', 'dulces-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-9', 1, 3300, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-9' AND version = ver
            AND precio_clp = 3300 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-9', ver + 1, 3300, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-10', 'Choco Ceregli', 'Dulce árabe elaborado con un crujiente rollo de masa filo de cacao, relleno de nueces y chocolate amargo, con un delicado toque de almíbar.',
            '', 8, 'dulces', 'dulces-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-10', 1, 1600, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-10' AND version = ver
            AND precio_clp = 1600 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-10', ver + 1, 1600, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-11', 'Fatayer de manzana', 'Dulce árabe de fina masa filo, relleno de manzana, nueces y pasas, con un suave toque de almíbar.',
            '', 9, 'dulces', 'dulces-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-11', 1, 3400, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-11' AND version = ver
            AND precio_clp = 3400 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-11', ver + 1, 3400, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-12', 'Smaliye', 'Dulce árabe elaborado con finos hilos de masa crujiente, relleno de una suave crema árabe y terminado con almíbar y pistachos.',
            '', 10, 'dulces', 'dulces-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-12', 1, 4000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-12' AND version = ver
            AND precio_clp = 4000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-12', ver + 1, 4000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-13', 'Alfajor', '',
            '', 11, 'dulces', 'dulces-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-13', 1, 850, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-13' AND version = ver
            AND precio_clp = 850 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-13', ver + 1, 850, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-14', 'Bomba de trufa', '',
            '', 12, 'dulces', 'dulces-14', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-14'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-14', 1, 650, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-14' AND version = ver
            AND precio_clp = 650 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-14', ver + 1, 650, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-14', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-16', 'Panal de membrillo', '',
            '', 13, 'dulces', 'dulces-16', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-16'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-16', 1, 650, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-16' AND version = ver
            AND precio_clp = 650 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-16', ver + 1, 650, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-16', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-18', 'Mini pie', 'Limón / maracuyá.',
            '', 14, 'dulces', 'dulces-18', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-18'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-18', 1, 1200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-18' AND version = ver
            AND precio_clp = 1200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-18', ver + 1, 1200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-18', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-19', 'Rollo de canela', '',
            '', 15, 'dulces', 'dulces-19', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-19'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-19', 1, 1800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-19' AND version = ver
            AND precio_clp = 1800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-19', ver + 1, 1800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-19', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-20', 'Ceregli de frambuesa', 'Dulce árabe elaborado con crujiente masa filo, relleno de frambuesa y terminado con un delicado toque de almíbar.',
            '', 16, 'dulces', 'dulces-20', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-20'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-20', 1, 2800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-20' AND version = ver
            AND precio_clp = 2800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-20', ver + 1, 2800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-20', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-21', 'Ceregli tradicional', 'Clásico dulce árabe de masa filo crujiente, relleno de nueces y almendras y bañado suavemente en almíbar.',
            '', 17, 'dulces', 'dulces-21', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-21'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-21', 1, 1600, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-21' AND version = ver
            AND precio_clp = 1600 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-21', ver + 1, 1600, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-21', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-22', 'Galletas New York rellenas', 'Chocolate / pie de limón / maracuyá / trufas al ron/ nutella/ doble tentación.',
            '', 18, 'dulces', 'dulces-22', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-22'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-22', 1, 2700, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-22' AND version = ver
            AND precio_clp = 2700 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-22', ver + 1, 2700, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-22', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-23', 'Greibe de dátil', 'Galleta árabe a base de mantequilla rellena de dátil.',
            '', 19, 'dulces', 'dulces-23', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-23'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-23', 1, 1250, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-23' AND version = ver
            AND precio_clp = 1250 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-23', ver + 1, 1250, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-23', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-24', 'Croissant', '',
            '', 20, 'dulces', 'dulces-24', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-24'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-24', 1, 600, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-24' AND version = ver
            AND precio_clp = 600 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-24', ver + 1, 600, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-24', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-25', 'Dulces árabes', 'Baklava y variedades.',
            '', 21, 'dulces', 'dulces-25', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-25'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-25', 1, 1000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-25' AND version = ver
            AND precio_clp = 1000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-25', ver + 1, 1000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-25', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-26', 'Mini kuchen de miga y manzana', '',
            '', 22, 'dulces', 'dulces-26', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-26'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-26', 1, 1200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-26' AND version = ver
            AND precio_clp = 1200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-26', ver + 1, 1200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-26', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-28', 'Burma', 'Finas hebras de masa filo con un relleno de frutos secos y bañados en almíbar.',
            '', 23, 'dulces', 'dulces-28', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-28'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-28', 1, 2800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-28' AND version = ver
            AND precio_clp = 2800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-28', ver + 1, 2800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-28', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '11c9dc5f-3114-47d1-9716-bbe4ab36404e', 'Cheescake de lotuse', 'Suave y cremoso pastel de queso sobre una base artesanal de galletas caramelizadas Biscoff, terminado con galleta triturada espolvoreada por encima. El equilibrio perfecto de texturas.',
            '', 24, 'dulces', '11c9dc5f-3114-47d1-9716-bbe4ab36404e', FALSE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '11c9dc5f-3114-47d1-9716-bbe4ab36404e'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '11c9dc5f-3114-47d1-9716-bbe4ab36404e', 1, 3800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '11c9dc5f-3114-47d1-9716-bbe4ab36404e' AND version = ver
            AND precio_clp = 3800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '11c9dc5f-3114-47d1-9716-bbe4ab36404e', ver + 1, 3800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;
      DELETE FROM carta_sucursal WHERE empresa_id = emp AND sucursal_id = suc AND producto_id = '11c9dc5f-3114-47d1-9716-bbe4ab36404e';

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '33c97a9f-3488-4751-a1e8-57908cbc79fb', 'Ceregli tradicional sin azúcar', 'Clásico dulce árabe de masa filo crujiente, relleno de nueces y almendras.',
            '', 25, 'dulces', '33c97a9f-3488-4751-a1e8-57908cbc79fb', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '33c97a9f-3488-4751-a1e8-57908cbc79fb'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '33c97a9f-3488-4751-a1e8-57908cbc79fb', 1, 1600, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '33c97a9f-3488-4751-a1e8-57908cbc79fb' AND version = ver
            AND precio_clp = 1600 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '33c97a9f-3488-4751-a1e8-57908cbc79fb', ver + 1, 1600, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '33c97a9f-3488-4751-a1e8-57908cbc79fb', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '3678985c-bd56-4ecf-9aba-ad84f99766c2', 'Cheesecake de pistacho', 'Suave y cremoso cheesecake elaborado con queso crema y auténtica pasta o crema de pistacho, sobre una base crocante de galleta y mantequilla, coronado con pistachos troceados',
            '', 26, 'dulces', '3678985c-bd56-4ecf-9aba-ad84f99766c2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '3678985c-bd56-4ecf-9aba-ad84f99766c2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '3678985c-bd56-4ecf-9aba-ad84f99766c2', 1, 4000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '3678985c-bd56-4ecf-9aba-ad84f99766c2' AND version = ver
            AND precio_clp = 4000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '3678985c-bd56-4ecf-9aba-ad84f99766c2', ver + 1, 4000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '3678985c-bd56-4ecf-9aba-ad84f99766c2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '5267e2b4-8386-49d0-a416-9228755b0a65', 'Mini Berlín de chocolate y avellana', '',
            '', 27, 'dulces', '5267e2b4-8386-49d0-a416-9228755b0a65', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '5267e2b4-8386-49d0-a416-9228755b0a65'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '5267e2b4-8386-49d0-a416-9228755b0a65', 1, 800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '5267e2b4-8386-49d0-a416-9228755b0a65' AND version = ver
            AND precio_clp = 800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '5267e2b4-8386-49d0-a416-9228755b0a65', ver + 1, 800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '5267e2b4-8386-49d0-a416-9228755b0a65', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '64fecadc-2613-4e74-911d-c2c11047d4ee', 'Tiramisú', '',
            '', 28, 'dulces', '64fecadc-2613-4e74-911d-c2c11047d4ee', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '64fecadc-2613-4e74-911d-c2c11047d4ee'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '64fecadc-2613-4e74-911d-c2c11047d4ee', 1, 4000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '64fecadc-2613-4e74-911d-c2c11047d4ee' AND version = ver
            AND precio_clp = 4000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '64fecadc-2613-4e74-911d-c2c11047d4ee', ver + 1, 4000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '64fecadc-2613-4e74-911d-c2c11047d4ee', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '805a615b-e935-41e3-a2fc-7f4137ca3441', 'Maamoul', 'Tradicional galleta árabe de masa suave y quebradiza de sémola y mantequilla, espolvoreada con azúcar flor. Relleno a elección: dulce pasta de dátiles o nueces picadas.',
            '', 29, 'dulces', '805a615b-e935-41e3-a2fc-7f4137ca3441', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '805a615b-e935-41e3-a2fc-7f4137ca3441'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '805a615b-e935-41e3-a2fc-7f4137ca3441', 1, 1900, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '805a615b-e935-41e3-a2fc-7f4137ca3441' AND version = ver
            AND precio_clp = 1900 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '805a615b-e935-41e3-a2fc-7f4137ca3441', ver + 1, 1900, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '805a615b-e935-41e3-a2fc-7f4137ca3441', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'c2328f65-4e46-41e6-966a-19e46435a8c2', 'Gomita de narnia', 'Coloridas y deliciosas gomitas con distintos sabores frutales, suaves y llenas de dulzura. Una pequeña aventura de sabores para disfrutar a cualquier hora.',
            '', 30, 'dulces', 'c2328f65-4e46-41e6-966a-19e46435a8c2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'c2328f65-4e46-41e6-966a-19e46435a8c2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'c2328f65-4e46-41e6-966a-19e46435a8c2', 1, 300, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'c2328f65-4e46-41e6-966a-19e46435a8c2' AND version = ver
            AND precio_clp = 300 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'c2328f65-4e46-41e6-966a-19e46435a8c2', ver + 1, 300, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'c2328f65-4e46-41e6-966a-19e46435a8c2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-1', 'Affogato', '2 porciones de helado ahogadas en café.',
            '', 0, 'frios', 'frios-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-1', 1, 4390, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-1' AND version = ver
            AND precio_clp = 4390 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-1', ver + 1, 4390, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-2', 'Helado (1 porción)', 'Chocolate, vainilla, y nuez.',
            '', 1, 'frios', 'frios-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-2', 1, 1890, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-2' AND version = ver
            AND precio_clp = 1890 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-2', ver + 1, 1890, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'frios-2', 'frios-2::v0:salsa-crema-o-galletas', 'Salsa, crema o galletas', 2190, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'frios-2', 'frios-2::v1:melasa-de-granada', 'Melasa de granada', 2340, 1, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-3', 'Café helado', 'Café, leche, 2 porciones de helado con salsa, crema, y galletas.',
            '', 2, 'frios', 'frios-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-3', 1, 3800, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-3' AND version = ver
            AND precio_clp = 3800 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-3', ver + 1, 3800, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-4', 'Frappé', 'Café, leche, hielo y salsa.',
            '', 3, 'frios', 'frios-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-4', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-4' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-4', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-5', 'Ice bombom', 'Leche condensada, hielo, leche, café y canela. También disponible en versión frappé.',
            'Puede ser en versión frappé', 4, 'frios', 'frios-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-5', 1, 3500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-5' AND version = ver
            AND precio_clp = 3500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-5', ver + 1, 3500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-6', 'Milkshake', 'Combinación irresistible de helado o fruta licuada con leche. 
*Sabores de helado*: Vainilla/ Nuez/ Chocolate/ Mocaccino.
*Frutas*: Mango/ Frutilla/ Frambuesa/ Piña
*Con salsa de* Frambuesa/ Caramelo/ Chocolate/ Manjar.',
            '', 5, 'frios', 'frios-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-6', 1, 3990, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-6' AND version = ver
            AND precio_clp = 3990 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-6', ver + 1, 3990, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-7', 'Milkshake pie de limón', '',
            '', 6, 'frios', 'frios-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-7', 1, 3490, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-7' AND version = ver
            AND precio_clp = 3490 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-7', ver + 1, 3490, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-8', 'Honey lemon', 'Miel, jugo de limón, soda.',
            '', 7, 'frios', 'frios-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-8', 1, 2600, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-8' AND version = ver
            AND precio_clp = 2600 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-8', ver + 1, 2600, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-9', 'Ice coffe', 'Café americano y hielo.',
            '', 8, 'frios', 'frios-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-9', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-9' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-9', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-10', 'Ice latte', 'Café, leche y hielo.',
            '', 9, 'frios', 'frios-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-10', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-10' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-10', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-11', 'Capuccino ice', 'Café, leche y hielo.',
            '', 10, 'frios', 'frios-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-11', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-11' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-11', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'frios-11', 'frios-11::v0:esencia', 'Esencia', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-12', 'Mocaccino ice', 'Café, chocolate, leche y hielo.',
            '', 11, 'frios', 'frios-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-12', 1, 3500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-12' AND version = ver
            AND precio_clp = 3500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-12', ver + 1, 3500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'frios-13', 'Jugos frutales', 'Frutilla, frambuesa, piña y mango',
            '', 12, 'frios', 'frios-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'frios-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'frios-13', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'frios-13' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'frios-13', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'frios-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '3cce7e63-2b38-4267-9c47-088c9bb9540b', 'Iced matcha', '450 ml de auténtico matcha, leche fría y hielo. Una bebida ligera, antioxidante y refrescante.',
            '', 13, 'frios', '3cce7e63-2b38-4267-9c47-088c9bb9540b', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '3cce7e63-2b38-4267-9c47-088c9bb9540b'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '3cce7e63-2b38-4267-9c47-088c9bb9540b', 1, 4500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '3cce7e63-2b38-4267-9c47-088c9bb9540b' AND version = ver
            AND precio_clp = 4500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '3cce7e63-2b38-4267-9c47-088c9bb9540b', ver + 1, 4500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '3cce7e63-2b38-4267-9c47-088c9bb9540b', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '5793e5ce-4767-4086-b4c3-fe82bf87622e', 'Sahlep', 'Cremosa bebida tradicional turca a base de leche, harina de orquídea y un sutil toque de canela. Pídela fría o caliente.',
            '', 14, 'frios', '5793e5ce-4767-4086-b4c3-fe82bf87622e', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '5793e5ce-4767-4086-b4c3-fe82bf87622e'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '5793e5ce-4767-4086-b4c3-fe82bf87622e', 1, 3390, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '5793e5ce-4767-4086-b4c3-fe82bf87622e' AND version = ver
            AND precio_clp = 3390 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '5793e5ce-4767-4086-b4c3-fe82bf87622e', ver + 1, 3390, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '5793e5ce-4767-4086-b4c3-fe82bf87622e', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'c8b9fa3f-15ae-4330-8baf-74390ed09b88', 'Iced tea', 'Consulta por las variedades disponibles',
            '', 15, 'frios', 'c8b9fa3f-15ae-4330-8baf-74390ed09b88', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'c8b9fa3f-15ae-4330-8baf-74390ed09b88'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'c8b9fa3f-15ae-4330-8baf-74390ed09b88', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'c8b9fa3f-15ae-4330-8baf-74390ed09b88' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'c8b9fa3f-15ae-4330-8baf-74390ed09b88', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'c8b9fa3f-15ae-4330-8baf-74390ed09b88', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'c8b9fa3f-15ae-4330-8baf-74390ed09b88', 'c8b9fa3f-15ae-4330-8baf-74390ed09b88::v0:endulzado-con-miel', 'Endulzado con miel', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'd1c7465d-85f3-4b8c-8719-550d3df3dd8f', 'Iced matcha berries', '450 ml de puro contraste. Una base dulce de frutos rojos cubierta con leche fría y nuestro matcha. El equilibrio perfecto entre lo frutal y lo herbal.',
            '', 16, 'frios', 'd1c7465d-85f3-4b8c-8719-550d3df3dd8f', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'd1c7465d-85f3-4b8c-8719-550d3df3dd8f'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'd1c7465d-85f3-4b8c-8719-550d3df3dd8f', 1, 4990, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'd1c7465d-85f3-4b8c-8719-550d3df3dd8f' AND version = ver
            AND precio_clp = 4990 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'd1c7465d-85f3-4b8c-8719-550d3df3dd8f', ver + 1, 4990, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'd1c7465d-85f3-4b8c-8719-550d3df3dd8f', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'da4ac498-33f4-447d-8e62-448873923f4e', 'Iced tea árabe', 'Té rojo helado con maramie, salvia común en la región de Palestina. Es un arbusto  muy aromático de hojas verde grisáceas. Tradicionalmente se consume en infusiones para aliviar dolores estomacales, mejorar la digestión y regular el azúcar en la sangre.',
            '', 17, 'frios', 'da4ac498-33f4-447d-8e62-448873923f4e', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'da4ac498-33f4-447d-8e62-448873923f4e'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'da4ac498-33f4-447d-8e62-448873923f4e', 1, 3200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'da4ac498-33f4-447d-8e62-448873923f4e' AND version = ver
            AND precio_clp = 3200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'da4ac498-33f4-447d-8e62-448873923f4e', ver + 1, 3200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'da4ac498-33f4-447d-8e62-448873923f4e', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'da4ac498-33f4-447d-8e62-448873923f4e', 'da4ac498-33f4-447d-8e62-448873923f4e::v0:endulzado-con-miel', 'Endulzado con miel', 3700, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fead7d54-35f7-4d94-b5f9-2651e42b2133', 'Limonada menta jengibre', '',
            '', 18, 'frios', 'fead7d54-35f7-4d94-b5f9-2651e42b2133', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fead7d54-35f7-4d94-b5f9-2651e42b2133'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fead7d54-35f7-4d94-b5f9-2651e42b2133', 1, 2600, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fead7d54-35f7-4d94-b5f9-2651e42b2133' AND version = ver
            AND precio_clp = 2600 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fead7d54-35f7-4d94-b5f9-2651e42b2133', ver + 1, 2600, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fead7d54-35f7-4d94-b5f9-2651e42b2133', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-1', 'Espresso', '',
            '', 0, 'calientes', 'calientes-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-1', 1, 1900, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-1' AND version = ver
            AND precio_clp = 1900 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-1', ver + 1, 1900, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-2', 'Espresso doble', '',
            '', 1, 'calientes', 'calientes-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-2', 1, 2400, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-2' AND version = ver
            AND precio_clp = 2400 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-2', ver + 1, 2400, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-3', 'Café americano', '',
            '', 2, 'calientes', 'calientes-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-3', 1, 1900, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-3' AND version = ver
            AND precio_clp = 1900 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-3', ver + 1, 1900, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-4', 'Café turco', 'De cardamomo, o tradicional',
            '', 3, 'calientes', 'calientes-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-4', 1, 2200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-4' AND version = ver
            AND precio_clp = 2200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-4', ver + 1, 2200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-5', 'Mocaccino', '',
            '', 4, 'calientes', 'calientes-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-5', 1, 2700, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-5' AND version = ver
            AND precio_clp = 2700 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-5', ver + 1, 2700, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-6', 'Mocaccino grande', '',
            '', 5, 'calientes', 'calientes-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-6', 1, 3500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-6' AND version = ver
            AND precio_clp = 3500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-6', ver + 1, 3500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-7', 'Chai latte', '',
            '', 6, 'calientes', 'calientes-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-7', 1, 2300, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-7' AND version = ver
            AND precio_clp = 2300 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-7', ver + 1, 2300, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-8', 'Chai latte grande', '',
            '', 7, 'calientes', 'calientes-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-8', 1, 2700, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-8' AND version = ver
            AND precio_clp = 2700 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-8', ver + 1, 2700, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-9', 'Tahini latte', 'Salsa de sésamo, pistacho y manjar.',
            '', 8, 'calientes', 'calientes-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-9', 1, 4300, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-9' AND version = ver
            AND precio_clp = 4300 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-9', ver + 1, 4300, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-10', 'Sésamo moka', 'Salsa de sésamo, pistacho y chocolate.',
            '', 9, 'calientes', 'calientes-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-10', 1, 4300, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-10' AND version = ver
            AND precio_clp = 4300 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-10', ver + 1, 4300, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-11', 'Café bombom', 'Café espresso y leche condensada.',
            '', 10, 'calientes', 'calientes-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-11', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-11' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-11', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-12', 'Latte', '',
            '', 11, 'calientes', 'calientes-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-12', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-12' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-12', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-13', 'Latte grande', '',
            '', 12, 'calientes', 'calientes-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-13', 1, 3200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-13' AND version = ver
            AND precio_clp = 3200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-13', ver + 1, 3200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-14', 'Chocolate caliente', '',
            '', 13, 'calientes', 'calientes-14', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-14'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-14', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-14' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-14', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-14', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'calientes-14', 'calientes-14::v0:con-menta', 'Con menta', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-15', 'Chocolate caliente grande', '',
            '', 14, 'calientes', 'calientes-15', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-15'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-15', 1, 3500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-15' AND version = ver
            AND precio_clp = 3500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-15', ver + 1, 3500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-15', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'calientes-15', 'calientes-15::v0:con-menta', 'Con menta', 4000, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-16', 'Té árabe', 'Té rojo con maramie, salvia común en la región de Palestina. Es un arbusto  muy aromático de hojas verde grisáceas. Tradicionalmente se consume para aliviar dolores estomacales, mejorar la digestión y regular el azúcar en la sangre.',
            '', 15, 'calientes', 'calientes-16', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-16'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-16', 1, 2200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-16' AND version = ver
            AND precio_clp = 2200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-16', ver + 1, 2200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-16', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-17', 'Té cortado', '',
            '', 16, 'calientes', 'calientes-17', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-17'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-17', 1, 1800, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-17' AND version = ver
            AND precio_clp = 1800 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-17', ver + 1, 1800, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-17', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-18', 'Té Akbar variedades', '',
            '', 17, 'calientes', 'calientes-18', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-18'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-18', 1, 1500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-18' AND version = ver
            AND precio_clp = 1500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-18', ver + 1, 1500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-18', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-19', 'Té matcha', '',
            '', 18, 'calientes', 'calientes-19', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-19'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-19', 1, 3490, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-19' AND version = ver
            AND precio_clp = 3490 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-19', ver + 1, 3490, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-19', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'calientes-19', 'calientes-19::v0:con-leche', 'Con leche', 3990, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'calientes-19', 'calientes-19::v1:con-pistacho-y-leche', 'Con pistacho y leche', 4990, 1, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-20', 'Caramel tea latte', 'Té de caramelo, esencia de caramelo y leche.',
            '', 19, 'calientes', 'calientes-20', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-20'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-20', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-20' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-20', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-20', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-21', 'Café cortado', '',
            '', 20, 'calientes', 'calientes-21', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-21'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-21', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-21' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-21', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-21', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-22', 'Café cortado grande', '',
            '', 21, 'calientes', 'calientes-22', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-22'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-22', 1, 3200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-22' AND version = ver
            AND precio_clp = 3200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-22', ver + 1, 3200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-22', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-23', 'Capuccino', '',
            '', 22, 'calientes', 'calientes-23', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-23'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-23', 1, 2200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-23' AND version = ver
            AND precio_clp = 2200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-23', ver + 1, 2200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-23', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-24', 'Capuccino grande', '',
            '', 23, 'calientes', 'calientes-24', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-24'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-24', 1, 3200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-24' AND version = ver
            AND precio_clp = 3200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-24', ver + 1, 3200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-24', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-25', 'Capuccino vainilla', 'Vainilla intercambiable por irish cream, avellana, caramelo, canela o menta.',
            '', 24, 'calientes', 'calientes-25', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-25'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-25', 1, 2700, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-25' AND version = ver
            AND precio_clp = 2700 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-25', ver + 1, 2700, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-25', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'calientes-26', 'Capuccino vainilla grande', 'Vainilla intercambiable por irish cream, avellana, caramelo, canela o menta.',
            '', 25, 'calientes', 'calientes-26', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'calientes-26'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'calientes-26', 1, 3500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'calientes-26' AND version = ver
            AND precio_clp = 3500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'calientes-26', ver + 1, 3500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'calientes-26', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '214947c4-7d06-4dc3-882d-6aa5fdcb610c', 'Sahlep', 'Cremosa bebida tradicional turca a base de leche, harina de orquídea y un sutil toque de canela. Pídela fría o caliente.',
            '', 26, 'calientes', '214947c4-7d06-4dc3-882d-6aa5fdcb610c', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '214947c4-7d06-4dc3-882d-6aa5fdcb610c'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '214947c4-7d06-4dc3-882d-6aa5fdcb610c', 1, 3390, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '214947c4-7d06-4dc3-882d-6aa5fdcb610c' AND version = ver
            AND precio_clp = 3390 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '214947c4-7d06-4dc3-882d-6aa5fdcb610c', ver + 1, 3390, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '214947c4-7d06-4dc3-882d-6aa5fdcb610c', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '4e6b45d1-2221-430b-887c-741decd59ebe', 'Americano doble', '',
            '', 27, 'calientes', '4e6b45d1-2221-430b-887c-741decd59ebe', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '4e6b45d1-2221-430b-887c-741decd59ebe'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '4e6b45d1-2221-430b-887c-741decd59ebe', 1, 2400, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '4e6b45d1-2221-430b-887c-741decd59ebe' AND version = ver
            AND precio_clp = 2400 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '4e6b45d1-2221-430b-887c-741decd59ebe', ver + 1, 2400, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '4e6b45d1-2221-430b-887c-741decd59ebe', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'cfb01d41-e06a-4cc3-ba6e-23bb506ca556', 'Café palestino de Belén', 'Traído directamente de Belén. De molienda extrafina y sabor robusto, ofrece una experiencia intensa y de gran cuerpo en taza pequeña.',
            '', 28, 'calientes', 'cfb01d41-e06a-4cc3-ba6e-23bb506ca556', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'cfb01d41-e06a-4cc3-ba6e-23bb506ca556'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'cfb01d41-e06a-4cc3-ba6e-23bb506ca556', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'cfb01d41-e06a-4cc3-ba6e-23bb506ca556' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'cfb01d41-e06a-4cc3-ba6e-23bb506ca556', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'cfb01d41-e06a-4cc3-ba6e-23bb506ca556', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'dulces-17', 'Halawa 375 gramos', 'Pistacho, cardamomo, avellana y chocolate',
            '', 0, 'para-llevar', 'dulces-17', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'dulces-17'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'dulces-17', 1, 6300, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'dulces-17' AND version = ver
            AND precio_clp = 6300 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'dulces-17', ver + 1, 6300, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'dulces-17', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '09b3991b-a6dd-4366-8e4b-fb2e7695ee4a', 'Zatar', 'Tomillo, sésamo tostado y zumaque en una mezcla aromática que sabe a hogar.
Ideal con aceite de oliva y pan pita, o sobre huevos, palta, carnes y verduras.',
            '', 1, 'para-llevar', '09b3991b-a6dd-4366-8e4b-fb2e7695ee4a', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '09b3991b-a6dd-4366-8e4b-fb2e7695ee4a'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '09b3991b-a6dd-4366-8e4b-fb2e7695ee4a', 1, 7290, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '09b3991b-a6dd-4366-8e4b-fb2e7695ee4a' AND version = ver
            AND precio_clp = 7290 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '09b3991b-a6dd-4366-8e4b-fb2e7695ee4a', ver + 1, 7290, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '09b3991b-a6dd-4366-8e4b-fb2e7695ee4a', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '11836521-d933-4e24-b9d3-778b3bc2daf3', 'Sahlep con canela', 'Bebida tradicional árabe, postre cremoso de invierno y verano, compuesto de harina de orquídea silvestre combinada con leche o agua, además de agua de rosas y canela.',
            '', 2, 'para-llevar', '11836521-d933-4e24-b9d3-778b3bc2daf3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '11836521-d933-4e24-b9d3-778b3bc2daf3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '11836521-d933-4e24-b9d3-778b3bc2daf3', 1, 6000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '11836521-d933-4e24-b9d3-778b3bc2daf3' AND version = ver
            AND precio_clp = 6000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '11836521-d933-4e24-b9d3-778b3bc2daf3', ver + 1, 6000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '11836521-d933-4e24-b9d3-778b3bc2daf3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '20e51465-8ce0-4645-b537-5cf5e9eb6191', 'Bolsa de Sumac', '',
            '', 3, 'para-llevar', '20e51465-8ce0-4645-b537-5cf5e9eb6191', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '20e51465-8ce0-4645-b537-5cf5e9eb6191'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '20e51465-8ce0-4645-b537-5cf5e9eb6191', 1, 1200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '20e51465-8ce0-4645-b537-5cf5e9eb6191' AND version = ver
            AND precio_clp = 1200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '20e51465-8ce0-4645-b537-5cf5e9eb6191', ver + 1, 1200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '20e51465-8ce0-4645-b537-5cf5e9eb6191', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '2a9efd26-6ae2-4ef4-bb19-1abb65420eaa', 'Caja Gomitas de Narnia Sabor Granada Pistacho 350g', '',
            '', 4, 'para-llevar', '2a9efd26-6ae2-4ef4-bb19-1abb65420eaa', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '2a9efd26-6ae2-4ef4-bb19-1abb65420eaa'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '2a9efd26-6ae2-4ef4-bb19-1abb65420eaa', 1, 7800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '2a9efd26-6ae2-4ef4-bb19-1abb65420eaa' AND version = ver
            AND precio_clp = 7800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '2a9efd26-6ae2-4ef4-bb19-1abb65420eaa', ver + 1, 7800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '2a9efd26-6ae2-4ef4-bb19-1abb65420eaa', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '2ca80d3a-bd63-44a7-bbb8-8b2e3f6ad1b9', 'Chocolate en Polvo', '',
            '', 5, 'para-llevar', '2ca80d3a-bd63-44a7-bbb8-8b2e3f6ad1b9', FALSE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '2ca80d3a-bd63-44a7-bbb8-8b2e3f6ad1b9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '2ca80d3a-bd63-44a7-bbb8-8b2e3f6ad1b9', 1, 6490, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '2ca80d3a-bd63-44a7-bbb8-8b2e3f6ad1b9' AND version = ver
            AND precio_clp = 6490 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '2ca80d3a-bd63-44a7-bbb8-8b2e3f6ad1b9', ver + 1, 6490, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;
      DELETE FROM carta_sucursal WHERE empresa_id = emp AND sucursal_id = suc AND producto_id = '2ca80d3a-bd63-44a7-bbb8-8b2e3f6ad1b9';

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '33b00870-3839-4414-939f-c7705dac4a91', 'Esencia de agua de rosas', 'Extracto floral de aroma suave y auténtico, imprescindible para aromatizar postres árabes, bebidas calientes y preparaciones dulces.',
            '', 6, 'para-llevar', '33b00870-3839-4414-939f-c7705dac4a91', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '33b00870-3839-4414-939f-c7705dac4a91'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '33b00870-3839-4414-939f-c7705dac4a91', 1, 3490, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '33b00870-3839-4414-939f-c7705dac4a91' AND version = ver
            AND precio_clp = 3490 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '33b00870-3839-4414-939f-c7705dac4a91', ver + 1, 3490, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '33b00870-3839-4414-939f-c7705dac4a91', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '38929585-4f9f-4c58-9544-57ce7fc997b4', 'Té Dogus de Manzana', '',
            '', 7, 'para-llevar', '38929585-4f9f-4c58-9544-57ce7fc997b4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '38929585-4f9f-4c58-9544-57ce7fc997b4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '38929585-4f9f-4c58-9544-57ce7fc997b4', 1, 4250, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '38929585-4f9f-4c58-9544-57ce7fc997b4' AND version = ver
            AND precio_clp = 4250 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '38929585-4f9f-4c58-9544-57ce7fc997b4', ver + 1, 4250, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '38929585-4f9f-4c58-9544-57ce7fc997b4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '4413e56e-63d3-4b9d-8809-1249f2218d38', 'Café Árabe Cardamomo 800g', '',
            '', 8, 'para-llevar', '4413e56e-63d3-4b9d-8809-1249f2218d38', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '4413e56e-63d3-4b9d-8809-1249f2218d38'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '4413e56e-63d3-4b9d-8809-1249f2218d38', 1, 8990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '4413e56e-63d3-4b9d-8809-1249f2218d38' AND version = ver
            AND precio_clp = 8990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '4413e56e-63d3-4b9d-8809-1249f2218d38', ver + 1, 8990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '4413e56e-63d3-4b9d-8809-1249f2218d38', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '4acfea81-0552-4188-8e37-25d6c8eccf2b', 'Aceitunas Grilladas', 'Estilo palestino, 310 gramos',
            '', 9, 'para-llevar', '4acfea81-0552-4188-8e37-25d6c8eccf2b', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '4acfea81-0552-4188-8e37-25d6c8eccf2b'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '4acfea81-0552-4188-8e37-25d6c8eccf2b', 1, 5200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '4acfea81-0552-4188-8e37-25d6c8eccf2b' AND version = ver
            AND precio_clp = 5200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '4acfea81-0552-4188-8e37-25d6c8eccf2b', ver + 1, 5200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '4acfea81-0552-4188-8e37-25d6c8eccf2b', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '50a4f4b2-7d23-4c86-87fd-05e4c4bebadc', 'Caja de Té akbar de Limón y Lima', '',
            '', 10, 'para-llevar', '50a4f4b2-7d23-4c86-87fd-05e4c4bebadc', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '50a4f4b2-7d23-4c86-87fd-05e4c4bebadc'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '50a4f4b2-7d23-4c86-87fd-05e4c4bebadc', 1, 6000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '50a4f4b2-7d23-4c86-87fd-05e4c4bebadc' AND version = ver
            AND precio_clp = 6000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '50a4f4b2-7d23-4c86-87fd-05e4c4bebadc', ver + 1, 6000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '50a4f4b2-7d23-4c86-87fd-05e4c4bebadc', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '560ac534-0f19-4871-a576-91d03a1f5a3f', 'Mermelada de rosas', 'Delicada mermelada artesanal elaborada con pétalos de rosa seleccionados. Presentación en frasco de 380 g, ideal para acompañar tostadas, scones o quesos suaves.',
            '', 11, 'para-llevar', '560ac534-0f19-4871-a576-91d03a1f5a3f', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '560ac534-0f19-4871-a576-91d03a1f5a3f'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '560ac534-0f19-4871-a576-91d03a1f5a3f', 1, 5200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '560ac534-0f19-4871-a576-91d03a1f5a3f' AND version = ver
            AND precio_clp = 5200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '560ac534-0f19-4871-a576-91d03a1f5a3f', ver + 1, 5200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '560ac534-0f19-4871-a576-91d03a1f5a3f', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '56372cca-e1ba-4465-aa2e-2b60fd48d261', 'Hierba Maramie', '',
            '', 12, 'para-llevar', '56372cca-e1ba-4465-aa2e-2b60fd48d261', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '56372cca-e1ba-4465-aa2e-2b60fd48d261'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '56372cca-e1ba-4465-aa2e-2b60fd48d261', 1, 2990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '56372cca-e1ba-4465-aa2e-2b60fd48d261' AND version = ver
            AND precio_clp = 2990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '56372cca-e1ba-4465-aa2e-2b60fd48d261', ver + 1, 2990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '56372cca-e1ba-4465-aa2e-2b60fd48d261', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '57bfa0c7-faa9-4b08-b2df-b63268468e6f', 'Tahini', 'Pasta cremosa de semillas de sésamo tostadas, de textura aterciopelada y sabor profundo. Ideal tanto para dar un toque auténtico a ensaladas árabes como para elaborar postres.',
            '', 13, 'para-llevar', '57bfa0c7-faa9-4b08-b2df-b63268468e6f', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '57bfa0c7-faa9-4b08-b2df-b63268468e6f'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '57bfa0c7-faa9-4b08-b2df-b63268468e6f', 1, 9000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '57bfa0c7-faa9-4b08-b2df-b63268468e6f' AND version = ver
            AND precio_clp = 9000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '57bfa0c7-faa9-4b08-b2df-b63268468e6f', ver + 1, 9000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '57bfa0c7-faa9-4b08-b2df-b63268468e6f', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '5954bf7c-c31e-4f5a-9b6f-3d2e7a70d6af', 'Hojas de parra rellenas', 'Hojas de parra rellenas de una sabrosa mezcla de arroz, hierbas aromáticas, un toque de limón y aceite de oliva virgen extra.',
            '', 14, 'para-llevar', '5954bf7c-c31e-4f5a-9b6f-3d2e7a70d6af', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '5954bf7c-c31e-4f5a-9b6f-3d2e7a70d6af'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '5954bf7c-c31e-4f5a-9b6f-3d2e7a70d6af', 1, 17000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '5954bf7c-c31e-4f5a-9b6f-3d2e7a70d6af' AND version = ver
            AND precio_clp = 17000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '5954bf7c-c31e-4f5a-9b6f-3d2e7a70d6af', ver + 1, 17000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '5954bf7c-c31e-4f5a-9b6f-3d2e7a70d6af', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '599a785c-e5eb-48f7-b275-80520da4cdc7', 'Caja Akbar Té Verde', '',
            '', 15, 'para-llevar', '599a785c-e5eb-48f7-b275-80520da4cdc7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '599a785c-e5eb-48f7-b275-80520da4cdc7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '599a785c-e5eb-48f7-b275-80520da4cdc7', 1, 6000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '599a785c-e5eb-48f7-b275-80520da4cdc7' AND version = ver
            AND precio_clp = 6000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '599a785c-e5eb-48f7-b275-80520da4cdc7', ver + 1, 6000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '599a785c-e5eb-48f7-b275-80520da4cdc7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '6824ca9b-d474-40d8-95c5-904fac56765f', 'Makdus 650g', 'Berenjena árabe en aceite de oliva y nueces',
            '', 16, 'para-llevar', '6824ca9b-d474-40d8-95c5-904fac56765f', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '6824ca9b-d474-40d8-95c5-904fac56765f'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '6824ca9b-d474-40d8-95c5-904fac56765f', 1, 8490, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '6824ca9b-d474-40d8-95c5-904fac56765f' AND version = ver
            AND precio_clp = 8490 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '6824ca9b-d474-40d8-95c5-904fac56765f', ver + 1, 8490, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '6824ca9b-d474-40d8-95c5-904fac56765f', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '6c0e06a1-cb9e-4b48-823b-8df5423b456d', 'Caja Gomitas de Narnia Sabor Cherry Berry 250g', '',
            '', 17, 'para-llevar', '6c0e06a1-cb9e-4b48-823b-8df5423b456d', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '6c0e06a1-cb9e-4b48-823b-8df5423b456d'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '6c0e06a1-cb9e-4b48-823b-8df5423b456d', 1, 4800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '6c0e06a1-cb9e-4b48-823b-8df5423b456d' AND version = ver
            AND precio_clp = 4800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '6c0e06a1-cb9e-4b48-823b-8df5423b456d', ver + 1, 4800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '6c0e06a1-cb9e-4b48-823b-8df5423b456d', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '72efadf3-3902-4333-bb63-92b70d0c6bf1', 'Aceitunas negras', 'Carnosas y de sabor intenso y ligeramente salado. Ideales para tablas de picoteo, ensaladas y pizzas. Formato: 400 gramos.',
            '', 18, 'para-llevar', '72efadf3-3902-4333-bb63-92b70d0c6bf1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '72efadf3-3902-4333-bb63-92b70d0c6bf1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '72efadf3-3902-4333-bb63-92b70d0c6bf1', 1, 7500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '72efadf3-3902-4333-bb63-92b70d0c6bf1' AND version = ver
            AND precio_clp = 7500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '72efadf3-3902-4333-bb63-92b70d0c6bf1', ver + 1, 7500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '72efadf3-3902-4333-bb63-92b70d0c6bf1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '7645dc4b-7a71-4fed-b4b8-6482a617ae64', 'Caja de Dulces Árabes Surtidos', '10 dulces tradicionales de distintas variedades',
            '', 19, 'para-llevar', '7645dc4b-7a71-4fed-b4b8-6482a617ae64', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '7645dc4b-7a71-4fed-b4b8-6482a617ae64'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '7645dc4b-7a71-4fed-b4b8-6482a617ae64', 1, 10000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '7645dc4b-7a71-4fed-b4b8-6482a617ae64' AND version = ver
            AND precio_clp = 10000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '7645dc4b-7a71-4fed-b4b8-6482a617ae64', ver + 1, 10000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '7645dc4b-7a71-4fed-b4b8-6482a617ae64', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '76ca6d54-ee87-4b68-9de3-e82cf39fa372', 'Aceitunas grilladas', 'Estilo palestino, 600 g',
            '', 20, 'para-llevar', '76ca6d54-ee87-4b68-9de3-e82cf39fa372', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '76ca6d54-ee87-4b68-9de3-e82cf39fa372'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '76ca6d54-ee87-4b68-9de3-e82cf39fa372', 1, 8500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '76ca6d54-ee87-4b68-9de3-e82cf39fa372' AND version = ver
            AND precio_clp = 8500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '76ca6d54-ee87-4b68-9de3-e82cf39fa372', ver + 1, 8500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '76ca6d54-ee87-4b68-9de3-e82cf39fa372', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '89fb752e-f9f8-4356-a9ba-cdc7a67c9190', 'Té Dogus de Piña', '',
            '', 21, 'para-llevar', '89fb752e-f9f8-4356-a9ba-cdc7a67c9190', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '89fb752e-f9f8-4356-a9ba-cdc7a67c9190'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '89fb752e-f9f8-4356-a9ba-cdc7a67c9190', 1, 4250, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '89fb752e-f9f8-4356-a9ba-cdc7a67c9190' AND version = ver
            AND precio_clp = 4250 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '89fb752e-f9f8-4356-a9ba-cdc7a67c9190', ver + 1, 4250, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '89fb752e-f9f8-4356-a9ba-cdc7a67c9190', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '92977acc-04d2-4745-99c8-a6a09516ce6f', 'Agua de rosas corporal', 'Bruma natural hidratante y tonificante que refresca, calma y suaviza la piel con un delicado aroma floral.',
            '', 22, 'para-llevar', '92977acc-04d2-4745-99c8-a6a09516ce6f', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '92977acc-04d2-4745-99c8-a6a09516ce6f'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '92977acc-04d2-4745-99c8-a6a09516ce6f', 1, 4500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '92977acc-04d2-4745-99c8-a6a09516ce6f' AND version = ver
            AND precio_clp = 4500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '92977acc-04d2-4745-99c8-a6a09516ce6f', ver + 1, 4500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '92977acc-04d2-4745-99c8-a6a09516ce6f', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'a00fea85-b215-4440-b734-a6a67f3b76cf', 'Arroz Basmati', '',
            '', 23, 'para-llevar', 'a00fea85-b215-4440-b734-a6a67f3b76cf', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'a00fea85-b215-4440-b734-a6a67f3b76cf'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'a00fea85-b215-4440-b734-a6a67f3b76cf', 1, 5000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'a00fea85-b215-4440-b734-a6a67f3b76cf' AND version = ver
            AND precio_clp = 5000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'a00fea85-b215-4440-b734-a6a67f3b76cf', ver + 1, 5000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'a00fea85-b215-4440-b734-a6a67f3b76cf', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'a7974e2f-687b-4380-ab91-7dd2c9beda78', 'Aliños Chiken y Meat', '',
            '', 24, 'para-llevar', 'a7974e2f-687b-4380-ab91-7dd2c9beda78', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'a7974e2f-687b-4380-ab91-7dd2c9beda78'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'a7974e2f-687b-4380-ab91-7dd2c9beda78', 1, 3390, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'a7974e2f-687b-4380-ab91-7dd2c9beda78' AND version = ver
            AND precio_clp = 3390 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'a7974e2f-687b-4380-ab91-7dd2c9beda78', ver + 1, 3390, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'a7974e2f-687b-4380-ab91-7dd2c9beda78', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'aa40c2b5-2430-42da-a7e8-670269bfb43c', 'Aceitunas con pimiento', 'Aceitunas verdes carnosas rellenas con pimiento rojo dulce al estilo árabe. Ideales para picoteos y ensaladas. Formato: 400 gramos.',
            '', 25, 'para-llevar', 'aa40c2b5-2430-42da-a7e8-670269bfb43c', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'aa40c2b5-2430-42da-a7e8-670269bfb43c'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'aa40c2b5-2430-42da-a7e8-670269bfb43c', 1, 8990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'aa40c2b5-2430-42da-a7e8-670269bfb43c' AND version = ver
            AND precio_clp = 8990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'aa40c2b5-2430-42da-a7e8-670269bfb43c', ver + 1, 8990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'aa40c2b5-2430-42da-a7e8-670269bfb43c', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'b1b2ee8b-1ca1-4864-9c44-631b9770ae8d', 'Café Árabe Tradicional de Moka 800g', '',
            '', 26, 'para-llevar', 'b1b2ee8b-1ca1-4864-9c44-631b9770ae8d', FALSE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'b1b2ee8b-1ca1-4864-9c44-631b9770ae8d'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'b1b2ee8b-1ca1-4864-9c44-631b9770ae8d', 1, 8990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'b1b2ee8b-1ca1-4864-9c44-631b9770ae8d' AND version = ver
            AND precio_clp = 8990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'b1b2ee8b-1ca1-4864-9c44-631b9770ae8d', ver + 1, 8990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;
      DELETE FROM carta_sucursal WHERE empresa_id = emp AND sucursal_id = suc AND producto_id = 'b1b2ee8b-1ca1-4864-9c44-631b9770ae8d';

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'c7fecd2b-b17d-4b8c-a482-dcd118f47798', 'Sameh vegetal (mantequilla vegetal)', 'Hecha de aceite de palma, sirve para preparaciones dulces o saladas .',
            '', 27, 'para-llevar', 'c7fecd2b-b17d-4b8c-a482-dcd118f47798', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'c7fecd2b-b17d-4b8c-a482-dcd118f47798'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'c7fecd2b-b17d-4b8c-a482-dcd118f47798', 1, 5950, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'c7fecd2b-b17d-4b8c-a482-dcd118f47798' AND version = ver
            AND precio_clp = 5950 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'c7fecd2b-b17d-4b8c-a482-dcd118f47798', ver + 1, 5950, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'c7fecd2b-b17d-4b8c-a482-dcd118f47798', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'c93d2693-2e7e-4ffc-8d8c-cd38463923e0', 'Café Árabe 800g', '',
            '', 28, 'para-llevar', 'c93d2693-2e7e-4ffc-8d8c-cd38463923e0', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'c93d2693-2e7e-4ffc-8d8c-cd38463923e0'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'c93d2693-2e7e-4ffc-8d8c-cd38463923e0', 1, 8990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'c93d2693-2e7e-4ffc-8d8c-cd38463923e0' AND version = ver
            AND precio_clp = 8990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'c93d2693-2e7e-4ffc-8d8c-cd38463923e0', ver + 1, 8990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'c93d2693-2e7e-4ffc-8d8c-cd38463923e0', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'cf3d8167-766e-4cdc-b10b-6f3d67526acf', 'Mlokhied', 'Planta herbácea conocida en español como yute comestible, para preparar como guiso de mlokhied con carne de res o pollo acompañada de arroz árabe y un toque de limón.',
            '', 29, 'para-llevar', 'cf3d8167-766e-4cdc-b10b-6f3d67526acf', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'cf3d8167-766e-4cdc-b10b-6f3d67526acf'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'cf3d8167-766e-4cdc-b10b-6f3d67526acf', 1, 6990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'cf3d8167-766e-4cdc-b10b-6f3d67526acf' AND version = ver
            AND precio_clp = 6990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'cf3d8167-766e-4cdc-b10b-6f3d67526acf', ver + 1, 6990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'cf3d8167-766e-4cdc-b10b-6f3d67526acf', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'e68c9b01-0f4c-4e97-a3cd-9869b8159df9', 'Jabón de olivo', 'Jabón tradicional rico en aceite de oliva que limpia suavemente, nutre e hidrata la piel dejándola tersa y protegida.',
            '', 30, 'para-llevar', 'e68c9b01-0f4c-4e97-a3cd-9869b8159df9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'e68c9b01-0f4c-4e97-a3cd-9869b8159df9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'e68c9b01-0f4c-4e97-a3cd-9869b8159df9', 1, 4500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'e68c9b01-0f4c-4e97-a3cd-9869b8159df9' AND version = ver
            AND precio_clp = 4500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'e68c9b01-0f4c-4e97-a3cd-9869b8159df9', ver + 1, 4500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'e68c9b01-0f4c-4e97-a3cd-9869b8159df9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'ea0fc9c1-37c2-4595-8fae-f229b1bee106', 'Caja gomitas de coco (350 gr)', '',
            '', 31, 'para-llevar', 'ea0fc9c1-37c2-4595-8fae-f229b1bee106', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'ea0fc9c1-37c2-4595-8fae-f229b1bee106'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'ea0fc9c1-37c2-4595-8fae-f229b1bee106', 1, 7800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'ea0fc9c1-37c2-4595-8fae-f229b1bee106' AND version = ver
            AND precio_clp = 7800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'ea0fc9c1-37c2-4595-8fae-f229b1bee106', ver + 1, 7800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'ea0fc9c1-37c2-4595-8fae-f229b1bee106', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'f03e0a95-8104-4028-89f8-1053ee83ba61', 'Caja Té Dogus de Cereza', '',
            '', 32, 'para-llevar', 'f03e0a95-8104-4028-89f8-1053ee83ba61', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'f03e0a95-8104-4028-89f8-1053ee83ba61'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'f03e0a95-8104-4028-89f8-1053ee83ba61', 1, 4250, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'f03e0a95-8104-4028-89f8-1053ee83ba61' AND version = ver
            AND precio_clp = 4250 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'f03e0a95-8104-4028-89f8-1053ee83ba61', ver + 1, 4250, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'f03e0a95-8104-4028-89f8-1053ee83ba61', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-salado-1', 'Sándwich pizza', 'Pan molde, doble queso, tomate y orégano.',
            '', 0, 'interludio-salado', 'interludio-salado-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-salado-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-salado-1', 1, 2800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-salado-1' AND version = ver
            AND precio_clp = 2800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-salado-1', ver + 1, 2800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-salado-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-salado-2', 'Selladito', 'Pan molde, queso y jamón.',
            '', 1, 'interludio-salado', 'interludio-salado-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-salado-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-salado-2', 1, 1800, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-salado-2' AND version = ver
            AND precio_clp = 1800 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-salado-2', ver + 1, 1800, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-salado-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-salado-3', 'Sándwich árabe', 'Pan semilla, pollo, especias palestinas y doble queso.',
            '', 2, 'interludio-salado', 'interludio-salado-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-salado-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-salado-3', 1, 4000, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-salado-3' AND version = ver
            AND precio_clp = 4000 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-salado-3', ver + 1, 4000, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-salado-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-salado-4', 'Sándwich Avocado', 'Pan semilla, huevo, palta y aceite de oliva.',
            '', 3, 'interludio-salado', 'interludio-salado-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-salado-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-salado-4', 1, 3500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-salado-4' AND version = ver
            AND precio_clp = 3500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-salado-4', ver + 1, 3500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-salado-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-salado-5', 'Fadwich', 'Pan pita, carne con especias, lechuga, tomate y salsa de tahini y yogurt.',
            '', 4, 'interludio-salado', 'interludio-salado-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-salado-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-salado-5', 1, 5990, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-salado-5' AND version = ver
            AND precio_clp = 5990 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-salado-5', ver + 1, 5990, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-salado-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-salado-6', 'Fajita Fadwa', 'Carne con especias árabes, lechuga, tomate, pimiento y salsa de tahini y yogurt.',
            '', 5, 'interludio-salado', 'interludio-salado-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-salado-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-salado-6', 1, 5500, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-salado-6' AND version = ver
            AND precio_clp = 5500 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-salado-6', ver + 1, 5500, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-salado-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-salado-7', 'Fajita palestina', 'Choclo, lechuga, tomate, pollo con especias árabes y salsa árabe.',
            '', 6, 'interludio-salado', 'interludio-salado-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-salado-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-salado-7', 1, 3990, 'cocina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-salado-7' AND version = ver
            AND precio_clp = 3990 AND estacion = 'cocina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-salado-7', ver + 1, 3990, 'cocina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-salado-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-1', 'Café palestino de Belén', '',
            '', 0, 'interludio-cafe', 'interludio-cafe-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-1', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-1' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-1', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-2', 'Café turco', '',
            '', 1, 'interludio-cafe', 'interludio-cafe-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-2', 1, 2200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-2' AND version = ver
            AND precio_clp = 2200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-2', ver + 1, 2200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-3', 'Espresso', '',
            '', 2, 'interludio-cafe', 'interludio-cafe-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-3', 1, 1900, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-3' AND version = ver
            AND precio_clp = 1900 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-3', ver + 1, 1900, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-4', 'Café americano', '',
            '', 3, 'interludio-cafe', 'interludio-cafe-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-4', 1, 1900, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-4' AND version = ver
            AND precio_clp = 1900 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-4', ver + 1, 1900, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-5', 'Café cortado', '',
            '', 4, 'interludio-cafe', 'interludio-cafe-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-5', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-5' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-5', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-5', 'interludio-cafe-5::v0:grande', 'Grande', 3200, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-6', 'Capuchino con esencia', 'Vainilla, Irish Cream, avellana, caramelo, canela o menta.',
            '', 5, 'interludio-cafe', 'interludio-cafe-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-6', 1, 2700, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-6' AND version = ver
            AND precio_clp = 2700 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-6', ver + 1, 2700, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-6', 'interludio-cafe-6::v0:grande', 'Grande', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-7', 'Latte', '',
            '', 6, 'interludio-cafe', 'interludio-cafe-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-7', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-7' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-7', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-7', 'interludio-cafe-7::v0:grande', 'Grande', 3200, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-8', 'Mocaccino', '',
            '', 7, 'interludio-cafe', 'interludio-cafe-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-8', 1, 2700, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-8' AND version = ver
            AND precio_clp = 2700 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-8', ver + 1, 2700, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-8', 'interludio-cafe-8::v0:grande', 'Grande', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-9', 'Café bombom', 'Espresso y leche condensada.',
            '', 8, 'interludio-cafe', 'interludio-cafe-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-9', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-9' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-9', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-10', 'Chai latte', '',
            '', 9, 'interludio-cafe', 'interludio-cafe-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-10', 1, 2300, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-10' AND version = ver
            AND precio_clp = 2300 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-10', ver + 1, 2300, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-10', 'interludio-cafe-10::v0:grande', 'Grande', 2700, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-11', 'Té matcha', '',
            '', 10, 'interludio-cafe', 'interludio-cafe-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-11', 1, 3490, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-11' AND version = ver
            AND precio_clp = 3490 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-11', ver + 1, 3490, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-11', 'interludio-cafe-11::v0:con-leche', 'Con leche', 3990, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-12', 'Té cortado', '',
            '', 11, 'interludio-cafe', 'interludio-cafe-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-12', 1, 1800, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-12' AND version = ver
            AND precio_clp = 1800 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-12', ver + 1, 1800, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-cafe-13', 'Chocolate caliente', '',
            '', 12, 'interludio-cafe', 'interludio-cafe-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-cafe-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-cafe-13', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-cafe-13' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-cafe-13', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-cafe-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-13', 'interludio-cafe-13::v0:grande', 'Grande', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-13', 'interludio-cafe-13::v1:con-menta', 'Con menta', 3500, 1, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-cafe-13', 'interludio-cafe-13::v2:grande-con-menta', 'Grande con menta', 4000, 2, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '95348602-3b32-4cf5-845e-d48293c919b3', 'Americano doble', '',
            '', 13, 'interludio-cafe', '95348602-3b32-4cf5-845e-d48293c919b3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '95348602-3b32-4cf5-845e-d48293c919b3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '95348602-3b32-4cf5-845e-d48293c919b3', 1, 2400, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '95348602-3b32-4cf5-845e-d48293c919b3' AND version = ver
            AND precio_clp = 2400 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '95348602-3b32-4cf5-845e-d48293c919b3', ver + 1, 2400, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '95348602-3b32-4cf5-845e-d48293c919b3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-1', 'Té helado árabe', 'Té rojo helado con maramiyye, salvia común en la región de Palestina.',
            '', 0, 'interludio-frios', 'interludio-frios-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-1', 1, 3200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-1' AND version = ver
            AND precio_clp = 3200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-1', ver + 1, 3200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-frios-1', 'interludio-frios-1::v0:endulzado-con-miel', 'Endulzado con miel', 3700, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-2', 'Té helado de variedades', 'Consulta por las variedades disponibles.',
            '', 1, 'interludio-frios', 'interludio-frios-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-2', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-2' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-2', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-frios-2', 'interludio-frios-2::v0:endulzado-con-miel', 'Endulzado con miel', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-3', 'Affogato', '2 porciones de helado ahogadas en café.',
            '', 2, 'interludio-frios', 'interludio-frios-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-3', 1, 4390, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-3' AND version = ver
            AND precio_clp = 4390 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-3', ver + 1, 4390, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-4', 'Café helado', 'Café, leche, 2 porciones de helado con salsa, crema y galletas.',
            '', 3, 'interludio-frios', 'interludio-frios-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-4', 1, 3800, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-4' AND version = ver
            AND precio_clp = 3800 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-4', ver + 1, 3800, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-5', 'Frappé', 'Café, leche, hielo y salsa.',
            '', 4, 'interludio-frios', 'interludio-frios-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-5', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-5' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-5', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-6', 'Ice bombom', 'Leche condensada, hielo, leche, café y canela.',
            'También disponible en versión frappé.', 5, 'interludio-frios', 'interludio-frios-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-6', 1, 3500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-6' AND version = ver
            AND precio_clp = 3500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-6', ver + 1, 3500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-7', 'Ice coffee', 'Café americano y hielo.',
            '', 6, 'interludio-frios', 'interludio-frios-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-7', 1, 2500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-7' AND version = ver
            AND precio_clp = 2500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-7', ver + 1, 2500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-8', 'Jugos frutales', 'Frutilla, frambuesa, piña y mango.',
            '', 7, 'interludio-frios', 'interludio-frios-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-8', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-8' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-8', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-9', 'Milkshake', 'Helado o fruta licuada con leche. Helados: vainilla, nuez, chocolate o mocaccino. Frutas: mango, frutilla, frambuesa o piña.',
            'Con salsa de frambuesa, caramelo, chocolate o manjar.', 8, 'interludio-frios', 'interludio-frios-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-9', 1, 3990, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-9' AND version = ver
            AND precio_clp = 3990 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-9', ver + 1, 3990, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-10', 'Honey lemon', 'Miel, jugo de limón y soda.',
            '', 9, 'interludio-frios', 'interludio-frios-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-10', 1, 2600, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-10' AND version = ver
            AND precio_clp = 2600 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-10', ver + 1, 2600, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-11', 'Ice latte', 'Café, leche y hielo.',
            '', 10, 'interludio-frios', 'interludio-frios-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-11', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-11' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-11', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-12', 'Capuchino ice', 'Café, leche y hielo.',
            '', 11, 'interludio-frios', 'interludio-frios-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-12', 1, 3000, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-12' AND version = ver
            AND precio_clp = 3000 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-12', ver + 1, 3000, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;


      INSERT INTO producto_variantes (empresa_id, producto_id, id, name, precio_clp, orden, activo)
      VALUES (emp, 'interludio-frios-12', 'interludio-frios-12::v0:con-esencia', 'Con esencia', 3500, 0, true)
      ON CONFLICT (empresa_id, producto_id, id) DO UPDATE SET
        name = EXCLUDED.name, precio_clp = EXCLUDED.precio_clp, orden = EXCLUDED.orden, activo = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-frios-13', 'Mocaccino ice', 'Café, chocolate, leche y hielo.',
            '', 12, 'interludio-frios', 'interludio-frios-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-frios-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-frios-13', 1, 3500, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-frios-13' AND version = ver
            AND precio_clp = 3500 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-frios-13', ver + 1, 3500, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-frios-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-bebidas-1', 'Coca Cola / Sprite', 'Zero o normal.',
            '', 0, 'interludio-bebidas', 'interludio-bebidas-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-bebidas-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-bebidas-1', 1, 1350, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-bebidas-1' AND version = ver
            AND precio_clp = 1350 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-bebidas-1', ver + 1, 1350, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-bebidas-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-bebidas-2', 'Jugo en botella', 'Durazno o naranja.',
            '', 1, 'interludio-bebidas', 'interludio-bebidas-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-bebidas-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-bebidas-2', 1, 1200, 'barra', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-bebidas-2' AND version = ver
            AND precio_clp = 1200 AND estacion = 'barra'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-bebidas-2', ver + 1, 1200, 'barra', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-bebidas-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-1', 'Crumble de manzana', '',
            '', 0, 'interludio-dulces', 'interludio-dulces-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-1', 1, 3500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-1' AND version = ver
            AND precio_clp = 3500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-1', ver + 1, 3500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-2', 'Torta de zanahoria y nuez', '',
            '', 1, 'interludio-dulces', 'interludio-dulces-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-2', 1, 3500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-2' AND version = ver
            AND precio_clp = 3500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-2', ver + 1, 3500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-3', 'Muffin de limón glaseado', '',
            '', 2, 'interludio-dulces', 'interludio-dulces-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-3', 1, 1800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-3' AND version = ver
            AND precio_clp = 1800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-3', ver + 1, 1800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-4', 'Muffin marmoleado', '',
            '', 3, 'interludio-dulces', 'interludio-dulces-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-4', 1, 1500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-4' AND version = ver
            AND precio_clp = 1500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-4', ver + 1, 1500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-5', 'Porción halawa', 'Cardamomo, avellana, pistacho o chocolate.',
            '', 4, 'interludio-dulces', 'interludio-dulces-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-5', 1, 850, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-5' AND version = ver
            AND precio_clp = 850 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-5', ver + 1, 850, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-6', 'Choco Dubai', 'Masa filo, cacao, pasta de pistacho y chips de chocolate.',
            '', 5, 'interludio-dulces', 'interludio-dulces-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-6', 1, 3300, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-6' AND version = ver
            AND precio_clp = 3300 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-6', ver + 1, 3300, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-7', 'Choco Ceregli', 'Masa filo de cacao, nueces y chocolate amargo.',
            '', 6, 'interludio-dulces', 'interludio-dulces-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-7', 1, 1600, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-7' AND version = ver
            AND precio_clp = 1600 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-7', ver + 1, 1600, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-8', 'Fatayer de manzana', 'Masa filo, manzana, nueces y pasas.',
            '', 7, 'interludio-dulces', 'interludio-dulces-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-8', 1, 3400, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-8' AND version = ver
            AND precio_clp = 3400 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-8', ver + 1, 3400, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-9', 'Smaliye', 'Hilos de masa crujiente, crema árabe y pistachos.',
            'Sujeto a disponibilidad.', 8, 'interludio-dulces', 'interludio-dulces-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-9', 1, 4000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-9' AND version = ver
            AND precio_clp = 4000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-9', ver + 1, 4000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-10', 'Alfajor', '',
            '', 9, 'interludio-dulces', 'interludio-dulces-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-10', 1, 850, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-10' AND version = ver
            AND precio_clp = 850 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-10', ver + 1, 850, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-11', 'Bomba de trufa', '',
            '', 10, 'interludio-dulces', 'interludio-dulces-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-11', 1, 650, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-11' AND version = ver
            AND precio_clp = 650 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-11', ver + 1, 650, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-12', 'Mini pie de limón', '',
            '', 11, 'interludio-dulces', 'interludio-dulces-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-12', 1, 1200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-12' AND version = ver
            AND precio_clp = 1200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-12', ver + 1, 1200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-13', 'Rollo de canela', '',
            '', 12, 'interludio-dulces', 'interludio-dulces-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-13', 1, 1800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-13' AND version = ver
            AND precio_clp = 1800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-13', ver + 1, 1800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-14', 'Ceregli de frambuesa', 'Masa filo rellena de frambuesa y almíbar.',
            '', 13, 'interludio-dulces', 'interludio-dulces-14', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-14'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-14', 1, 2800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-14' AND version = ver
            AND precio_clp = 2800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-14', ver + 1, 2800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-14', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-15', 'Ceregli tradicional', 'Masa filo, nueces y almendras.',
            '', 14, 'interludio-dulces', 'interludio-dulces-15', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-15'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-15', 1, 1600, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-15' AND version = ver
            AND precio_clp = 1600 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-15', ver + 1, 1600, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-15', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-16', 'Galletas New York rellenas', 'Chocolate, pie de limón, maracuyá o trufas al ron.',
            '', 15, 'interludio-dulces', 'interludio-dulces-16', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-16'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-16', 1, 2700, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-16' AND version = ver
            AND precio_clp = 2700 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-16', ver + 1, 2700, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-16', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-17', 'Greibe de dátil', 'Galleta árabe de mantequilla rellena de dátil.',
            'Sujeto a disponibilidad.', 16, 'interludio-dulces', 'interludio-dulces-17', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-17'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-17', 1, 1200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-17' AND version = ver
            AND precio_clp = 1200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-17', ver + 1, 1200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-17', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-18', 'Dulces árabes tradicionales', 'Baklava, flor, harize, kinafe, daftar, ceregli y baklava de coco.',
            '', 17, 'interludio-dulces', 'interludio-dulces-18', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-18'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-18', 1, 1000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-18' AND version = ver
            AND precio_clp = 1000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-18', ver + 1, 1000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-18', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-19', 'Mini kuchen de miga y manzana', '',
            '', 18, 'interludio-dulces', 'interludio-dulces-19', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-19'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-19', 1, 1200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-19' AND version = ver
            AND precio_clp = 1200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-19', ver + 1, 1200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-19', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-20', 'Burma', 'Hebras de masa filo con frutos secos y almíbar.',
            '', 19, 'interludio-dulces', 'interludio-dulces-20', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-20'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-20', 1, 2800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-20' AND version = ver
            AND precio_clp = 2800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-20', ver + 1, 2800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-20', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-21', 'Mini Berlín de chocolate y avellana', '',
            '', 20, 'interludio-dulces', 'interludio-dulces-21', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-21'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-21', 1, 800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-21' AND version = ver
            AND precio_clp = 800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-21', ver + 1, 800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-21', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-22', 'Tiramisú', '',
            '', 21, 'interludio-dulces', 'interludio-dulces-22', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-22'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-22', 1, 4000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-22' AND version = ver
            AND precio_clp = 4000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-22', ver + 1, 4000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-22', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-23', 'Cheesecake de Lotus', '',
            '', 22, 'interludio-dulces', 'interludio-dulces-23', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-23'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-23', 1, 3800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-23' AND version = ver
            AND precio_clp = 3800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-23', ver + 1, 3800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-23', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-dulces-24', 'Gomita de Narnia', 'Gomitas de sabores frutales.',
            '', 23, 'interludio-dulces', 'interludio-dulces-24', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-dulces-24'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-dulces-24', 1, 300, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-dulces-24' AND version = ver
            AND precio_clp = 300 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-dulces-24', ver + 1, 300, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-dulces-24', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '25e908bc-a8de-4c72-b76c-4ff6b0680b4e', 'Maammoul', 'Tradicional galleta árabe de masa suave y quebradiza de sémola y mantequilla, espolvoreada con azúcar flor. Relleno a elección: dulce pasta de dátiles o nueces picadas.',
            '', 24, 'interludio-dulces', '25e908bc-a8de-4c72-b76c-4ff6b0680b4e', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '25e908bc-a8de-4c72-b76c-4ff6b0680b4e'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '25e908bc-a8de-4c72-b76c-4ff6b0680b4e', 1, 1900, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '25e908bc-a8de-4c72-b76c-4ff6b0680b4e' AND version = ver
            AND precio_clp = 1900 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '25e908bc-a8de-4c72-b76c-4ff6b0680b4e', ver + 1, 1900, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '25e908bc-a8de-4c72-b76c-4ff6b0680b4e', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '37084c1b-caf7-4cd4-9a71-48f444872d94', 'Mammoul', 'Tradicional galleta árabe de masa suave y quebradiza de sémola y mantequilla, espolvoreada con azúcar flor. Relleno a elección: dulce pasta de dátiles o nueces picadas.',
            '', 25, 'interludio-dulces', '37084c1b-caf7-4cd4-9a71-48f444872d94', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '37084c1b-caf7-4cd4-9a71-48f444872d94'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '37084c1b-caf7-4cd4-9a71-48f444872d94', 1, 1900, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '37084c1b-caf7-4cd4-9a71-48f444872d94' AND version = ver
            AND precio_clp = 1900 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '37084c1b-caf7-4cd4-9a71-48f444872d94', ver + 1, 1900, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '37084c1b-caf7-4cd4-9a71-48f444872d94', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'c8e6eee4-62c4-451d-ae92-65a0d4024ad1', 'Cheesecake de pistacho', 'Suave y cremoso cheesecake elaborado con queso crema y auténtica pasta o crema de pistacho, sobre una base crocante de galleta y mantequilla, coronado con pistachos troceados',
            '', 26, 'interludio-dulces', 'c8e6eee4-62c4-451d-ae92-65a0d4024ad1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'c8e6eee4-62c4-451d-ae92-65a0d4024ad1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'c8e6eee4-62c4-451d-ae92-65a0d4024ad1', 1, 4000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'c8e6eee4-62c4-451d-ae92-65a0d4024ad1' AND version = ver
            AND precio_clp = 4000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'c8e6eee4-62c4-451d-ae92-65a0d4024ad1', ver + 1, 4000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'c8e6eee4-62c4-451d-ae92-65a0d4024ad1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-helados-1', 'Selección de helados cremosos', 'Sabores disponibles hoy: vainilla, pistacho, Snickers y Baileys. Precio por porción.',
            'Consultar disponibilidad.', 0, 'interludio-helados', 'interludio-helados-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-helados-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-helados-1', 1, 1890, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-helados-1' AND version = ver
            AND precio_clp = 1890 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-helados-1', ver + 1, 1890, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-helados-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-helados-2', 'Adicional: salsa, crema o galletas', '',
            '', 1, 'interludio-helados', 'interludio-helados-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-helados-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-helados-2', 1, 300, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-helados-2' AND version = ver
            AND precio_clp = 300 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-helados-2', ver + 1, 300, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-helados-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-helados-3', 'Adicional: reducción de granada', 'Bañados en reducción artesanal de jugo de granada pura: contraste agridulce intenso y notas frutales.',
            '', 2, 'interludio-helados', 'interludio-helados-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-helados-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-helados-3', 1, 450, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-helados-3' AND version = ver
            AND precio_clp = 450 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-helados-3', ver + 1, 450, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-helados-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-1', 'Aceitunas grilladas', 'Estilo palestino, 310 g.',
            '', 0, 'interludio-despensa', 'interludio-despensa-1', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-1'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-1', 1, 5200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-1' AND version = ver
            AND precio_clp = 5200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-1', ver + 1, 5200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-1', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-2', 'Makdus', 'Berenjena árabe en aceite de oliva y nueces, 650 g.',
            '', 1, 'interludio-despensa', 'interludio-despensa-2', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-2'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-2', 1, 8490, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-2' AND version = ver
            AND precio_clp = 8490 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-2', ver + 1, 8490, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-2', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-3', 'Hojas de parra', '12 hojas de parra rellenas de arroz y carne condimentada.',
            '', 2, 'interludio-despensa', 'interludio-despensa-3', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-3'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-3', 1, 6590, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-3' AND version = ver
            AND precio_clp = 6590 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-3', ver + 1, 6590, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-3', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-4', 'Mlokhied', 'Planta herbácea conocida en español como yute comestible, perfecta para preparar guiso de mlokhied con carne de res o pollo, acompañado de arroz árabe y un toque de limón.',
            '', 3, 'interludio-despensa', 'interludio-despensa-4', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-4'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-4', 1, 5900, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-4' AND version = ver
            AND precio_clp = 5900 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-4', ver + 1, 5900, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-4', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-5', 'Bolsa de sumac', 'Especia de sabor cítrico, ideal para ensaladas, carnes y aderezos.',
            '', 4, 'interludio-despensa', 'interludio-despensa-5', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-5'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-5', 1, 1200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-5' AND version = ver
            AND precio_clp = 1200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-5', ver + 1, 1200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-5', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-6', 'Aliños Chicken y Meat', '',
            '', 5, 'interludio-despensa', 'interludio-despensa-6', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-6'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-6', 1, 3390, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-6' AND version = ver
            AND precio_clp = 3390 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-6', ver + 1, 3390, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-6', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-7', 'Zatar', 'Mezcla de hierbas, sésamo y sumac. Delicioso con aceite de oliva para untar el pan.',
            '', 6, 'interludio-despensa', 'interludio-despensa-7', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-7'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-7', 1, 7290, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-7' AND version = ver
            AND precio_clp = 7290 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-7', ver + 1, 7290, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-7', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-8', 'Sameh vegetal', 'Mantequilla vegetal hecha de aceite de palma; sirve para preparaciones dulces o saladas.',
            '', 7, 'interludio-despensa', 'interludio-despensa-8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-8', 1, 6990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-8' AND version = ver
            AND precio_clp = 6990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-8', ver + 1, 6990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-9', 'Arroz basmati', '',
            '', 8, 'interludio-despensa', 'interludio-despensa-9', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-9'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-9', 1, 5000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-9' AND version = ver
            AND precio_clp = 5000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-9', ver + 1, 5000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-9', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-10', 'Tahini', '',
            'Precio desde $9.000.', 9, 'interludio-despensa', 'interludio-despensa-10', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-10'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-10', 1, 9000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-10' AND version = ver
            AND precio_clp = 9000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-10', ver + 1, 9000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-10', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-11', 'Halawa (375 g)', 'Dulce tradicional árabe elaborado con pasta de sésamo (tahini). Sabores: avellana, cardamomo, pistacho y chocolate.',
            '', 10, 'interludio-despensa', 'interludio-despensa-11', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-11'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-11', 1, 6300, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-11' AND version = ver
            AND precio_clp = 6300 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-11', ver + 1, 6300, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-11', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-12', 'Caja de dulces árabes surtidos', '10 dulces tradicionales.',
            '', 11, 'interludio-despensa', 'interludio-despensa-12', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-12'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-12', 1, 10000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-12' AND version = ver
            AND precio_clp = 10000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-12', ver + 1, 10000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-12', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-13', 'Caja gomitas de Narnia Cherry Berry', '250 g.',
            '', 12, 'interludio-despensa', 'interludio-despensa-13', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-13'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-13', 1, 4800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-13' AND version = ver
            AND precio_clp = 4800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-13', ver + 1, 4800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-13', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-14', 'Caja gomitas de Narnia Granada Pistacho', '350 g.',
            '', 13, 'interludio-despensa', 'interludio-despensa-14', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-14'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-14', 1, 7800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-14' AND version = ver
            AND precio_clp = 7800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-14', ver + 1, 7800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-14', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-15', 'Caja gomitas de Narnia de coco', '350 g.',
            '', 14, 'interludio-despensa', 'interludio-despensa-15', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-15'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-15', 1, 7800, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-15' AND version = ver
            AND precio_clp = 7800 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-15', ver + 1, 7800, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-15', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-16', 'Sahlep con canela', 'Bebida tradicional árabe, postre cremoso de invierno y verano, compuesto de harina de orquídea silvestre (tubérculo) combinada con leche o agua, además de agua de rosas y canela.',
            '', 15, 'interludio-despensa', 'interludio-despensa-16', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-16'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-16', 1, 6000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-16' AND version = ver
            AND precio_clp = 6000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-16', ver + 1, 6000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-16', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-17', 'Caja de té', 'Sabores: granada, piña, manzana roja y cereza.',
            '', 16, 'interludio-despensa', 'interludio-despensa-17', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-17'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-17', 1, 4250, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-17' AND version = ver
            AND precio_clp = 4250 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-17', ver + 1, 4250, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-17', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-18', 'Café turco para preparar', '',
            '', 17, 'interludio-despensa', 'interludio-despensa-18', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-18'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-18', 1, 8990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-18' AND version = ver
            AND precio_clp = 8990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-18', ver + 1, 8990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-18', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-19', 'Esencia agua de rosas', '',
            '', 18, 'interludio-despensa', 'interludio-despensa-19', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-19'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-19', 1, 3490, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-19' AND version = ver
            AND precio_clp = 3490 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-19', ver + 1, 3490, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-19', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-20', 'Agua de rosas corporal', '',
            '', 19, 'interludio-despensa', 'interludio-despensa-20', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-20'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-20', 1, 4500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-20' AND version = ver
            AND precio_clp = 4500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-20', ver + 1, 4500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-20', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'interludio-despensa-21', 'Jabón de olivo', '',
            '', 20, 'interludio-despensa', 'interludio-despensa-21', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'interludio-despensa-21'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'interludio-despensa-21', 1, 4500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'interludio-despensa-21' AND version = ver
            AND precio_clp = 4500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'interludio-despensa-21', ver + 1, 4500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'interludio-despensa-21', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '1db86941-1cda-403f-98eb-a705fd80dad8', 'Aceitunas negras', 'Carnosas y de sabor intenso y ligeramente salado. Ideales para tablas de picoteo, ensaladas y pizzas. Formato: 400 gramos.',
            '', 21, 'interludio-despensa', '1db86941-1cda-403f-98eb-a705fd80dad8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '1db86941-1cda-403f-98eb-a705fd80dad8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '1db86941-1cda-403f-98eb-a705fd80dad8', 1, 7500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '1db86941-1cda-403f-98eb-a705fd80dad8' AND version = ver
            AND precio_clp = 7500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '1db86941-1cda-403f-98eb-a705fd80dad8', ver + 1, 7500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '1db86941-1cda-403f-98eb-a705fd80dad8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, '2752dcb0-ef6a-4541-966b-e12a88bc5376', 'Aceitunas con pimiento', 'Aceitunas verdes carnosas rellenas con pimiento rojo dulce al estilo árabe. Ideales para picoteos y ensaladas. Formato: 400 gramos.',
            '', 22, 'interludio-despensa', '2752dcb0-ef6a-4541-966b-e12a88bc5376', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = '2752dcb0-ef6a-4541-966b-e12a88bc5376'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, '2752dcb0-ef6a-4541-966b-e12a88bc5376', 1, 8990, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = '2752dcb0-ef6a-4541-966b-e12a88bc5376' AND version = ver
            AND precio_clp = 8990 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, '2752dcb0-ef6a-4541-966b-e12a88bc5376', ver + 1, 8990, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, '2752dcb0-ef6a-4541-966b-e12a88bc5376', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'c6cbee34-f9e0-4b51-9ef2-5057d478e7a8', 'Aceitunas Grilladas', 'Estilo palestino, 600 gramos.',
            '', 23, 'interludio-despensa', 'c6cbee34-f9e0-4b51-9ef2-5057d478e7a8', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'c6cbee34-f9e0-4b51-9ef2-5057d478e7a8'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'c6cbee34-f9e0-4b51-9ef2-5057d478e7a8', 1, 8500, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'c6cbee34-f9e0-4b51-9ef2-5057d478e7a8' AND version = ver
            AND precio_clp = 8500 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'c6cbee34-f9e0-4b51-9ef2-5057d478e7a8', ver + 1, 8500, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'c6cbee34-f9e0-4b51-9ef2-5057d478e7a8', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'f365f83c-2bd6-437e-b01c-f260266801ba', 'Hojas de parra rellenas', 'Hojas de parra rellenas de una sabrosa mezcla de arroz, hierbas aromáticas, un toque de limón y aceite de oliva virgen extra.',
            '', 24, 'interludio-despensa', 'f365f83c-2bd6-437e-b01c-f260266801ba', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'f365f83c-2bd6-437e-b01c-f260266801ba'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'f365f83c-2bd6-437e-b01c-f260266801ba', 1, 17000, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'f365f83c-2bd6-437e-b01c-f260266801ba' AND version = ver
            AND precio_clp = 17000 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'f365f83c-2bd6-437e-b01c-f260266801ba', ver + 1, 17000, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'f365f83c-2bd6-437e-b01c-f260266801ba', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


    INSERT INTO productos_venta
      (empresa_id, id, nombre, descripcion, nota, orden, categoria_comercial_id, externo_id, activo)
    VALUES (emp, 'fb9adf03-9b1c-4cde-8a0a-4ffb853bd66a', 'Mermelada de rosas', 'Delicada mermelada artesanal elaborada con pétalos de rosa seleccionados. Presentación en frasco de 380 g, ideal para acompañar tostadas, scones o quesos suaves.',
            '', 25, 'interludio-despensa', 'fb9adf03-9b1c-4cde-8a0a-4ffb853bd66a', TRUE)
    ON CONFLICT (empresa_id, id) DO UPDATE SET
      nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion, nota = EXCLUDED.nota,
      orden = EXCLUDED.orden, categoria_comercial_id = EXCLUDED.categoria_comercial_id,
      externo_id = EXCLUDED.externo_id, activo = EXCLUDED.activo;


    FOR suc IN SELECT id FROM sucursales WHERE empresa_id = emp
    LOOP
      SELECT version INTO ver FROM producto_versiones
        WHERE empresa_id = emp AND producto_id = 'fb9adf03-9b1c-4cde-8a0a-4ffb853bd66a'
        ORDER BY version DESC LIMIT 1;
      IF ver IS NULL THEN
        INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
        VALUES (emp, 'fb9adf03-9b1c-4cde-8a0a-4ffb853bd66a', 1, 5200, 'vitrina', 'migracion:0173');
        ver := 1;
      ELSE
        IF NOT EXISTS (
          SELECT 1 FROM producto_versiones
          WHERE empresa_id = emp AND producto_id = 'fb9adf03-9b1c-4cde-8a0a-4ffb853bd66a' AND version = ver
            AND precio_clp = 5200 AND estacion = 'vitrina'
        ) THEN
          INSERT INTO producto_versiones (empresa_id, producto_id, version, precio_clp, estacion, creado_por)
          VALUES (emp, 'fb9adf03-9b1c-4cde-8a0a-4ffb853bd66a', ver + 1, 5200, 'vitrina', 'migracion:0173');
          ver := ver + 1;
        END IF;
      END IF;


      INSERT INTO carta_sucursal (empresa_id, sucursal_id, producto_id, version, disponible)
      VALUES (emp, suc, 'fb9adf03-9b1c-4cde-8a0a-4ffb853bd66a', ver, true)
      ON CONFLICT (empresa_id, sucursal_id, producto_id) DO UPDATE SET
        version = EXCLUDED.version, disponible = true;

    END LOOP;


  END LOOP;
END
$mig$;
