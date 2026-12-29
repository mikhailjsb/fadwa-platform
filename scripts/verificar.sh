#!/usr/bin/env bash
# Puerta local de calidad. El CI de GitHub está apagado a propósito («entorpece los deploy»): esto es lo que decide si algo puede ir a main.
#
#   scripts/verificar.sh            rápido (por defecto): lo que tocaste + las guardas que más se rompen. ~10-40 s
#   scripts/verificar.sh --completo toda la suite en paralelo + next build. ~2-3 min
#
# Levanta un PostgreSQL desechable en /tmp si no hay DATABASE_URL_TEST (no toca ninguna base real) y lo apaga al terminar.
# Activar antes de cada push: git config core.hooksPath .githooks
set -uo pipefail
cd "$(dirname "$0")/.."
MODO=rapido; [[ "${1:-}" == "--completo" ]] && MODO=completo
if [[ "${1:-}" == "--e2e" || "${1:-}" == "--e2e-completo" ]]; then exec "$(dirname "$0")/e2e_local.sh" $([[ "${1:-}" == "--e2e-completo" ]] && echo "--acciones --recorrido"); fi
FALLOS=()
paso() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
falla() { FALLOS+=("$1"); printf '\033[31mFALLÓ: %s\033[0m\n' "$1"; }

BASE=$(git merge-base HEAD origin/main 2>/dev/null || echo HEAD~1)
CAMBIOS=$( { git diff --name-only "$BASE" HEAD; git diff --name-only; git ls-files --others --exclude-standard; } | sort -u)
tocó() { grep -qE "$1" <<<"$CAMBIOS"; }

# --- PostgreSQL desechable
PGDIR=""
if [[ -z "${DATABASE_URL_TEST:-}" ]] && tocó '^(servicio|tests|core|backend|database)/|requirements|conftest|pytest.ini' || [[ "$MODO" == completo && -z "${DATABASE_URL_TEST:-}" ]]; then
  PGBIN=$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)
  if [[ -n "$PGBIN" ]]; then
    PGDIR=$(mktemp -d /tmp/verificar-pg.XXXXXX); PUERTO=$(( 56000 + RANDOM % 1000 ))
    "$PGBIN/initdb" -D "$PGDIR" -U postgres --auth=trust >/dev/null 2>&1
    "$PGBIN/pg_ctl" -D "$PGDIR" -o "-p $PUERTO -k $PGDIR -c fsync=off -c synchronous_commit=off -c full_page_writes=off" -l "$PGDIR/log" -w start >/dev/null 2>&1
    export DATABASE_URL_TEST="postgresql://postgres@localhost:$PUERTO/postgres"
    trap '"$PGBIN/pg_ctl" -D "$PGDIR" -m fast stop >/dev/null 2>&1; rm -rf "$PGDIR"' EXIT
  else
    echo "Aviso: no hay PostgreSQL local; las pruebas de base de datos se omitirán (no cuentan como verificadas)."
  fi
fi

PY=${PYTHON:-python3}
# --- Frontend
if [[ "$MODO" == completo ]] || tocó '^frontend/'; then
  paso "Frontend: pruebas"
  (cd frontend && { [[ -d node_modules ]] || npm ci --no-audit --no-fund >/dev/null 2>&1; } && node --test tests/*.test.mjs 2>&1 | grep -E '^ℹ (pass|fail)|^✖') || true
  (cd frontend && node --test tests/*.test.mjs >/dev/null 2>&1) || falla "pruebas del frontend"
  if [[ "$MODO" == completo ]]; then
    paso "Frontend: next build"
    (cd frontend && rm -rf .next && BACKEND_URL=http://localhost:9 npx next build >/tmp/verificar-build.log 2>&1) || { tail -15 /tmp/verificar-build.log; falla "next build"; }
  fi
fi

# --- Backend
if [[ "$MODO" == completo ]]; then
  paso "Backend: suite completa (en paralelo, un archivo por trabajador)"
  $PY -m pytest -q -p no:cacheprovider -n "${TRABAJADORES:-4}" --dist loadfile || falla "suite de backend"
elif tocó '^(servicio|tests|core|backend|database)/|requirements|conftest|pytest.ini'; then
  # Pruebas de los módulos tocados + las guardas que protegen a todos (roles, migraciones, contratos).
  OBJ=()
  while read -r f; do
    [[ "$f" == servicio/*.py || "$f" == servicio/*/*.py ]] || continue
    m=$(basename "$f" .py); d=$(dirname "$f")
    for t in $(ls "$d"/tests/test_"$m"*.py "$d"/tests/test_*"$m"*.py "$d"/test_"$m"*.py 2>/dev/null | sort -u); do OBJ+=("$t"); done
    [[ "$f" == */tests/test_*.py ]] && OBJ+=("$f")
  done <<<"$CAMBIOS"
  OBJ+=(servicio/tests/test_aislamiento_roles.py servicio/tests/test_contrato_api.py)
  tocó '^servicio/migraciones/' && OBJ+=(servicio/cafeteria/tests/test_inteligencia_mercado.py)
  paso "Backend: ${#OBJ[@]} archivos de prueba (tocados + guardas)"
  $PY -m pytest -q -p no:cacheprovider $(printf '%s\n' "${OBJ[@]}" | sort -u) || falla "pruebas de backend"
fi

# --- Contrato de la API y variables: se generan desde el código; si cambió, hay que regenerarlos
if [[ "$MODO" == completo ]] || tocó '^(servicio|docs/api|scripts/exportar_)'; then
  paso "Contrato de la API y variables de entorno al día"
  PYTHONPATH=. $PY scripts/exportar_openapi.py --revisar 2>&1 | grep -v '^{"ts"' ; [[ ${PIPESTATUS[0]} -eq 0 ]] || falla "docs/api desactualizado (python scripts/exportar_openapi.py)"
  $PY scripts/exportar_variables.py --revisar || falla "docs/api/VARIABLES.md desactualizado (python scripts/exportar_variables.py)"
fi

# --- Migraciones: toda migración nueva trae su reversión
for m in $(grep -E '^servicio/migraciones/[0-9]+_.*\.sql$' <<<"$CAMBIOS"); do
  [[ -f "servicio/migraciones/reversiones/$(basename "$m")" ]] || falla "la migración $m no tiene reversión"
done

echo
if ((${#FALLOS[@]})); then printf '\033[31mNO LISTO: %s\033[0m\n' "$(IFS='; '; echo "${FALLOS[*]}")"; exit 1; fi
printf '\033[32mLISTO (%s)\033[0m\n' "$MODO"
# Un verde de `--completo` sobre un árbol limpio se recuerda por la huella (patch-id) de los cambios: el gancho pre-push no vuelve a verificar lo mismo,
# aunque entre medio se haga un rebase sobre lo que subieron otros.
if [[ "$MODO" == completo ]] && git diff --quiet && [[ -z "$(git ls-files --others --exclude-standard)" ]]; then
  HUELLA=$(git diff "$BASE" HEAD | git patch-id --stable | cut -d' ' -f1)
  [[ -n "$HUELLA" ]] && echo "$HUELLA $(date +%s)" > "$(git rev-parse --git-common-dir)/verificar-ok"
fi
