import hashlib
from pathlib import Path
import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from storage import DATA, ROOT


def collection():
    ONNXMiniLM_L6_V2.DOWNLOAD_PATH = DATA / "embedding_model"
    embedding = ONNXMiniLM_L6_V2()
    client = chromadb.PersistentClient(path=str(DATA / "vectors"))
    return client.get_or_create_collection("verdant_policies", embedding_function=embedding, metadata={"hnsw:space": "cosine"})


def build_index():
    files = sorted((ROOT / "policies").glob("*.md"))
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()
    marker = DATA / "index.sha256"
    store = collection()
    if marker.exists() and marker.read_text() == digest and store.count():
        return {"documents": len(files), "chunks": store.count(), "embedding": "all-MiniLM-L6-v2 (384 dimensions)"}
    ids, texts, metadata = [], [], []
    for path in files:
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ")
        policy_id = title.split(" | ")[-1]
        words = text.split()
        for start in range(0, len(words), 130):
            chunk = " ".join(words[start:start + 160])
            ids.append(f"{path.stem}-{start}")
            texts.append(chunk)
            metadata.append({"source": path.name, "policy_id": policy_id, "chunk": start // 130 + 1})
    store.upsert(ids=ids, documents=texts, metadatas=metadata)
    stale = set(store.get()["ids"]) - set(ids)
    if stale:
        store.delete(ids=list(stale))
    marker.write_text(digest)
    return {"documents": len(files), "chunks": len(ids), "embedding": "all-MiniLM-L6-v2 (384 dimensions)"}


def search_policies(query: str) -> dict:
    if not query.strip():
        return {"error": "A search question is required."}
    store = collection()
    if not store.count():
        return {"error": "Build the knowledge index first."}
    result = store.query(query_texts=[query], n_results=min(4, store.count()))
    passages = [{**meta, "text": text, "distance": round(distance, 4)}
                for meta, text, distance in zip(result["metadatas"][0], result["documents"][0], result["distances"][0])]
    return {"passages": passages, "note": "Nearest passages are evidence candidates. Do not infer rules absent from their text."}
