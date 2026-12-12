"""Combine sealed enrichment editions using SQLite's indexed joins."""
import hashlib
import json
import sqlite3
from contextlib import closing
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from .store import digest, publish, scope


def _file_identity(stat):
    """Reads may update access time without changing the sealed edition."""
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _open_manifest(source):
    path = source / 'manifest.json' if source.is_dir() else source
    raw = path.read_bytes()
    manifest = json.loads(raw)
    entries = manifest.get('files', [])
    if manifest.get('formatVersion') != 1 or len(entries) != 1:
        raise ValueError(f'{path}: expected a format 1 enrichment edition manifest')
    entry = entries[0]
    name = entry.get('path', '')
    if not name or Path(name).name != name or not name.endswith('.sqlite'):
        raise ValueError(f'{path}: expected a simple SQLite filename')
    database = (path.parent / name).resolve()
    stat = database.stat()
    if stat.st_size != entry.get('bytes') or digest(database) != entry.get('sha256'):
        raise ValueError(f'{path}: SQLite size or SHA-256 mismatch')
    provenance = {
        'manifest': path.name,
        'manifestSha256': 'sha256:' + hashlib.sha256(raw).hexdigest(),
        'sqlite': entry,
    }
    return manifest, database, stat, provenance


def _import_source(db, manifest, database):
    if db.execute('PRAGMA incoming.user_version').fetchone() != (1,):
        raise ValueError(f'{database}: expected a sealed edition')
    identity = db.execute('SELECT version,network,snapshot,variant FROM incoming.package').fetchone()
    expected = tuple(manifest.get(k) for k in ('formatVersion', 'network', 'snapshot', 'variant'))
    if identity != expected:
        raise ValueError(f'{database}: package scope differs from its manifest')
    db.execute('INSERT OR IGNORE INTO package VALUES (1,?,?,?,?)', identity)
    if scope(db) != dict(zip(('formatVersion', 'network', 'snapshot', 'variant'), identity)):
        raise ValueError(f'{database}: editions must have the same network, snapshot and variant')

    conflict = db.execute('''
        SELECT i.catalog_id FROM incoming.items i JOIN main.items d USING(catalog_id)
        WHERE d.identifier IS NOT i.identifier OR d.metadata_hash IS NOT i.metadata_hash LIMIT 1
        ''').fetchone()
    if conflict:
        raise ValueError(f'{database}: identity or metadata hash conflict for {conflict[0]}')
    conflict = db.execute('''
        SELECT i.producer,i.run_key FROM incoming.runs i JOIN main.runs d USING(producer,run_key)
        WHERE d.metadata IS NOT i.metadata LIMIT 1
        ''').fetchone()
    if conflict:
        raise ValueError(f'{database}: conflicting run provenance for {conflict[0]}/{conflict[1]}')

    db.execute('''INSERT OR IGNORE INTO main.items(catalog_id,identifier,metadata_hash)
                  SELECT catalog_id,identifier,metadata_hash FROM incoming.items''')
    db.execute('''INSERT OR IGNORE INTO main.runs(producer,run_key,metadata)
                  SELECT producer,run_key,metadata FROM incoming.runs''')
    db.execute('''INSERT OR IGNORE INTO main.occurrences(target,content)
                  SELECT target,content FROM incoming.occurrences''')
    duplicate = db.execute('''
        SELECT i.catalog_id,s.producer
        FROM incoming.results s JOIN incoming.items i ON i.id=s.item
        JOIN main.items d USING(catalog_id) JOIN main.results r ON r.item=d.id AND r.producer=s.producer
        LIMIT 1
        ''').fetchone()
    if duplicate:
        raise ValueError(f'{database}: duplicate producer result for {duplicate[0]}/{duplicate[1]}')

    results = db.execute('''
        INSERT INTO main.results(item,producer,run,generated_at,source_ref)
        SELECT d.id,s.producer,target_run.id,s.generated_at,s.source_ref
        FROM incoming.results s JOIN incoming.items i ON i.id=s.item
        JOIN main.items d USING(catalog_id) JOIN incoming.runs source_run ON source_run.id=s.run
        JOIN main.runs target_run ON target_run.producer=source_run.producer AND target_run.run_key=source_run.run_key
        ''').rowcount
    links = db.execute('''
        INSERT INTO main.result_occurrences(result,position,occurrence)
        SELECT target_result.id,l.position,target_occurrence.id
        FROM incoming.result_occurrences l JOIN incoming.results s ON s.id=l.result
        JOIN incoming.items i ON i.id=s.item JOIN main.items d USING(catalog_id)
        JOIN main.results target_result ON target_result.item=d.id AND target_result.producer=s.producer
        JOIN incoming.occurrences source_occurrence ON source_occurrence.id=l.occurrence
        JOIN main.occurrences target_occurrence
          ON target_occurrence.target=source_occurrence.target AND target_occurrence.content=source_occurrence.content
        ''').rowcount
    items = db.execute('SELECT count(*) FROM incoming.items').fetchone()[0]
    if manifest.get('counts') != dict(items=items, results=results, occurrences=links):
        raise ValueError(f'{database}: imported counts differ from the manifest')


def merge_editions(sources, destination):
    """Publish the union of two or more compatible editions in a new directory."""
    if len(sources) < 2:
        raise ValueError('Provide at least two editions')
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        work = Path(temp) / 'work.sqlite'
        lineage = []
        with closing(sqlite3.connect(work, uri=True)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            db.executescript(files(__package__).joinpath('schema.sql').read_text(encoding='utf-8'))
            for source in sources:
                manifest, database, stat, provenance = _open_manifest(Path(source))
                db.execute('ATTACH DATABASE ? AS incoming', (database.as_uri() + '?mode=ro',))
                with db:
                    _import_source(db, manifest, database)
                    if _file_identity(database.stat()) != _file_identity(stat):
                        raise ValueError(f'{database}: source changed during merge')
                db.execute('DETACH DATABASE incoming')
                lineage.append(provenance)
        return publish(work, destination, sources=lineage)
