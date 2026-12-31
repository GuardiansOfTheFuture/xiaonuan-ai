"""Read metadata in bounded batches. Only fetch text for the requested document."""
from pathlib import Path


def catalog(collection, batch_size=512):
    docs = {}
    offset = 0
    while True:
        batch = collection.get(include=["metadatas"], limit=batch_size, offset=offset)
        rows = batch.get("metadatas") or []
        for meta in rows:
            if not meta or not meta.get("document_id"):
                continue
            key = meta["document_id"]
            doc = docs.setdefault(key, {
                "document_id": key, "file_name": meta.get("file_name", "未知"),
                "file_type": meta.get("file_type", "未知"), "chunk_count": 0,
                "status": "ready",
            })
            doc["chunk_count"] += 1
        offset += len(rows)
        if len(rows) < batch_size:
            break
    return sorted(docs.values(), key=lambda d: (d["file_name"].casefold(), d["document_id"])), offset


def document_chunks(collection, document_id):
    result = collection.get(where={"document_id": document_id}, include=["documents", "metadatas"])
    chunks = [{"content": text, "meta": meta} for text, meta in
              zip(result.get("documents") or [], result.get("metadatas") or [])]
    return sorted(chunks, key=lambda c: c["meta"].get("chunk_index", 0))


def clean_filename(name):
    return Path((name or "").replace("\\", "/")).name.strip()


async def copy_upload(upload, target, max_bytes):
    written = 0
    while True:
        block = await upload.read(256 * 1024)
        if not block:
            return written
        written += len(block)
        if written > max_bytes:
            raise OverflowError
        target.write(block)
