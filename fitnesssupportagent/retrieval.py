"""
RAG pipeline with FAISS for semantic search over service manuals.

This module provides:
1. ManualIngestionService - PDF ingestion with text extraction
2. FAISSVectorStore - Semantic search using sentence-transformers embeddings + FAISS
3. RAGService - Full retrieval-augmented generation pipeline

Features:
- Sentence-transformers for fast, local embeddings (no API calls)
- FAISS for efficient similarity search at scale
- Per-model vector stores for isolated search
- Graceful fallback to keyword search if embeddings unavailable
"""

from __future__ import annotations

import os
import pickle
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

import numpy as np

from .demo_data import CATALOG, ISSUE_PLAYBOOKS, MANUAL_LIBRARY


@dataclass
class Document:
    """Represents a chunk of text from a manual."""
    id: str
    content: str
    source: str  # model_id
    topic: str   # manual section topic
    embedding: np.ndarray | None = None  # Vector embedding
    metadata: dict[str, Any] = field(default_factory=dict)


class ManualIngestionService:
    """
    PDF ingestion service that processes manual content.
    
    In production, this would:
    1. Load actual PDF files from storage
    2. Extract text using PyPDF2 or pdfplumber
    3. Chunk large documents (500-1000 tokens per chunk)
    4. Add metadata (page number, section, etc.)
    """

    def __init__(self):
        self.ingested_documents: dict[str, list[Document]] = {}

    def ingest_manual_for_model(self, model_id: str) -> list[Document]:
        """Ingest all manual sections for a given model."""
        if model_id in self.ingested_documents:
            return self.ingested_documents[model_id]

        documents = []
        model_manual = MANUAL_LIBRARY.get(model_id, {})
        
        if not CATALOG.get(model_id):
            return documents
            
        model_name = CATALOG[model_id]["display_name"]

        for topic, content in model_manual.items():
            # In production: split large content into chunks
            # For now: one document per topic
            doc = Document(
                id=f"doc-{uuid4().hex[:8]}",
                content=content,
                source=model_id,
                topic=topic,
                metadata={
                    "model_id": model_id,
                    "model_name": model_name,
                    "topic_title": ISSUE_PLAYBOOKS.get(topic, {}).get("title", topic),
                    "page_type": "service_manual",
                }
            )
            documents.append(doc)

        self.ingested_documents[model_id] = documents
        return documents

    def ingest_all_manuals(self) -> dict[str, list[Document]]:
        """Ingest manuals for all models in the catalog."""
        for model_id in CATALOG.keys():
            self.ingest_manual_for_model(model_id)
        return self.ingested_documents


