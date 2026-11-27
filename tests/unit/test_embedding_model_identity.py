from pathlib import Path
from unittest.mock import patch

import pytest

from citymind.embeddings.errors import EmbeddingModelError
from citymind.embeddings.onnx_provider import ONNXEmbeddingProvider


def test_model_identity():
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)

    expected = (
        "intfloat/multilingual-e5-small"
        "@614241f622f53c4eeff9890bdc4f31cfecc418b3"
        ":model_qint8_avx512_vnni.onnx"
        ":e5-tokenization-v1"
        ":mean-pooling-l2-v1"
    )

    assert provider.model_id == expected


def test_embedding_dimension():
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)

    assert provider.dimension == 384


@pytest.mark.parametrize("size", [0, 250001, 250003])
def test_invalid_tokenizer_vocabulary(size):
    module = "citymind.embeddings.onnx_provider"

    with (
        patch(f"{module}.config.resolve_model_directory",
              return_value=Path("/mock")),
        patch(f"{module}.verify_model_file",
              return_value=Path("/mock/file")),
        patch(f"{module}.Tokenizer.from_file") as tokenizer,
        patch(f"{module}.ort.InferenceSession") as session,
    ):
        tokenizer.return_value.get_vocab_size.return_value = size

        with pytest.raises(EmbeddingModelError):
            ONNXEmbeddingProvider()

        session.assert_not_called()


def test_valid_tokenizer_vocabulary():
    module = "citymind.embeddings.onnx_provider"

    with (
        patch(f"{module}.config.resolve_model_directory",
              return_value=Path("/mock")),
        patch(f"{module}.verify_model_file",
              return_value=Path("/mock/file")),
        patch(f"{module}.Tokenizer.from_file") as tokenizer,
        patch(f"{module}.ort.InferenceSession") as session,
        patch.object(ONNXEmbeddingProvider,
                     "_validate_model_interface") as interface,
    ):
        tokenizer.return_value.get_vocab_size.return_value = 250002
        session.return_value.get_providers.return_value = [
            "CPUExecutionProvider"
        ]

        provider = ONNXEmbeddingProvider()

        assert provider.dimension == 384
        session.assert_called_once()
        interface.assert_called_once()
        session.return_value.disable_fallback.assert_called_once()
