"""Vector embedding utilities and similarity functions."""

import math
from backend.apps.scripts.loader import endpoint


@endpoint("/cosine", method="POST", description="Calculate cosine similarity between two vectors")
def cosine_similarity(vec1: list[float], vec2: list[float]) -> float:
    """Calculate cosine similarity between two vectors.

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Cosine similarity score between -1 and 1
    """
    if len(vec1) != len(vec2):
        raise ValueError(f"Vector dimensions must match: {len(vec1)} != {len(vec2)}")

    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    norm1 = math.sqrt(sum(a * a for a in vec1))
    norm2 = math.sqrt(sum(b * b for b in vec2))

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return dot_product / (norm1 * norm2)


@endpoint("/euclidean", method="POST", description="Calculate Euclidean distance between two vectors")
def euclidean_distance(vec1: list[float], vec2: list[float]) -> float:
    """Calculate Euclidean distance between two vectors."""
    if len(vec1) != len(vec2):
        raise ValueError(f"Vector dimensions must match: {len(vec1)} != {len(vec2)}")

    return math.sqrt(sum((a - b) ** 2 for a, b in zip(vec1, vec2)))


@endpoint("/dot", method="POST", description="Calculate dot product of two vectors")
def dot_product(vec1: list[float], vec2: list[float]) -> float:
    """Calculate dot product of two vectors."""
    if len(vec1) != len(vec2):
        raise ValueError(f"Vector dimensions must match: {len(vec1)} != {len(vec2)}")

    return sum(a * b for a, b in zip(vec1, vec2))


@endpoint("/normalize", method="POST", description="Normalize a vector to unit length")
def normalize(vec: list[float]) -> list[float]:
    """Normalize a vector to unit length."""
    norm = math.sqrt(sum(x * x for x in vec))
    if norm == 0:
        return vec
    return [x / norm for x in vec]


@endpoint("/batch_cosine", method="POST", description="Calculate cosine similarity of a query against multiple vectors")
def batch_cosine(query: list[float], vectors: list[list[float]]) -> list[dict]:
    """Calculate cosine similarity of a query vector against multiple vectors.

    Returns a list of scores sorted by similarity (highest first).
    """
    results = []
    for i, vec in enumerate(vectors):
        score = cosine_similarity(query, vec)
        results.append({"index": i, "score": score})

    return sorted(results, key=lambda x: x["score"], reverse=True)