class FAISSVectorStore:
    """
    FAISS-based vector store for semantic search with keyword fallback.
    
    Uses sentence-transformers for embeddings:
    - Model: "all-MiniLM-L6-v2" (fast, 384-dim, good for domain)
    - Lazy loading: embeddings model loaded on first use
    - Fallback: Simple keyword search if embeddings unavailable
    - Per-model indices: FIT-TR-2000, FIT-BK-1000, etc. have separate FAISS indices
    """

    def __init__(self):
        self.documents: dict[str, list[Document]] = {}  # model_id -> documents
        self.indices: dict[str, Any] = {}  # model_id -> FAISS index
        self.embeddings_model = None  # Lazy-loaded
        self._embedding_dim = 384  # all-MiniLM-L6-v2 dimension
        self._embeddings_available = True  # Try embeddings first
        self._keyword_weights: dict[str, dict[str, float]] = {}  # Fallback keyword weights

    def _get_embeddings_model(self):
        """Lazy-load sentence-transformers model."""
        if not self._embeddings_available:
            return None
            
        if self.embeddings_model is None:
            try:
                from sentence_transformers import SentenceTransformer
                print("Loading sentence-transformers model (first time ~30-60s, no downloads needed on subsequent runs)...")
                self.embeddings_model = SentenceTransformer("all-MiniLM-L6-v2")
                print("✓ FAISS embeddings model loaded")
                self._embeddings_available = True
            except Exception as e:
                print(f"⚠ FAISS embeddings unavailable, using keyword fallback: {type(e).__name__}")
                self._embeddings_available = False
                return None
        return self.embeddings_model

    def _embed(self, text: str) -> np.ndarray | None:
        """Embed text using sentence-transformers, returns None if unavailable."""
        model = self._get_embeddings_model()
        if model is None:
            return None
        return model.encode(text, convert_to_numpy=True)

    def _keyword_score(self, query: str, doc: Document, weights: dict[str, float]) -> float:
        """Fallback: Score document using keyword matching (TF-IDF style)."""
        import re
        
        def tokenize(text: str) -> set[str]:
            text = re.sub(r'[^\w\s]', ' ', text.lower())
            words = text.split()
            return set(w for w in words if len(w) > 2)
        
        query_terms = tokenize(query)
        doc_terms = tokenize(doc.content)
        
        score = 0.0
        for term in query_terms:
            if term in doc_terms:
                score += weights.get(term, 1.0)
            # Bonus for topic match
            if term.replace('_', ' ') in doc.topic.replace('_', ' '):
                score += 2.0
            # Bonus for term in title
            topic_title = doc.metadata.get("topic_title", "").lower()
            if term in topic_title:
                score += 1.5
        
        return score

    def add_documents(self, model_id: str, documents: list[Document]) -> None:
        """
        Add documents to FAISS index (or keyword store if FAISS unavailable).
        
        Args:
            model_id: e.g., "FIT-TR-2000"
            documents: List of Document objects
        """
        import faiss
        import re
        
        if not documents:
            return

        self.documents[model_id] = documents
        
        # Try FAISS embeddings first
        try:
            embeddings = []
            for doc in documents:
                embedding = self._embed(doc.content)
                if embedding is None:
                    raise ValueError("Embeddings unavailable")
                doc.embedding = embedding
                embeddings.append(embedding)

            # Create FAISS index
            embeddings_array = np.array(embeddings, dtype=np.float32)
            index = faiss.IndexFlatL2(self._embedding_dim)
            index.add(embeddings_array)
            self.indices[model_id] = index
            print(f"✓ Indexed {len(documents)} documents (FAISS) for {model_id}")
        except Exception as e:
            # Fallback to keyword-based indexing
            print(f"ℹ Using keyword-based search fallback for {model_id}")
            self._embeddings_available = False
            
            # Compute TF-IDF style weights for keyword search
            term_doc_count: dict[str, int] = {}
            term_total_count: dict[str, int] = {}
            
            for doc in documents:
                words = re.findall(r'\b\w{3,}\b', doc.content.lower())
                for term in set(words):
                    term_doc_count[term] = term_doc_count.get(term, 0) + 1
                    term_total_count[term] = term_total_count.get(term, 0) + 1
            
            n_docs = len(documents)
            weights = {}
            for term, doc_count in term_doc_count.items():
                tf = term_total_count[term] / n_docs
                idf = (n_docs / (1 + doc_count)) ** 0.5
                weights[term] = tf * idf
            
            self._keyword_weights[model_id] = weights
            print(f"✓ Indexed {len(documents)} documents (keyword fallback) for {model_id}")

    def similarity_search(
        self,
        model_id: str,
        query: str,
        top_k: int = 2,
        topic_filter: str | None = None
    ) -> list[Document]:
        """
        Search for similar documents using FAISS (or keyword fallback).
        
        Args:
            model_id: Model to search in
            query: Search query text
            top_k: Number of results to return
            topic_filter: Optional filter by topic (e.g., "parts_lookup")
        
        Returns:
            List of Document objects sorted by relevance
        """
        if model_id not in self.documents:
            return []

        docs = self.documents[model_id]
        if not docs:
            return []
        
        # Try FAISS first
        if model_id in self.indices and self._embeddings_available:
            try:
                # Embed the query
                query_embedding = self._embed(query)
                if query_embedding is not None:
                    query_embedding = np.array([query_embedding], dtype=np.float32)
                    
                    # Search FAISS index
                    index = self.indices[model_id]
                    distances, indices_array = index.search(query_embedding, k=min(top_k * 2, len(docs)))

                    # Retrieve documents
                    results = []
                    for idx in indices_array[0]:
                        if idx == -1:  # FAISS returns -1 for unfilled slots
                            continue
                        doc = docs[idx]
                        if topic_filter and doc.topic != topic_filter:
                            continue
                        results.append(doc)
                        if len(results) >= top_k:
                            break
                    
                    return results
            except Exception as e:
                print(f"ℹ FAISS search failed, using keyword fallback: {type(e).__name__}")
                self._embeddings_available = False
        
        # Fallback: Keyword-based search
        weights = self._keyword_weights.get(model_id, {})
        scored = []
        
        for doc in docs:
            if topic_filter and doc.topic != topic_filter:
                continue
            score = self._keyword_score(query, doc, weights)
            if score > 0:
                scored.append((score, doc))
        
        scored.sort(reverse=True, key=lambda x: x[0])
        return [doc for _, doc in scored[:top_k]]


