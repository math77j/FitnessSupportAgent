from __future__ import annotations

import os
from functools import lru_cache

from langchain_groq import ChatGroq
from dotenv import load_dotenv


load_dotenv()


@lru_cache(maxsize=1)
def get_chat_model() -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set")

    model_name = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
    return ChatGroq(model=model_name, temperature=0.2)


def groq_is_configured() -> bool:
    return bool(os.getenv("GROQ_API_KEY"))
