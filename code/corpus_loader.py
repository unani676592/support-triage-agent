"""
Corpus Loader: Loads and indexes support documentation for retrieval.
"""

import os
import json
from pathlib import Path
from typing import Dict, List, Tuple
import re


class CorpusLoader:
    """Loads and indexes support documentation from data/ directory."""
    
    def __init__(self, corpus_root: str = "data"):
        self.corpus_root = Path(corpus_root)
        self.docs = {}  # {doc_path: {title, content, product}}
        self.index = {}  # {product: [doc_paths]}
        self.load_corpus()
    
    def load_corpus(self):
        """Load all markdown files from corpus."""
        products = ["devplatform", "claude", "visa"]
        
        for product in products:
            product_dir = self.corpus_root / product
            if not product_dir.exists():
                continue
            
            self.index[product] = []
            
            # Recursively walk all markdown files
            for md_file in product_dir.rglob("*.md"):
                rel_path = str(md_file.relative_to(self.corpus_root))
                
                try:
                    with open(md_file, "r", encoding="utf-8") as f:
                        content = f.read()
                    
                    # Extract title from filename or first heading
                    title = self._extract_title(md_file.name, content)
                    
                    self.docs[rel_path] = {
                        "title": title,
                        "content": content,
                        "product": product,
                        "path": rel_path
                    }
                    self.index[product].append(rel_path)
                except Exception as e:
                    print(f"Warning: Failed to load {md_file}: {e}")
    
    def _extract_title(self, filename: str, content: str) -> str:
        """Extract title from markdown file."""
        # Try to get first heading
        match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        if match:
            return match.group(1).strip()
        
        # Fallback to filename without extension
        return filename.replace(".md", "").replace("-", " ").title()
    
    def get_docs_for_product(self, product: str) -> List[Dict]:
        """Get all docs for a specific product."""
        if product not in self.index:
            return []
        
        docs = []
        for doc_path in self.index[product]:
            if doc_path in self.docs:
                docs.append(self.docs[doc_path])
        
        return docs
    
    def search(self, query: str, product: str = None, top_k: int = 5) -> List[Tuple[str, Dict, float]]:
        """
        Simple keyword-based search for relevant documents.
        Returns: [(relevance_score, doc_path, doc_dict), ...]
        """
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        results = []
        
        # Determine which products to search
        search_products = [product] if product else list(self.index.keys())
        
        for prod in search_products:
            for doc_path in self.index.get(prod, []):
                doc = self.docs.get(doc_path)
                if not doc:
                    continue
                
                # Calculate relevance score based on keyword matches
                content_lower = doc["content"].lower()
                title_lower = doc["title"].lower()
                
                # Weight title matches higher
                title_matches = sum(1 for word in query_words if word in title_lower)
                content_matches = sum(1 for word in query_words if word in content_lower)
                
                # Bonus for exact phrase match
                exact_match_bonus = 10 if query_lower in content_lower or query_lower in title_lower else 0
                
                score = (title_matches * 5) + (content_matches * 1) + exact_match_bonus
                
                if score > 0:
                    results.append((score, doc_path, doc))
        
        # Sort by relevance and return top_k
        results.sort(key=lambda x: x[0], reverse=True)
        return results[:top_k]
    
    def get_doc(self, doc_path: str) -> Dict:
        """Get a specific document by path."""
        return self.docs.get(doc_path)
    
    def all_docs(self) -> Dict:
        """Get all loaded documents."""
        return self.docs.copy()


if __name__ == "__main__":
    loader = CorpusLoader()
    print(f"Loaded {len(loader.docs)} documents")
    print(f"Products: {list(loader.index.keys())}")
    
    # Test search
    results = loader.search("test expiration", "devplatform", top_k=3)
    print(f"\nSearch results for 'test expiration':")
    for score, path, doc in results:
        print(f"  {score}: {path}")