class RAGService:
    """
    Retrieval-Augmented Generation service.
    
    Combines:
    1. ManualIngestionService - Load & chunk documents
    2. FAISSVectorStore - Semantic search with embeddings
    3. LLM response synthesis (in nodes.py)
    
    Workflow:
    1. initialize() → ingest manuals, embed documents, build FAISS indices
    2. retrieve() → embed query, search FAISS, return top-k documents
    3. format_context() → format documents as bullet list for LLM
    """

    def __init__(self):
        self.ingestion = ManualIngestionService()
        self.vector_store = FAISSVectorStore()
        self._initialized = False

    def initialize(self) -> None:
        """Initialize RAG by ingesting and indexing all manuals."""
        if self._initialized:
            return

        print("Initializing RAG service...")
        
        # Ingest all manuals
        all_docs = self.ingestion.ingest_all_manuals()

        # Add to FAISS indices
        for model_id, documents in all_docs.items():
            self.vector_store.add_documents(model_id, documents)

        self._initialized = True
        print("✓ RAG service initialized")

    def retrieve(
        self,
        model_id: str,
        query: str,
        issue_type: str | None = None,
        top_k: int = 2
    ) -> list[Document]:
        """
        Retrieve relevant documents for a query.
        
        Args:
            model_id: Device model (e.g., "FIT-TR-2000")
            query: User query or search string
            issue_type: Optional issue type filter (e.g., "parts_request")
            top_k: Number of results
        
        Returns:
            List of relevant Document objects
        """
        if not self._initialized:
            self.initialize()

        # Map issue_type to manual topic for filtering
        topic_filter = None
        if issue_type:
            topic_filter = ISSUE_PLAYBOOKS.get(issue_type, {}).get("manual_topic")

        return self.vector_store.similarity_search(
            model_id=model_id,
            query=query,
            top_k=top_k,
            topic_filter=topic_filter
        )

    def format_context(self, model_id: str, documents: list[Document]) -> str:
        """
        Format retrieved documents as context for LLM.
        
        Returns formatted string with:
        - Model name header
        - Bullet list of document excerpts
        """
        if model_id not in CATALOG:
            return ""
            
        model_name = CATALOG[model_id]["display_name"]
        lines = [f"Manual context for {model_name}:"]

        for doc in documents:
            topic_title = doc.metadata.get("topic_title", doc.topic.replace("_", " "))
            lines.append(f"\n• {topic_title}: {doc.content}")

        return "\n".join(lines)


# Global singleton instance
_rag_service: RAGService | None = None


def get_rag_service() -> RAGService:
    """Get the global RAG service instance."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RAGService()
    return _rag_service


def initialize_rag() -> None:
    """Initialize the RAG service."""
    service = get_rag_service()
    service.initialize()


# Convenience functions for backward compatibility
def search_manual_context(
    model_id: str,
    query: str,
    issue_type: str | None = None,
    top_k: int = 2
) -> list[dict[str, Any]]:
    """Search manual context using RAG (for backward compatibility)."""
    service = get_rag_service()
    docs = service.retrieve(model_id, query, issue_type, top_k)

    return [
        {
            "topic": doc.topic,
            "title": doc.metadata.get("topic_title", doc.topic.replace("_", " ")),
            "excerpt": doc.content,
            "score": 1.0,
        }
        for doc in docs
    ]


def format_manual_context(model_id: str, snippets: list[dict[str, Any]]) -> str:
    """Format manual context for display (for backward compatibility)."""
    return get_rag_service().format_context(
        model_id,
        [Document(id="", content=s["excerpt"], source=model_id, topic=s["topic"])
         for s in snippets]
    )