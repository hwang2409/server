"""Math utility functions."""

import math
from backend.apps.scripts.loader import endpoint


@endpoint("/stats", method="POST", description="Calculate basic statistics for a list of numbers")
def statistics(numbers: list[float]) -> dict:
    """Calculate mean, median, std dev, min, max for a list of numbers."""
    if not numbers:
        raise ValueError("Input list cannot be empty")

    n = len(numbers)
    mean = sum(numbers) / n

    sorted_nums = sorted(numbers)
    if n % 2 == 0:
        median = (sorted_nums[n // 2 - 1] + sorted_nums[n // 2]) / 2
    else:
        median = sorted_nums[n // 2]

    variance = sum((x - mean) ** 2 for x in numbers) / n
    std_dev = math.sqrt(variance)

    return {
        "mean": mean,
        "median": median,
        "std_dev": std_dev,
        "min": min(numbers),
        "max": max(numbers),
        "count": n,
    }


@endpoint("/softmax", method="POST", description="Apply softmax function to a list of numbers")
def softmax(values: list[float]) -> list[float]:
    """Apply softmax function to convert values to probabilities."""
    max_val = max(values)
    exp_values = [math.exp(x - max_val) for x in values]  # Subtract max for numerical stability
    sum_exp = sum(exp_values)
    return [x / sum_exp for x in exp_values]


@endpoint("/sigmoid", method="POST", description="Apply sigmoid function")
def sigmoid(x: float) -> float:
    """Apply sigmoid function to a single value."""
    return 1 / (1 + math.exp(-x))


@endpoint("/relu", method="POST", description="Apply ReLU function to a list")
def relu(values: list[float]) -> list[float]:
    """Apply ReLU (Rectified Linear Unit) to each value."""
    return [max(0, x) for x in values]
