"""Text processing utilities."""

import re
import hashlib
from backend.apps.scripts.loader import endpoint


@endpoint("/tokenize", method="POST", description="Simple whitespace tokenization")
def tokenize(text: str) -> list[str]:
    """Split text into tokens by whitespace and punctuation."""
    # Simple tokenization - split on whitespace and common punctuation
    tokens = re.findall(r'\b\w+\b', text.lower())
    return tokens


@endpoint("/word_count", method="POST", description="Count words in text")
def word_count(text: str) -> dict:
    """Count total words and unique words in text."""
    tokens = tokenize(text)
    return {
        "total": len(tokens),
        "unique": len(set(tokens)),
    }


@endpoint("/hash", method="POST", description="Generate hash of text")
def hash_text(text: str, algorithm: str = "sha256") -> str:
    """Generate a hash of the input text.

    Args:
        text: Input text to hash
        algorithm: Hash algorithm (md5, sha1, sha256, sha512)
    """
    if algorithm not in ("md5", "sha1", "sha256", "sha512"):
        raise ValueError(f"Unsupported algorithm: {algorithm}")

    h = hashlib.new(algorithm)
    h.update(text.encode())
    return h.hexdigest()


@endpoint("/chunk", method="POST", description="Split text into chunks")
def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping chunks.

    Args:
        text: Input text
        chunk_size: Maximum characters per chunk
        overlap: Number of characters to overlap between chunks
    """
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap")

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start = end - overlap

    return chunks
