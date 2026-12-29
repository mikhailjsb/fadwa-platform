#!/usr/bin/env bash
# E2E local con la pila real y datos de demo: levanta PostgreSQL desechable, la API de demo y el front, corre
#   barrido de la API (todas las rutas GET × 7 usuarios), fuzz de formularios, flujo de venta de punta a punta
#   y (con --recorrido) el recorrido de cada usuario por todo el menú; lo apaga todo al terminar.
#
#   scripts/e2e_local.sh [--recorrido]        (también:  scripts/verificar.sh --e2e)
#   y (con --acciones) los E2E de acciones con navegador (Python+Playwright): bodega, ciclo de abastecimiento, precios/descongelación, cierre de caja y cortes de efectivo.
# Sale con código ≠ 0 ante cualquier 5xx, error de JavaScript o paso fallido. Solo datos sintéticos; nunca toca una base real.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
FALLOS=()
paso() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
falla() { FALLOS+=("$1"); printf '\033[31mFALLÓ: %s\033[0m\n' "$1"; }

PGBIN=$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)
[[ -n "$PGBIN" ]] || { echo "No hay PostgreSQL local: no se puede correr el E2E."; exit 2; }
TMP=$(mktemp -d /tmp/e2e-local.XXXXXX)
PUERTO_PG=$(( 56000 + RANDOM % 500 )); PUERTO_API=$(( 8200 + RANDOM % 300 )); PUERTO_API2=$(( PUERTO_API + 300 )); PUERTO_FRONT=$(( 3300 + RANDOM % 300 ))
PIDS=()
limpiar() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null; done; fuser -k "$PUERTO_FRONT"/tcp "$PUERTO_API"/tcp "$PUERTO_API2"/tcp >/dev/null 2>&1;   # el servidor de desarrollo del front es un proceso hijo: se cierra por su puerto
  "$PGBIN/pg_ctl" -D "$TMP/pg" -m fast stop >/dev/null 2>&1; rm -rf "$TMP"; }
trap limpiar EXIT

"$PGBIN/initdb" -D "$TMP/pg" -U postgres --auth=trust >/dev/null 2>&1
"$PGBIN/pg_ctl" -D "$TMP/pg" -o "-p $PUERTO_PG -k $TMP -c fsync=off -c synchronous_commit=off -c max_connections=200" -l "$TMP/pg.log" -w start >/dev/null 2>&1 || { echo "PostgreSQL no arrancó"; exit 2; }
export FADWA_SIN_ENV=1 DEMO_PG="postgresql://postgres@localhost:$PUERTO_PG/postgres" DEMO_CLAVE="demo-local-fadwa-sintetica" ORIGEN_FRONT="http://127.0.0.1:$PUERTO_FRONT"
export DEMO_TOTP="${DEMO_TOTP:-KRSXG5CEMVWW6RTBMR3WCVDFON2A2345}"

levantar_api() { # puerto base
  # La lectura del voucher del cierre usa un proveedor de visión simulado que e2e_cierre.py levanta en el 8899.
  VISION_PROVEEDOR=openai VISION_API_KEY=prueba VISION_URL_BASE=http://127.0.0.1:8899/v1 VISION_MODELO=simulado DEMO_PORT=$1 DEMO_BASE=$2 nohup "$PY" scripts/demo_local.py > "$TMP/api-$1.log" 2>&1 & PIDS+=($!)
  for _ in $(seq 1 60); do curl -sf "http://127.0.0.1:$1/salud" >/dev/null 2>&1 && return 0; sleep 1; done
  echo "La API de demo ($1) no arrancó:"; tail -5 "$TMP/api-$1.log"; return 1
}
paso "Levantando API de demo (:$PUERTO_API y :$PUERTO_API2 para el fuzz) y front (:$PUERTO_FRONT)"
levantar_api "$PUERTO_API" fadwa_e2e || exit 2
levantar_api "$PUERTO_API2" fadwa_fuzz || exit 2
( cd frontend && { [[ -d node_modules ]] || npm ci --no-audit --no-fund >/dev/null 2>&1; } && BACKEND_URL="http://127.0.0.1:$PUERTO_API" nohup npx next dev -p "$PUERTO_FRONT" > "$TMP/front.log" 2>&1 & echo $! > "$TMP/front.pid" )
PIDS+=("$(cat "$TMP/front.pid" 2>/dev/null)")
for _ in $(seq 1 60); do curl -sf "http://127.0.0.1:$PUERTO_FRONT/login" >/dev/null 2>&1 && break; sleep 1; done
curl -sf "http://127.0.0.1:$PUERTO_FRONT/login" >/dev/null 2>&1 || { echo "El front no arrancó:"; tail -5 "$TMP/front.log"; exit 2; }

paso "Barrido de la API: todas las rutas GET con los 7 usuarios"
"$PY" scripts/barrido_api.py "http://127.0.0.1:$PUERTO_API" || falla "barrido de la API (5xx)"
paso "Fuzz de formularios: cuerpos malos no pueden dar 5xx"
"$PY" scripts/fuzz_api.py "http://127.0.0.1:$PUERTO_API2" || falla "fuzz de formularios (5xx)"
paso "Flujo de venta de punta a punta (turno, mostrador, comanda, cobro, inventario)"
( cd frontend && BASE="http://127.0.0.1:$PUERTO_FRONT" SUCURSAL=CENTRO node scripts/flujo-venta.mjs ) || falla "flujo de venta"
if [[ " $* " == *" --acciones "* ]]; then
  if "$PY" -c "import playwright" >/dev/null 2>&1; then
    export FADWA_FRONT="http://127.0.0.1:$PUERTO_FRONT"
    for e in ${E2E_ACCIONES:-e2e_bodega e2e_bodega_ciclo e2e_bodega_complementos e2e_cierre e2e_efectivo e2e_formato}; do
      paso "E2E de acciones: $e"
      "$PY" -u "scripts/$e.py" 2>&1 | sed -n '/^FALLA/p;/Traceback/,$p;/TODO OK/p' | tail -15
      [[ ${PIPESTATUS[0]} -eq 0 ]] || falla "$e"
    done
  else echo "Aviso: falta playwright para Python; se omiten los E2E de acciones (pip install playwright && playwright install chromium)."; fi
fi
if [[ " $* " == *" --recorrido "* ]]; then
  paso "Recorrido de cada usuario por todo el menú (navegador real)"
  ( cd frontend && BASE="http://127.0.0.1:$PUERTO_FRONT" PYTHON="$PY" RAIZ="$PWD/.." USUARIOS="${USUARIOS:-cajera,cocina,bodega,administra,compras}" SALIDA="$TMP/recorrido" node scripts/recorrido-e2e.mjs | tail -25 )
  grep -q '"tipo": "js"\|"tipo": "http5xx"' "$TMP/recorrido/informe.json" 2>/dev/null && falla "recorrido: errores de JavaScript o 5xx"
fi
echo
if ((${#FALLOS[@]})); then printf '\033[31mE2E NO LISTO: %s\033[0m\n' "$(IFS='; '; echo "${FALLOS[*]}")"; exit 1; fi
printf '\033[32mE2E LISTO\033[0m\n'
