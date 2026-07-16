from __future__ import annotations

"""
FitnessSupportAgent - Agentic AI solution for fitness equipment support.

Simplified architecture with 5-node workflow:
- Catalog service for model identification
- Groq LLM for response synthesis (with graceful fallback)
- FAISS + sentence-transformers for semantic RAG retrieval
- Service chain: catalog → warranty → parts → payment → order
- Multi-issue ticket management (sequential processing)
"""

from .graph import build_demo_graph, create_default_state
from .nodes import run_agent_turn
from .retrieval import get_rag_service, initialize_rag

# Initialize RAG service on first use (lazy loading)
# This avoids downloading embeddings model at import time
def _init_rag_lazy():
    """Lazy initialization - called only when RAG is first needed."""
    try:
        initialize_rag()
    except Exception as e:
        # Graceful degradation: if FAISS initialization fails, continue
        # The system will still work with fallback to keyword-based retrieval
        print(f"Warning: RAG initialization failed ({type(e).__name__}), continuing with fallback mode")

__all__ = [
    "build_demo_graph",
    "create_default_state",
    "run_agent_turn",
    "get_rag_service",
    "initialize_rag",
]