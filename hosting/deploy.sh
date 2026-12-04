#!/usr/bin/env bash
# Publica en el servidor la version que esta en origin/seguridad: trae los
# cambios, compila la aplicacion web, levanta el entorno y recarga el backend.
#
#   ./hosting/deploy.sh             trae los cambios y publica
#   ./hosting/deploy.sh --no-pull   publica el arbol de trabajo tal como esta
#   ./hosting/deploy.sh --build     fuerza reconstruir la imagen del backend
#
# Normalmente no hace falta --build: el script lo activa solo cuando los
# cambios tocan requirements.txt, el Dockerfile o los archivos de compose.
#
# Por que existe este script y no basta `docker compose up`: el entorno
# publicado son dos proyectos de compose (lablend y lablend-web) y el del
# backend necesita el archivo de ajustes de produccion. Levantarlo desde
# backend/ crearia un proyecto llamado 'backend', con su propia base de datos
# vacia y con runserver en lugar de Gunicorn.
set -euo pipefail

raiz="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$raiz"

traer=si
construir=no
for arg in "$@"; do
    case "$arg" in
        --no-pull) traer=no ;;
        --build)   construir=si ;;
        *) echo "Opcion desconocida: $arg (se aceptan --no-pull y --build)" >&2
           exit 2 ;;
    esac
done

paso() { echo; echo "==> $*"; }

# --- Comprobaciones previas ---------------------------------------------

if [ ! -f backend/.env ]; then
    echo "Falta backend/.env: crealo desde backend/.env.example (README, seccion 1)." >&2
    exit 1
fi

# El contenedor del backend monta ./app como volumen, asi que sirve el arbol de
# trabajo: la rama que este activa es la que queda publicada.
rama="$(git rev-parse --abbrev-ref HEAD)"
if [ "$rama" != "seguridad" ]; then
    echo "El arbol de trabajo esta en '$rama', no en 'seguridad'." >&2
    echo "Publicar desde aqui serviria esa rama. Cambia con: git checkout seguridad" >&2
    exit 1
fi

# La direccion publica sale de backend/.env para no repetirla en dos lugares:
# es la misma que el backend usa para CORS y CSRF.
url="$(sed -n 's/^FRONTEND_URL=//p' backend/.env | tail -1)"
if [ -z "$url" ]; then
    echo "Falta FRONTEND_URL en backend/.env: es la direccion con la que se" >&2
    echo "compila la aplicacion web para que encuentre la API." >&2
    exit 1
fi

# Flutter no esta en el PATH de esta maquina, asi que se busca tambien donde
# quedo instalado. FLUTTER=/otra/ruta/flutter lo fuerza.
flutter_bin="${FLUTTER:-}"
if [ -z "$flutter_bin" ]; then
    for cand in "$(command -v flutter || true)" "$HOME/flutter/bin/flutter"; do
        if [ -n "$cand" ] && [ -x "$cand" ]; then flutter_bin="$cand"; break; fi
    done
fi
if [ -z "$flutter_bin" ]; then
    echo "No se encontro flutter. Indicalo con FLUTTER=/ruta/a/flutter $0" >&2
    exit 1
fi

# --- Traer los cambios --------------------------------------------------

if [ "$traer" = si ]; then
    # Con cambios locales sin confirmar, el pull puede dejar el arbol a medias
    # y el backend serviria justamente eso. Mejor detenerse aqui.
    if ! git diff --quiet || ! git diff --cached --quiet; then
        echo "Hay cambios locales sin confirmar:" >&2
        git status --short >&2
        echo >&2
        echo "Confirmalos, guardalos con 'git stash', o publica el arbol tal" >&2
        echo "como esta con: $0 --no-pull" >&2
        exit 1
    fi

    antes="$(git rev-parse HEAD)"
    paso "Trayendo origin/seguridad"
    git pull --ff-only origin seguridad
    despues="$(git rev-parse HEAD)"

    if [ "$antes" = "$despues" ]; then
        echo "Sin cambios nuevos."
    else
        git --no-pager log --oneline "$antes..$despues"
        # Si cambio de que se construye la imagen, hay que reconstruirla: el
        # codigo Python viene por el volumen, pero las dependencias no.
        if git diff --name-only "$antes" "$despues" | grep -qE \
            'backend/(requirements.*\.txt|Dockerfile)|docker-compose\.yml|hosting/compose'; then
            echo "Cambiaron las dependencias o la imagen: se reconstruira."
            construir=si
        fi
    fi
