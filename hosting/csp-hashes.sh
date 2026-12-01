#!/usr/bin/env bash
# Calcula los hashes CSP de los scripts en linea de index.html.
#
# El index.html que genera `flutter build web` trae dos bloques <script> en
# linea. La politica de seguridad de contenido (CSP) los autoriza por su
# hash, no con 'unsafe-inline', para que la politica siga siendo estricta.
#
# IMPORTANTE: cada `flutter build web` puede regenerar esos bloques. Si
# cambian, los hashes de hosting/nginx.conf dejan de coincidir y la
# aplicacion no carga. Ejecuta este script despues de cada build y compara.
set -euo pipefail

INDEX="${1:-/home/osm/LabLend/frontend/build/web/index.html}"

python3 - "$INDEX" <<'PY'
import base64, hashlib, re, sys

html = open(sys.argv[1], encoding='utf-8').read()
blocks = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', html, re.S)

if not blocks:
    print("Sin scripts en linea: la CSP no necesita hashes.")
    sys.exit(0)

print(f"{len(blocks)} script(s) en linea. Para hosting/nginx.conf:\n")
for body in blocks:
    digest = hashlib.sha256(body.encode('utf-8')).digest()
    print(f"        'sha256-{base64.b64encode(digest).decode()}'")
PY
