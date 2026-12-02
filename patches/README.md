# Parches propios sobre la imagen upstream

`docker-compose.tgn.yml` monta estos archivos, en solo lectura, sobre los de la
imagen `ghcr.io/reconurge/flowsint-api` en los servicios `api` y `celery`.

| Archivo | Versión base | Qué corrige |
|---|---|---|
| `v1.2.13/template_enricher.py` | v1.2.13 (`4c05849b`) | `postprocess` emparejaba entradas y resultados con `zip`, así que una plantilla con `is_array: true` solo publicaba su primer elemento. Con un dominio de entrada, `txt-spf-email-infra` publicaba el primer TXT en lugar del SPF. El parche guarda qué entrada produjo cada resultado. |
| `v1.2.13/template_enricher.py` | v1.2.13 (`4c05849b`) | Secretos fuera de los logs: `httpx` escribía cada URL solicitada, con su query string, en el log del worker (nivel INFO) y además la incluye en el texto de sus errores, que el motor guarda en el log del sketch. Una plantilla que manda su llave como parámetro la dejaba escrita. El parche baja `httpx` y `httpcore` a WARNING y enmascara todo secreto resuelto del vault antes de registrar un mensaje. |

## Al actualizar la imagen

1. Comparar el archivo de la imagen nueva con la base del parche:
   `git diff v1.2.13 <tag nuevo> -- flowsint-core/src/flowsint_core/core/template_enricher.py`.
2. Si upstream ya corrigió `postprocess`, quitar el montaje del compose y borrar el parche.
3. Si no, crear `patches/<tag nuevo>/template_enricher.py` a partir del archivo
   nuevo, reaplicar las cinco marcas `TRANSGENIA PATCH` y apuntar el compose ahí.

Montar un archivo fija esa pieza del motor a la versión del parche: no dejar el
montaje apuntando a una base distinta de la imagen en uso.

## Revertir

Quitar las dos líneas `./patches/...` de `docker-compose.tgn.yml` y recrear:
`docker compose -p flowsint-tgn -f docker-compose.tgn.yml up -d --no-deps api celery`
(después, `docker update --restart unless-stopped flowsint-api-tgn flowsint-celery-tgn`).
