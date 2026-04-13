import os
import glob
import pickle
import json
import re
from typing import List, Dict, Any
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DOCS_PATH = os.environ.get("DOCS_PATH", "/app/data/docs")
INDEX_PATH = os.environ.get("INDEX_PATH", "/app/indices")
PORT = int(os.environ.get("PORT", 5000))

embedding_model = None
index = None
documents = []
doc_metadata = []


def extract_text_from_html(html_path: str) -> Dict[str, Any]:
    with open(html_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    soup = BeautifulSoup(content, "lxml")

    title = soup.find("title")
    title = title.get_text(strip=True) if title else ""

    description = soup.find("meta", {"name": "description"})
    description = description.get("content", "") if description else ""

    sections = []
    for h1 in soup.find_all("h1"):
        section_title = h1.get_text(strip=True)
        section_content = []

        for sibling in h1.find_next_siblings():
            if sibling.name in ["h1", "h2", "h3"]:
                break
            if sibling.name in ["p", "ul", "ol", "pre", "div"]:
                text = sibling.get_text(strip=True)
                if text:
                    section_content.append(text)

        if section_content:
            sections.append({
                "title": section_title,
                "content": " ".join(section_content)
            })

    main_content = []
    for p in soup.find_all("p"):
        text = p.get_text(strip=True)
        if text and len(text) > 50:
            main_content.append(text)

    section_texts = [c[:500] for c in main_content[:5]]
    all_text = " | ".join([
        title,
        description,
        *sections[:3],
        *section_texts
    ])

    return {
        "title": title,
        "description": description,
        "sections": sections[:10],
        "content": all_text[:10000],
        "path": html_path
    }


def load_docs() -> List[Dict[str, Any]]:
    docs = []
    html_files = glob.glob(f"{DOCS_PATH}/**/*.html", recursive=True)

    for i, html_path in enumerate(html_files):
        if i % 100 == 0:
            print(f"Processing {i}/{len(html_files)}...")

        try:
            doc = extract_text_from_html(html_path)
            if doc["content"]:
                docs.append(doc)
        except Exception as e:
            print(f"Error processing {html_path}: {e}")

    return docs


def create_index(docs: List[Dict[str, Any]]) -> None:
    global embedding_model, index, documents, doc_metadata

    print("Loading embedding model...")
    embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

    print(f"Creating embeddings for {len(docs)} documents...")
    texts = [doc["content"][:2000] for doc in docs]
    embeddings = embedding_model.encode(texts, show_progress_bar=True)

    dim = embeddings.shape[1]
    index = faiss.IndexFlatL2(dim)
    index.add(embeddings.astype("float32"))

    documents = texts
    doc_metadata = [
        {
            "title": doc["title"],
            "path": doc["path"],
            "sections": doc.get("sections", [])[:5]
        }
        for doc in docs
    ]

    print(f"Index created with {index.ntotal} documents")


def save_index() -> None:
    index_file = os.path.join(INDEX_PATH, "index.faiss")
    meta_file = os.path.join(INDEX_PATH, "metadata.pkl")

    faiss.write_index(index, index_file)

    with open(meta_file, "wb") as f:
        pickle.dump({
            "documents": documents,
            "docs": doc_metadata
        }, f)

    print(f"Index saved to {INDEX_PATH}")


def load_index() -> bool:
    global index, documents, doc_metadata

    index_file = os.path.join(INDEX_PATH, "index.faiss")
    meta_file = os.path.join(INDEX_PATH, "metadata.pkl")

    if not os.path.exists(index_file):
        return False

    print("Loading embedding model...")
    embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

    index = faiss.read_index(index_file)

    with open(meta_file, "rb") as f:
        data = pickle.load(f)
        documents = data["documents"]
        doc_metadata = data["docs"]

    print(f"Index loaded with {index.ntotal} documents")
    return True


def search(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    global embedding_model, index, documents, doc_metadata

    if embedding_model is None or index is None:
        return []

    query_embedding = embedding_model.encode([query[:500]])

    distances, indices = index.search(query_embedding.astype("float32"), top_k)

    results = []
    for dist, idx in zip(distances[0], indices[0]):
        if idx < len(doc_metadata):
            results.append({
                "title": doc_metadata[idx]["title"],
                "path": doc_metadata[idx]["path"],
                "sections": doc_metadata[idx].get("sections", []),
                "distance": float(dist),
                "preview": documents[idx][:300] if idx < len(documents) else ""
            })

    return results


def ensure_index() -> None:
    if not load_index():
        print("Index not found. Creating new index...")
        docs = load_docs()
        create_index(docs)
        save_index()


@app.route("/health")
def health():
    return jsonify({"status": "ok", "documents": index.ntotal if index else 0})


@app.route("/search")
def search_api():
    query = request.args.get("q", "")
    top_k = int(request.args.get("k", 5))

    if not query:
        return jsonify({"error": "Query required"})

    results = search(query, top_k)
    return jsonify({"query": query, "results": results})


@app.route("/index", methods=["POST"])
def index_docs():
    ensure_index()
    return jsonify({"status": "indexed", "documents": index.ntotal if index else 0})


if __name__ == "__main__":
    ensure_index()
    app.run(host="0.0.0.0", port=PORT)