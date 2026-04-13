"""
Index module - handles FAISS index operations for Godot Docs search.
"""
import os
import glob
import pickle
from typing import List, Dict, Any, Optional

import numpy as np
from sentence_transformers import SentenceTransformer
import faiss


class SearchIndex:
    """Manages FAISS index for semantic search"""
    
    def __init__(self, docs_path: str, index_path: str):
        self.docs_path = docs_path
        self.index_path = index_path
        self.model: Optional[SentenceTransformer] = None
        self.index: Optional[faiss.Index] = None
        self.chunks: List[str] = []
        self.chunk_metadata: List[Dict] = []
    
    def extract_chunks_from_html(self, html_path: str) -> List[Dict[str, Any]]:
        """Extract sections (chunks) from HTML"""
        from bs4 import BeautifulSoup
        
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
    
    def load_docs(self) -> List[Dict[str, Any]]:
        """Load all HTML files and extract chunks"""
        all_chunks = []
        html_files = glob.glob(f"{self.docs_path}/**/*.html", recursive=True)
        print(f"Found {len(html_files)} HTML files")
        
        for i, html_path in enumerate(html_files):
            if i % 50 == 0:
                print(f"Processing {i}/{len(html_files)}...")
            
            try:
                file_chunks = self.extract_chunks_from_html(html_path)
                all_chunks.extend(file_chunks)
            except Exception as e:
                print(f"Error: {e}")
        
        print(f"Extracted {len(all_chunks)} chunks")
        return all_chunks
    
    def build(self, chunks_data: List[Dict[str, Any]]) -> None:
        """Build FAISS index from chunks"""
        print("Loading embedding model...")
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        
        print(f"Creating embeddings for {len(chunks_data)} chunks...")
        texts = [chunk["content"][:2000] for chunk in chunks_data]
        embeddings = self.model.encode(texts, show_progress_bar=True)
        
        dim = embeddings.shape[1]
        self.index = faiss.IndexFlatIP(dim)
        faiss.normalize_L2(embeddings)
        self.index.add(embeddings.astype("float32"))
        
        self.chunks = texts
        self.chunk_metadata = [
            {
                "title": chunk["title"],
                "page_title": chunk["page_title"],
                "path": chunk["path"],
                "section_level": chunk["section_level"]
            }
            for chunk in chunks_data
        ]
        
        print(f"Index created with {self.index.ntotal} chunks")
        self.save()
    
    def save(self) -> None:
        """Save index and metadata"""
        os.makedirs(self.index_path, exist_ok=True)
        
        index_file = os.path.join(self.index_path, "index.faiss")
        meta_file = os.path.join(self.index_path, "metadata.pkl")
        
        faiss.write_index(self.index, index_file)
        with open(meta_file, "wb") as f:
            pickle.dump({
                "chunks": self.chunks,
                "metadata": self.chunk_metadata
            }, f)
        
        print(f"Index saved to {self.index_path}")
    
    def load(self) -> bool:
        """Load existing index"""
        index_file = os.path.join(self.index_path, "index.faiss")
        meta_file = os.path.join(self.index_path, "metadata.pkl")
        
        if not os.path.exists(index_file):
            return False
        
        print("Loading embedding model...")
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        
        self.index = faiss.read_index(index_file)
        with open(meta_file, "rb") as f:
            data = pickle.load(f)
            self.chunks = data["chunks"]
            self.chunk_metadata = data["metadata"]
        
        print(f"Index loaded with {self.index.ntotal} chunks")
        return True
    
    def ensure(self) -> None:
        """Ensure index exists, build if not"""
        if not self.load():
            print("Building new index...")
            docs = self.load_docs()
            self.build(docs)
    
    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search using cosine similarity"""
        if self.model is None or self.index is None:
            return []
        
        query_embedding = self.model.encode([query[:500]])
        faiss.normalize_L2(query_embedding)
        scores, indices = self.index.search(query_embedding.astype("float32"), top_k)
        
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < len(self.chunk_metadata):
                results.append({
                    "title": self.chunk_metadata[idx]["title"],
                    "page_title": self.chunk_metadata[idx]["page_title"],
                    "path": self.chunk_metadata[idx]["path"],
                    "section_level": self.chunk_metadata[idx]["section_level"],
                    "score": float(score),
                    "content": self.chunks[idx]
                })
        
        return results
    
    @property
    def is_loaded(self) -> bool:
        return self.index is not None
    
    @property
    def count(self) -> int:
        return self.index.ntotal if self.index else 0