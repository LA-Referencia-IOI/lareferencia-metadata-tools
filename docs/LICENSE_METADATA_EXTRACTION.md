# Extraer y contar declaraciones de derechos

El perfil del shell `config/exports/licenses-v1.json` selecciona los valores de derechos del XML XOAI. Consultá la definición instalada para conocer los filtros y límites de su versión. Cada paquete JSONL conserva el mapeo efectivo y su manifiesto.

## Exportar una fuente

Desde el shell, sustituí el acrónimo y el directorio de salida por los de tu instalación.

```text
export-metadata --network ACRONIMO --variant original --format jsonl --mapping config/exports/licenses-v1.json --compression gzip --output /ruta/salida
```

## Contar valores

Instalá el [paquete base](../README.md#installation) en un entorno virtual con Python 3.12 o posterior y ejecutá `count-export-licenses`. Comprueba que el paquete esté `COMPLETE`, sea JSONL y que el mapeo declare `licenses`. Lee las partes listadas en el manifiesto y comprueba que el número de registros leídos coincida con `counts.exported`. Cada `data.licenses` se valida como array de cadenas. Este recuento comprueba forma y cobertura de filas. La comprobación criptográfica de las partes puede hacerse por separado con el inventario del manifiesto.

```bash
count-export-licenses /ruta/exp-UUID \
  --max-text-length 120 > licencias-valores-unicos.jsonl
```

Para cada registro, el script quita espacios exteriores con `str.strip()`, forma un conjunto de valores y aplica estos filtros:

| Criterio | Regla aplicada |
|---|---|
| Vacíos | Se descarta la cadena vacía tras quitar espacios exteriores. |
| `info:eu-repo` | Se descarta el prefijo inicial `info:eu-repo` cuando va seguido de `/` o del fin del valor, sin distinguir mayúsculas. |
| COAR | Se descartan valores que empiezan por `purl.org/coar` o `vocabularies.coar-repositories.org` seguido del fin, `/`, `?` o `#`. Se aceptan como variantes del prefijo `http://`, `https://` y `www.`, sin distinguir mayúsculas. |
| Texto largo | Se descartan cadenas de más de 120 puntos de código. Para esta regla, una URL web necesita esquema HTTP(S), hostname y ausencia de espacios o saltos de línea. Las URLs que cumplen esa condición quedan exentas del límite de 120. |

Un valor cuenta **una vez por registro** dentro de un país. Si un registro trae valores distintos, cada uno recibe su propio conteo. La salida se ordena por `recordCount` descendente y luego por `value` ascendente para desempatar.

El resultado contiene una línea JSON por valor con los campos `value` y `recordCount`. Un registro puede contribuir a varios valores. Para calcular la cobertura de una familia de licencias, agrupá las variantes dentro de cada registro antes de contar.

Para publicar los campos normalizados en SQLite, consultá la [guía de enriquecimiento](METADATA_ENRICHMENT_PACKAGE.md).
