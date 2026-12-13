# Procesamiento incremental de metadatos, embeddings y clasificación FORD

**Informe del 12 de diciembre de 2026 · Uruguay · Snapshots 4186 y 4198**

De los 30.820 registros vigentes en Uruguay, **71 requerirían calcular un
embedding y una clasificación FORD** si se conservan los modelos y la receta
anteriores. Los otros 30.749 podrían reutilizar sus resultados (99,77 %).

La comprobación llegó hasta la comparación del texto exacto de entrada a
Gemma. Se verificaron los artefactos anteriores y se prepararon los textos
candidatos en memoria. Quedan pendientes el cálculo de los 71 vectores, la
inferencia y la publicación de una edición consolidada. El porcentaje mide
registros reutilizables en este caso, no tiempo de ejecución ni ahorro medido
en GPU.

## 1. Qué se comprobó

El comando `export-metadata --since-export` ya está implementado en la rama
`codex/rc6-pre` del [exportador](https://github.com/lareferencia/lareferencia-core-lib/commit/88a332dbfd82d4171bb9f6696dbfa99b1d7fcbc8)
y el [shell](https://github.com/lareferencia/lareferencia-shell/commit/10176874c4992716ae9a49ea909dabdb1929bc5e).
La prueba se ejecutó con clases aisladas, sin reemplazar el shell instalado.
El diseño de procesamiento de las secciones 3 a 5 queda **pendiente de decisión e implementación**.

### Selección y trazabilidad

Se usaron originales de todos los activos, sin `--valid-only`, con el
`mapping.json` de la base, perfil `bibliographic-roles` **1.0**. La campaña
histórica de clasificación seleccionaba válidos con título. En Uruguay se
pudo vincular la totalidad de la base con sus textos, vectores y resultados
FORD. Los 30.820 registros de destino figuraban como válidos y las 70 altas
tenían título. En otras redes hay que comprobar ambas poblaciones por separado.

| Artefacto | Identificador o referencia |
|---|---|
| Export completo de origen, 4186 | `exp-01b83c75-1d65-4883-bd8c-d22fa911f847` |
| Export incremental, 4186 → 4198 | `exp-d76fa852-eb19-49ed-b4b1-4e29fb5b0be5` |
| Export completo de control, 4198 | `exp-b611ad0f-e7b9-4fec-8a7a-3df9ab18fb47` |
| Repetición sobre 4198 | `exp-e63d7e7c-1e0e-4498-993e-dc3158d9f643` |
| Repetición desde el lote vacío | `exp-982bfcd9-478e-4c09-8391-f1d473c02a9a` |
| Textos de clasificación de origen | `cls-0f11c27a-1772-4ebf-94e7-d282a8e3ecea` |
| Modelo FORD y política | `FORD-2026-11`, `all-predictions` |

Se comprobaron los SHA-256 de los archivos y los enlaces entre el manifiesto
del export, su índice, el paquete de textos, los vectores y la ejecución FORD.
Los 30.752 IDs de origen tenían texto, vector y resultado. Se cotejaron también
el identificador OAI y el hash de metadata de cada resultado con el export.

### Resultados del recorrido

| Paso | Resultado |
|---|---:|
| Incluidos en 4186 | 30.752 |
| Altas | 70 |
| Bajas | 2 |
| Registros existentes con hash de XML diferente | 30.741 |
| Registros existentes con el mismo hash de XML | 9 |
| Filas emitidas por el incremental | 30.811 |
| Incluidos en 4198 | 30.820 |

Aplicando las dos bajas y reemplazando o agregando las filas emitidas se
recuperó el export completo de destino, con **cero diferencias** en identidad,
hash y datos proyectados. Las dos repeticiones emitieron cero registros y
conservaron el inventario de 30.820 activos.

De las 30.741 actualizaciones, **30.738 conservaron exactamente el mismo
`data`**. Cambiar el hash del XML alcanza para volver a exportar el registro,
pero por sí solo no demuestra un cambio bibliográfico. La comparación tampoco
permite atribuir todos esos cambios a una única causa.

## 2. Cómo se obtuvieron los 71 candidatos

1. Se cruzaron los JSONL por `(network, catalogId)` y se comparó el objeto
   `data` preservando el orden de los arrays. Quedaron 70 altas y 3 actualizaciones.
2. Se verificaron las huellas de los modelos históricos `lid.176.ftz` y
   `role.bin`. Se repitieron la anotación y la composición de texto para esos
   73 registros. Para los tres actualizados se reprodujo además el texto
   anterior y se comprobó su igualdad con el almacenado en el paquete `cls-…`.
3. La receta `titles-abstracts-by-language-v1` agrupó títulos y resúmenes
   aceptados por idioma, con `includeFallback=false`, modo `predict` y formato
   `gemma-classification`. Se comparó el texto completo, incluido el prefijo
   literal `task: classification | query: ` y los saltos de línea.

| Campos que cambiaron en un registro existente | ¿Cambió el texto? |
|---|---|
| `titles` y `descriptions` | Sí |
| `descriptions` y `types` | No |
| `descriptions` | No |

Las 70 altas generaron texto. Por tanto, quedaron **70 + 1 = 71** entradas
para cálculo y **9 + 30.738 + 2 = 30.749** resultados reutilizables.
La referencia de vectores fue `google/embeddinggemma-2`, revisión
`f9972ac22e696a105c482202646979e33e4b5a1e`, 768 dimensiones, normalización
L2, FP32 y truncamiento a 8.192 tokens. Los vectores de búsqueda tienen
otra receta y deben tratarse por separado.

## 3. Propuesta para metadata-tools

La unidad de trabajo sería una red y un proceso, por ejemplo, clasificación
FORD de UY. La base sería la última ejecución publicada correctamente.
El export y sus índices permanecerían inmutables. El catálogo, la validación
y los contratos del harvester seguirían sin cambios.

| Etapa | Comparación | Trabajo necesario |
|---|---|---|
| Selección | Inventario actual, bajas, validez y cobertura anterior | Retirar salidas y preparar altas o reingresos sin resultado compatible. |
| Proyección | `dataHash` y configuración del anotador | Anotar solo cuando cambie la entrada o el anotador. |
| Texto | `textHash` y configuración del codificador | Calcular el vector cuando cambie el texto efectivo o el codificador. |
| Predicción | Vector efectivamente utilizado y configuración FORD | Ejecutar el clasificador si cambió el vector o el clasificador. |
| Publicación | Inventario de destino y resultados por ID | Unir resultados nuevos y reutilizados, reconciliar y publicar. |

`dataHash` sería el SHA-256 del JSON de `data` en UTF-8 según
`export-json-v1`, con claves ordenadas recursivamente, sin espacios de
formato y con arrays en su orden original. `textHash` sería el SHA-256 de
los bytes UTF-8 del texto final que se entrega al calculador. Ambas huellas
serían internas. Una corrección de etiquetas de referencia debe actualizar
las etiquetas y la evaluación aunque se conserve el vector y la predicción.

Las configuraciones se registrarían una vez por ejecución. Para el anotador
importan las reglas, el perfil resuelto y los hashes de ambos modelos. Para
el codificador importan la revisión, dimensiones, precisión, normalización y
política de tokens. Para FORD importan el modelo, su índice de entrenamiento,
parámetros y política de decisión. Si cambia un procesador, hay que revisar
también los `KEEP` afectados. Si faltan sus entradas anteriores, se necesita
recuperarlas o generar una base completa antes de continuar.

## 4. Estado y publicación propuestos

Se evaluaron dos opciones. Reconstruir las huellas desde los paquetes
históricos evita mantener otro índice, pero obliga a recorrer y conservar
varias generaciones. La alternativa recomendada es crear un
`processing.sqlite` acumulado por red y proceso, separado del
`inventory.sqlite` que pertenece al export. Se podría inicializar una vez
desde los paquetes históricos verificados.

El índice conservaría por registro la identidad, el hash de metadata vigente,
`dataHash`, `textHash`, el estado y referencias a las ejecuciones de
anotación, vectorización y clasificación. Las huellas permiten decidir qué
reutilizar. Para recuperar el contenido también hay que conservar los
artefactos referenciados o una edición consolidada.

Cada ejecución produciría un lote de trabajo y, tras verificarlo, ediciones
completas de vectores y enriquecimientos. Esto implica copiar datos SQLite,
pero permite consumir cada edición de forma independiente. Solo se enviarían
a la GPU los textos o vectores pendientes. La selección debe hacerse antes
de la inferencia. El filtro `--catalog-ids` del productor FORD interviene al
escribir los resultados.

Al reutilizar un resultado, la nueva edición debe reflejar la identidad y el
hash vigentes y conservar la referencia a la ejecución original que lo produjo.
El escritor actual exige un único snapshot por edición. `enrichments merge`
combina productores compatibles del mismo snapshot. Avanzar de un snapshot
a otro requiere una operación de consolidación específica.

## 5. Próxima decisión y criterios de aceptación

Queda por acordar si se adopta el índice acumulado con ediciones completas.
Las etapas sugeridas son inicializar el índice, preparar el lote pendiente
y consolidar los resultados en una edición nueva.

- Reproducir en UY los 73 candidatos a anotación y los 71 textos pendientes.
- Verificar que las 30.749 reutilizaciones conserven los vectores y las
  predicciones originales y que las dos bajas desaparezcan.
- Registrar por ID la pérdida de texto utilizable para retirar resultados
  obsoletos. Distinguirla de un error, que debe bloquear la publicación.
- Probar cambios de etiquetas, modelos, validez, filtros, reingresos y lotes
  vacíos. Repetir un lote sin duplicar resultados.
- Comparar la edición consolidada con un procesamiento completo de control.
  Verificar cobertura, identidad, etiquetas, predicciones y tolerancias
  numéricas de los vectores. Conservar la edición anterior ante fallos.

## Referencias

- [Contrato del inventario incremental de la plataforma](https://github.com/lareferencia/lareferencia-platform/blob/9d18a7f5d152154afda2ee86b07075a7470d6a64/docs/METADATA_EXCHANGE_FORMAT.md#61-inventario-incremental)
- [Preparación de metadata y cálculo de vectores](EMBEDDING_METADATA.md)
- [Anotación bibliográfica](../src/lareferencia_embedding_metadata/prepare.py) y [receta de clasificación](../src/lareferencia_embedding_metadata/classification.py)
- [Escritura de vectores SQLite](../src/enrichment_package/embeddings.py) y [contrato de enriquecimientos](METADATA_ENRICHMENT_PACKAGE.md)
