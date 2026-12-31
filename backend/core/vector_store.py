"""
ChromaDB 向量库
Author: ch
"""

import os
from langchain_chroma import Chroma
from backend.config import settings
from backend.core.embeddings import get_embeddings

COLLECTION = "knowledge_base"


def get_vector_store():
    os.makedirs(settings.chroma_persist_dir, exist_ok=True)
    return Chroma(
        collection_name=COLLECTION,
        embedding_function=get_embeddings(),
        persist_directory=settings.chroma_persist_dir,
    )


def add_chunks(chunks: list):
    if chunks:
        get_vector_store().add_documents(chunks)


def search(query: str, k=5):
    return get_vector_store().similarity_search_with_score(query, k=k)


def get_all_chunks() -> list:
    """获取所有块 — 管理后台查看用"""
    store = get_vector_store()
    collection = store._collection
    result = collection.get(include=["documents", "metadatas"])
    return [
        {"content": d, "metadata": m}
        for d, m in zip(result.get("documents", []), result.get("metadatas", []))
    ]


def get_document_summary():
    from backend.utils.admin_documents import catalog
    return catalog(get_vector_store()._collection)


def get_document_list() -> list[dict]:
    return get_document_summary()[0]


def get_document_chunks(document_id: str):
    from backend.utils.admin_documents import document_chunks
    return document_chunks(get_vector_store()._collection, document_id)


def delete_by_doc_id(document_id: str):
    store = get_vector_store()
    store._collection.delete(where={"document_id": document_id})
