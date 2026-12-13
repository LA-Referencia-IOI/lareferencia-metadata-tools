# Metadata enrichment packages

A package contains results for one network, snapshot and input variant. Independent producers can update a working SQLite database in successive transactions. Publishing creates a standalone edition containing `enrichments.sqlite` and `manifest.json`. Python 3.12 or newer and the standard library are sufficient. Install the base package in a virtual environment and run the commands from that environment.

## Run the rights pipeline on the harvester server

Install the base package following the [installation guide](../README.md#installation).
The installed command can call the Java shell to export the current LGK. It
builds a dictionary for that cut using taxonomy v7, generates item fields,
verifies the results and publishes an edition.

```sh
run-rights-pipeline --network PY --shell-dir "$SHELL_DIR"
```

For a fresh export, use `--shell-dir /path/to/lareferencia-shell`, set `LR_SHELL_DIR`, or run from the platform checkout with a built sibling shell. Java runs with that directory as its working directory to use the installation's configuration. Each fresh export uses a private copy of the executable JAR and extraction profile. Keep the source checkout stable throughout a run.

The default output root is `/srv/metadata-enrichments`. The operator must have write access. Override it with `--output /path/to/output`. Every invocation creates a new `<network>/run-<uuid>/` directory containing:

| Artifact | Purpose |
| --- | --- |
| `run.log` | Timestamped progress and errors |
| `inputs/`, `export.log`, `exports/exp-*/` | Copied JAR and mapping, Java output and original export for fresh LGK runs |
| `dictionary-v7.jsonl` | Distinct eligible source values, item frequencies and normalization results |
| `work.sqlite` | Working database |
| `edition/enrichments.sqlite`, `edition/manifest.json` | Published results and provenance |

A completed export can be processed again without another LGK export:

```sh
run-rights-pipeline --network PY \
  --export-dir /srv/metadata-enrichments/PY/run-UUID/exports/exp-UUID
```

The input must be a COMPLETE original JSONL export with the licenses 1.1 or 1.2 profile and its original `records.sqlite`. Checksums, sizes, identities, metadata hashes and line locators are checked. Version 1.2 also collects direct values on `dc.rights`. Both versions deliver `data.licenses` as an array of strings. A multi-network package is restricted to the selected network. A valid empty export publishes zero evaluated items.

The dictionary retains the inventory filters: omit empty strings, COAR and info:eu-repo prefixes, and text longer than 120 Unicode code points. Complete HTTP(S) URLs without whitespace are exempt from that inventory length limit. The export profile already imposes its own 300-code-point limit. Normalization runs once per distinct eligible literal, including previously unseen values. The second pass associates confirmed dictionary results with individual exported items.

Run disconnected from SSH using the server's existing process tools. For example:

```sh
nohup run-rights-pipeline --network PY --shell-dir "$SHELL_DIR" \
  > /srv/metadata-enrichments/py-launch.log 2>&1 < /dev/null &
tail -f /srv/metadata-enrichments/py-launch.log
```

A failure exits nonzero and leaves diagnostics in the run directory. A successful export can be reused with `--export-dir` after a later-stage failure. Published editions use new directories. The manifest records the source export, snapshot, checksums, source-code hashes, dictionary and producer execution. Retain the referenced export and dictionary for evidence reconstruction.

## Rights fields

The producer uses confirmed declarations from the v7 dictionary. Facet schema 4 emits:

| Field | Value construction | Examples |
| --- | --- | --- |
| `dc.rights.license_l1` | Family and instrument, grouping institutional terms | `CC_BY_NC`, `RE_INC`, `INSTITUTIONAL` |
| `dc.rights.license_l2` | L1 plus institution when applicable, known version, jurisdiction or declared country, variant and modifier | `CC_BY_NC_4.0_BR`, `INSTITUTIONAL_IPEA`, `RE_INC_1.0` |
| `dc.rights.copyright` | Confirmed notice subtype | `NOTICE`, `ALL-RIGHTS-RESERVED`, `SOME-RIGHTS-RESERVED`, `RIGHTS-RESERVED` |

Spanish declarations beginning with `Derechos de autor` produce `NOTICE` in `dc.rights.copyright`. Recognition ignores case and normalizes surrounding whitespace.

Each value occurs once per item and field. L2 preserves canonical declaration attributes, including scope. Differences between declarations sharing a facet value are retained in `details`. Count distinct items per field and value. A network's country never supplies missing jurisdiction. L2 repeats L1 when details are absent. An item containing a license and copyright receives both license fields and the copyright field. An item with only copyright receives that field alone.

The lower-level `build_rights_enrichment.py` command remains available for explicit dictionary inputs and historical recovered samples. See its `--help` for `--part`, `--closures` and `--checksums`.

## Add other producers

The Python API is `upsert_batch(database, run, items)` from `enrichment_package`, from the installed package. Each item supplies `catalogId`, `identifier`, `metadataHash`, `generatedAt` and `fields`, optionally `sourceRef`. Each occurrence has a textual `value` and optional JSON attributes.

External producers can use the [v2 enrichment return](https://github.com/lareferencia/lareferencia-platform/blob/main/docs/METADATA_EXCHANGE_FORMAT.md#8-contrato-para-devolver-enriquecimientos). A run descriptor might contain:

```json
{"network":"BR","snapshot":"4193","variant":"original","exportId":"exp-example","producer":"ods","runId":"ods-001","type":"classification","schemaVersion":"1","model":"ods-example-1"}
```

A matching return line could contain:

```json
{"exportId":"exp-example","network":"BR","catalogId":"item-001","identifier":"oai:example:1","metadataHash":"ABC123","enrichment":{"id":"ods","type":"classification","schemaVersion":"1","runId":"ods-001","generatedAt":"2026-11-22T09:00:00Z","values":{"fields":{"dc.subject.ods":[{"value":"ODS-03"},{"value":"ODS-10"}]}}}}
```

```sh
enrichments ingest work.sqlite ods.jsonl --run ods-run.json
enrichments publish work.sqlite edition-001
enrichments lookup edition-001/enrichments.sqlite --catalog-id item-001
enrichments lookup edition-001/enrichments.sqlite --identifier oai:example:1
```

Ingestion accepts JSONL and JSONL.GZ. A call commits its iterable atomically. A failed or interrupted batch rolls back. Separate files can serve as batches within an immutable run descriptor. Publish after all intended batches complete. Each result replaces the producer's entire contribution to that item. Empty `fields` records an evaluated empty result. Omitted items retain their previous results. A new run ID permits new provenance. Identity or input-hash conflicts reject the batch. The most recently committed result for each item and producer is current.

## Combine published editions

Use `enrichments merge` to build one edition for an `ImportEnrichments` rule with mappings for multiple producers. Each input is a published edition directory or the path to its manifest. For installed Argentina editions, run:

```sh
enrichments merge /srv/metadata-enrichments/ar-combined-edition \
  /volumes/tmp/data/AR/enrichments/license.manifest.json \
  /volumes/tmp/data/AR/enrichments/ford.manifest.json
```

All inputs must have the same network, snapshot and variant. The output contains the union of catalog IDs and preserves each producer's results, including empty evaluations, the order and attributes of occurrences, and run metadata. A shared ID must have the same OAI identifier and metadata hash in every input. Conflicting run metadata, duplicate results for the same catalog ID and producer, and checksum mismatches cause the merge to fail.

The new directory contains `enrichments.sqlite` and `manifest.json`. The output manifest records the input manifests and SQLite hashes. Rebuild the combined edition when either input changes. To activate it, install it and configure one rule with all desired mappings and their producer IDs.

## Install an edition for the transformer

Install the published SQLite at `{store.basepath}/{NETWORK}/enrichments/facetas.sqlite`.
For the production store this is `/volumes/tmp/data/AR/enrichments/facetas.sqlite`
for Argentina. The transformer configuration takes the simple filename
`facetas.sqlite`. Keep execution artifacts and logs in the pipeline run directory.

Copy the complete edition to a temporary file in the destination directory,
verify its size and SHA-256 against the published manifest, then atomically rename
it to `facetas.sqlite`. Keep the delivery manifest beside it as
`facetas.manifest.json`, with its file entry naming `facetas.sqlite`.

## Query and verify an edition

`lookup` uses indexes on catalog ID or OAI identifier and returns the input identity, hash and fields grouped by producer. Unknown or ambiguous identifiers fail explicitly. A consumer must compare identity, variant and metadata hash before applying results.

The [SQLite schema](../src/enrichment_package/schema.sql) defines items, runs, producer results and shared occurrences. Read clients should open with `mode=ro`. Publishing uses SQLite backup, integrity checks and a sealed database, with its size and SHA-256 recorded in the manifest. Manifest occurrence counts represent item-result links.

For facet counts using SQLite JSON functions:

```sql
SELECT o.target, json_extract(o.content, '$.value') AS facet,
       count(DISTINCT r.item) AS items
FROM results r
JOIN result_occurrences l ON l.result = r.id
JOIN occurrences o ON o.id = l.occurrence
WHERE r.producer = 'rights'
GROUP BY o.target, facet
ORDER BY o.target, items DESC;
```

## Pack calculated embeddings in SQLite

Both direct calculation and conversion publish an `embedding-vectors` v1
SQLite edition. It contains `embeddings.sqlite` and `manifest.json`.

```sh
compute-metadata-embeddings "$PREPARED_DIR" "$SQLITE_EDITION_DIR" \
  --revision "$MODEL_REVISION" --format sqlite
enrichments pack-vectors "$VECTOR_DIR" "$SQLITE_EDITION_DIR"
enrichments lookup-vector "$SQLITE_EDITION_DIR/embeddings.sqlite" \
  --network AR --catalog-id "$CATALOG_ID"
```

Use either of the first two commands with a new destination. For direct
generation, the calculator writes vector batches to a staged SQLite file.
For conversion, the input is a `COMPLETE` GZIP JSONL `embedding-vectors` v1
package with one float32 profile. Both publish the edition after validating
row counts, vector dimensions, unique identities and SQLite integrity. Keep
the source packages immutable during either operation.

### SQLite manifest and provenance

| Field | Meaning |
| --- | --- |
| `type`, `formatVersion`, `format`, `status`, `encoding` | `embedding-vectors`, `1`, `sqlite`, `COMPLETE`, `float32le`. |
| `source.input` | Input `packageId` and `manifestSha256`. With direct generation from a Java export it contains `exportId`, `manifestSha256`, `variant` and `mappingHash`. |
| `embeddings[0]` | Recipe, model and revision, dimensions, reduction method, precision, normalization and text policies. |
| `runtime`, `counts`, `truncatedInputs` | Calculation environment, row counts and truncation evidence, when available. Truncation locations always refer to the model input. |
| `files[0]` | Database path, byte size and SHA-256. |

The two publication routes resolve locations as follows:

| Route | Manifest `parts[]` | `lookup-vector` location |
| --- | --- | --- |
| Direct calculation | `sourceFile`, `sourceSha256`, `sourceBytes` and `records` for each input part. | `sourceRef.file` and its one-based `line` resolve in the input package. |
| Conversion | Original vector inventory, including `file`, `sha256`, `bytes`, `records`, `sourceFile` and `sourceSha256`. The manifest also includes `source.vectorManifestSha256`. | `sourceRef.file` and its one-based `line` resolve in the JSONL vector package. The same line in the corresponding input part identifies the text. |

### SQLite schema and encoding

The file uses SQLite application ID `0x4C524556`, `PRAGMA user_version=1`
and 16 KiB pages. Open published databases in read-only mode. The finalized
database and its manifest are sufficient for vector lookup. The input
packages remain useful for resolving provenance.

| Table | Contents |
| --- | --- |
| `package` | Single JSON metadata row with the profile, input references, counts and part inventory. The external manifest adds the database size and checksum. |
| `parts` | JSON metadata for each part, keyed by its internal integer ID. |
| `items` | Unique `(network, catalog_id)` and the corresponding part ID and one-based line. |
| `vectors` | One BLOB per item. Its length is four bytes times the published dimensions. |

The BLOB consists of contiguous IEEE 754 little-endian float32 values in
dimension order. At 512 dimensions it occupies 2,048 bytes. For example,
read a 512-dimensional BLOB in Python with `struct.unpack("<512f", blob)`.
Lookup returns the identity, embedding profile, source references and decoded
vector. Join a vector edition and a field enrichment edition by network and
catalog ID.
