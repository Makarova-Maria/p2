"""Ingestion -> chunking -> embedding -> загрузка в pgvector.

Повторный запуск безопасен: неизменённые файлы пропускаются (сравнение SHA-256),
изменённые перезаписываются, удалённые из источника убираются из индекса.
"""
import hashlib
import io
import os
import time
from pathlib import Path

import psycopg
from minio import Minio

from chunking import make_chunks
from common import PG_DSN, embed

BUCKET = "documents"
SOURCE = Path("/data/docs")
EXTENSIONS = {".pdf", ".docx"}


def connect_minio():
    client = Minio(os.environ["MINIO_ENDPOINT"], os.environ["MINIO_USER"],
                   os.environ["MINIO_PASSWORD"], secure=False)
    for attempt in range(30):
        try:
            if not client.bucket_exists(BUCKET):
                client.make_bucket(BUCKET)
            return client
        except Exception as e:
            print(f"MinIO ещё не готов ({attempt + 1}/30): {e}")
            time.sleep(2)
    raise SystemExit("MinIO недоступен")


def sync_source(client):
    """Источник (папка вместо корпоративной шары) -> raw-слой в MinIO."""
    local = {p.name: p for p in SOURCE.iterdir() if p.suffix.lower() in EXTENSIONS}
    for name, path in local.items():
        data = path.read_bytes()
        client.put_object(BUCKET, name, io.BytesIO(data), len(data))
    for obj in client.list_objects(BUCKET):
        if obj.object_name not in local:
            client.remove_object(BUCKET, obj.object_name)
    print(f"[1] ingestion: в MinIO {len(local)} файлов")


def main():
    client = connect_minio()
    sync_source(client)
    failed = 0
    with psycopg.connect(PG_DSN, autocommit=True) as db:
        known = dict(db.execute("SELECT file_name, file_hash FROM documents").fetchall())
        names = []
        for obj in client.list_objects(BUCKET):
            name = obj.object_name
            names.append(name)
            response = client.get_object(BUCKET, name)
            data = response.read()
            response.close()
            response.release_conn()
            digest = hashlib.sha256(data).hexdigest()
            if known.get(name) == digest:
                print(f"    {name}: без изменений, пропуск")
                continue
            try:
                chunks = make_chunks(name, data)
                if not chunks:
                    raise ValueError("нет текста (возможно, скан — нужен OCR)")
                print(f"[2] chunking: {name} -> {len(chunks)} чанков")
                vectors = embed([f"{section}. {text}" for section, text in chunks])
                print(f"[3] embedding: {name} -> {len(vectors)} векторов")
                with db.transaction():   # документ заменяется целиком или не меняется
                    db.execute("DELETE FROM documents WHERE file_name = %s", (name,))
                    doc_id = db.execute(
                        "INSERT INTO documents (file_name, file_hash, chunk_count) "
                        "VALUES (%s, %s, %s) RETURNING doc_id",
                        (name, digest, len(chunks))).fetchone()[0]
                    with db.cursor() as cur:
                        cur.executemany(
                            "INSERT INTO chunks (doc_id, chunk_no, section, content, embedding) "
                            "VALUES (%s, %s, %s, %s, %s::vector)",
                            [(doc_id, i, s, t, v)
                             for i, ((s, t), v) in enumerate(zip(chunks, vectors))])
                print(f"[4] загрузка: {name} записан в pgvector")
            except Exception as e:
                failed += 1
                print(f"    ОШИБКА {name}: {e}")
        for name in set(known) - set(names):
            db.execute("DELETE FROM documents WHERE file_name = %s", (name,))
            print(f"    {name}: удалён из индекса")
        docs, total = db.execute(
            "SELECT count(*), coalesce(sum(chunk_count), 0) FROM documents").fetchone()
    print(f"Готово: документов {docs}, чанков {total}, ошибок {failed}")
    if docs == 0:
        raise SystemExit("Ни один документ не загружен")


if __name__ == "__main__":
    main()
