#!/usr/bin/env python3
"""
Index Builder for Godot Docs
Extracts chunks from HTML files and builds FAISS index
Run: python index_builder.py
"""
import os
import glob
import pickle
from typing import List, Dict, Any

from bs4 import BeautifulSoup
import numpy as np
from sentence_transformers import SentenceTransformer
import faiss

DOCS_PATH = os.environ.get("DOCS_PATH", "data/docs")
INDEX_PATH = os.environ.get("INDEX_PATH", "indices")


def extract_chunks_from_html(html_path: str) -> List[Dict[str, Any]]:
    """Extract sections (chunks) from HTML - each h1/h2/h3 becomes a chunk"""
    with open(html_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    soup = BeautifulSoup(content, "lxml")

    page_title = soup.find("title")
    page_title = page_title.get_text(strip=True) if page_title else ""

    chunks = []
    headers = soup.find_all(["h1", "h2", "h3"])

    for header in headers:
        header_text = header.get_text(strip=True)
        if not header_text:
            continue

        section_content = []
        for sibling in header.find_next_siblings():
            if sibling.name in ["h1", "h2", "h3"]:
                break
            if sibling.name in ["nav", "footer", "script", "style"]:
                continue
            text = sibling.get_text(strip=True)
            if text and len(text) > 20:
                section_content.append(text)

        if section_content:
            full_content = f"{header_text}. {' '.join(section_content)}"
            chunks.append({
                "title": header_text,
                "page_title": page_title,
                "content": full_content[:3000],
                "path": html_path,
                "section_level": header.name
            })

    if not chunks:
        main_content = []
        for p in soup.find_all("p"):
            text = p.get_text(strip=True)
            if text and len(text) > 50:
                main_content.append(text)

        if main_content:
            chunks.append({
                "title": page_title,
                "page_title": page_title,
                "content": " | ".join(main_content[:5])[:3000],
                "path": html_path,
                "section_level": "page"
            })

    return chunks


def load_docs() -> List[Dict[str, Any]]:
    """Load all HTML files and extract chunks"""
    all_chunks = []
    html_files = glob.glob(f"{DOCS_PATH}/**/*.html", recursive=True)
    print(f"Found {len(html_files)} HTML files")

    for i, html_path in enumerate(html_files):
        if i % 50 == 0:
            print(f"Processing {i}/{len(html_files)}...")

        try:
            file_chunks = extract_chunks_from_html(html_path)
            all_chunks.extend(file_chunks)
        except Exception as e:
            print(f"Error: {e}")

    print(f"Extracted {len(all_chunks)} chunks")
    return all_chunks


def build_index(chunks_data: List[Dict[str, Any]]) -> None:
    """Build FAISS index from chunks"""
    print("Loading embedding model...")
    model = SentenceTransformer("all-MiniLM-L6-v2")

    print(f"Creating embeddings for {len(chunks_data)} chunks...")
    texts = [chunk["content"][:2000] for chunk in chunks_data]
    embeddings = model.encode(texts, show_progress_bar=True)

    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    faiss.normalize_L2(embeddings)
    index.add(embeddings.astype("float32"))

    metadata = [
        {
            "title": chunk["title"],
            "page_title": chunk["page_title"],
            "path": chunk["path"],
            "section_level": chunk["section_level"]
        }
        for chunk in chunks_data
    ]

    print(f"Index created with {index.ntotal} chunks")
    save_index(index, texts, metadata)


def save_index(index, texts, metadata) -> None:
    """Save index and metadata to files"""
    os.makedirs(INDEX_PATH, exist_ok=True)

    index_file = os.path.join(INDEX_PATH, "index.faiss")
    meta_file = os.path.join(INDEX_PATH, "metadata.pkl")

    faiss.write_index(index, index_file)
    with open(meta_file, "wb") as f:
        pickle.dump({
            "chunks": texts,
            "metadata": metadata
        }, f)

    print(f"Index saved to {INDEX_PATH}")


def main():
    print("Building Godot Docs index...")
    print(f"  Docs path: {DOCS_PATH}")
    print(f"  Index path: {INDEX_PATH}")

    chunks = load_docs()
    build_index(chunks)

    print("Done!")


if __name__ == "__main__":
    main()