fi

# --- Compilar la aplicacion web -----------------------------------------

# La direccion del backend se incrusta en el bundle al compilar. Sin esto, la
# aplicacion publicada buscaria la API en localhost:8000 y ningun inicio de
# sesion funcionaria, sin mas senal que errores de red en la consola.
#
# --no-web-resources-cdn incluye CanvasKit en el sitio en lugar de cargarlo
# de www.gstatic.com (D36), y --csp evita el codigo generado en tiempo de
# ejecucion. Los dos son obligatorios: la CSP de hosting/nginx.conf (D35)
# solo permite scripts del propio sitio, y sin ellos la pagina queda en
# blanco. up.sh se detiene si la compilacion no trae CanvasKit local.
paso "Compilando la aplicacion web para $url"
( cd frontend && "$flutter_bin" build web --release --no-web-resources-cdn \
    --csp --dart-define="SERVER_URL=$url" )

# --- Levantar y recargar ------------------------------------------------

paso "Levantando el entorno"
if [ "$construir" = si ]; then ./hosting/up.sh --build; else ./hosting/up.sh; fi

# Gunicorn corre sin --reload, asi que sus trabajadores siguen ejecutando en
# memoria el codigo anterior aunque el volumen ya tenga el nuevo. Y `up -d`
# sobre un contenedor que ya corre con la misma configuracion no hace nada.
#
# Se recrea en lugar de reiniciar. `docker compose restart` reutiliza el
# entorno con el que el contenedor arranco: recarga el codigo del bind mount,
# pero NO vuelve a leer backend/.env. Si un despliegue trae una variable nueva
# (como EMAIL_HOST en D32), el reinicio carga el codigo nuevo sin la variable
# que ese codigo exige, y el backend muere con ImproperlyConfigured.
# Recrear vuelve a leer el archivo de entorno y aplica las migraciones nuevas.
# Corta el servicio unos segundos.
# nginx lee hosting/nginx.conf montado desde el disco, y `up -d` no recrea el
# contenedor si solo cambio ese archivo: sin esta recarga, las cabeceras de
# seguridad nuevas (D35) no se aplicarian. nginx -t valida la configuracion
# antes, para no tumbar el sitio con un error de sintaxis.
paso "Recargando nginx"
docker compose -p lablend-web -f hosting/compose.yml exec -T web nginx -t
docker compose -p lablend-web -f hosting/compose.yml exec -T web nginx -s reload

paso "Recreando el backend (relee backend/.env y aplica migraciones)"
docker compose -p lablend \
    -f backend/docker-compose.yml -f hosting/compose.backend.yml \
    --env-file backend/.env up -d --force-recreate app_new

# --- Comprobacion -------------------------------------------------------

paso "Comprobando"
# El backend tarda un momento en atender: espera a que responda la verificacion
# de estado por el proxy local antes de dar el resultado por bueno.
local_estado=000
for _ in $(seq 1 30); do
    local_estado="$(curl -s -o /dev/null -w '%{http_code}' \
        http://127.0.0.1:15185/health_check || true)"
    [ "$local_estado" = 200 ] && break
    sleep 1
done
publico="$(curl -s -o /dev/null -w '%{http_code}' "$url/health_check" || true)"
app="$(curl -s -o /dev/null -w '%{http_code}' "$url/" || true)"

printf '  %-28s %s\n' "local /health_check" "$local_estado"
printf '  %-28s %s\n' "$url/health_check" "$publico"
printf '  %-28s %s\n' "$url/" "$app"

if [ "$local_estado" = 200 ] && [ "$publico" = 200 ] && [ "$app" = 200 ]; then
    echo; echo "Publicado: $url"
else
    echo; echo "Algo no responde con 200. Revisa los registros:" >&2
    echo "  docker compose -p lablend -f backend/docker-compose.yml \\" >&2
    echo "    -f hosting/compose.backend.yml --env-file backend/.env \\" >&2
    echo "    logs --tail 50 app_new" >&2
    exit 1
fi
