"""CITYMIND independent ONNX input tensor validation."""

import numpy as np

from citymind.embeddings import config
from citymind.embeddings.errors import EmbeddingInputError


def validate_model_inputs(inputs: dict[str, np.ndarray]) -> None:
    """Validate ONNX input tensor structure."""
    expected = {"input_ids", "attention_mask", "token_type_ids"}

    if not isinstance(inputs, dict) or set(inputs) != expected:
        raise EmbeddingInputError("Invalid model input names")

    for tensor in inputs.values():
        if not isinstance(tensor, np.ndarray):
            raise EmbeddingInputError("Invalid input tensor type")

        if tensor.dtype != np.int64:
            raise EmbeddingInputError("Invalid input tensor dtype")

        if tensor.ndim != 2 or tensor.shape[0] != 1:
            raise EmbeddingInputError("Invalid input tensor shape")

        if not 1 <= tensor.shape[1] <= config.MAX_INPUT_TOKENS:
            raise EmbeddingInputError("Invalid input tensor length")

    shape = inputs["input_ids"].shape

    if any(tensor.shape != shape for tensor in inputs.values()):
        raise EmbeddingInputError("Inconsistent input tensor shapes")

    input_ids = inputs["input_ids"]
    attention_mask = inputs["attention_mask"]
    token_type_ids = inputs["token_type_ids"]

    if np.any(input_ids < 0) or np.any(input_ids >= config.VOCAB_SIZE):
        raise EmbeddingInputError("Invalid input token IDs")

    if not np.all(attention_mask == 1):
        raise EmbeddingInputError("Invalid attention mask values")

    if not np.all(token_type_ids == 0):
        raise EmbeddingInputError("Invalid token type IDs")
