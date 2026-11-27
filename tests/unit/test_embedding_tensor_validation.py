from unittest.mock import Mock

import numpy as np
import pytest

from citymind.embeddings.errors import EmbeddingInputError
from citymind.embeddings.inference import run_model_inference
from citymind.embeddings.tensor_validation import validate_model_inputs


def make_inputs(count=5):
    return {
        "input_ids": np.ones((1, count), dtype=np.int64),
        "attention_mask": np.ones((1, count), dtype=np.int64),
        "token_type_ids": np.zeros((1, count), dtype=np.int64),
    }


@pytest.mark.parametrize("count", [1, 5, 512])
def test_valid_model_inputs(count):
    assert validate_model_inputs(make_inputs(count)) is None


@pytest.mark.parametrize("invalid", [None, [], "invalid", {}])
def test_invalid_input_container(invalid):
    with pytest.raises(EmbeddingInputError):
        validate_model_inputs(invalid)


@pytest.mark.parametrize("name", [
    "input_ids",
    "attention_mask",
    "token_type_ids",
])
def test_missing_tensor(name):
    inputs = make_inputs()
    del inputs[name]

    with pytest.raises(EmbeddingInputError):
        validate_model_inputs(inputs)


def test_unexpected_tensor():
    inputs = make_inputs()
    inputs["unexpected"] = np.ones((1, 5), dtype=np.int64)

    with pytest.raises(EmbeddingInputError):
        validate_model_inputs(inputs)


@pytest.mark.parametrize("invalid", [
    [1, 2, 3],
    np.ones((1, 5), dtype=np.float32),
    np.ones((1, 5), dtype=np.int32),
    np.ones((1, 5), dtype=np.bool_),
    np.ones((5,), dtype=np.int64),
    np.ones((1, 5, 1), dtype=np.int64),
    np.ones((2, 5), dtype=np.int64),
    np.ones((1, 0), dtype=np.int64),
    np.ones((1, 513), dtype=np.int64),
    np.ones((1, 4), dtype=np.int64),
])
def test_invalid_tensor_structure(invalid):
    inputs = make_inputs()
    inputs["input_ids"] = invalid

    with pytest.raises(EmbeddingInputError):
        validate_model_inputs(inputs)


@pytest.mark.parametrize("name,value", [
    ("input_ids", -1),
    ("input_ids", 250002),
    ("input_ids", 2**63 - 1),
    ("attention_mask", -1),
    ("attention_mask", 0),
    ("attention_mask", 2),
    ("token_type_ids", -1),
    ("token_type_ids", 1),
    ("token_type_ids", 2),
])
def test_invalid_tensor_values(name, value):
    inputs = make_inputs()
    inputs[name][0, 0] = value

    with pytest.raises(EmbeddingInputError):
        validate_model_inputs(inputs)


@pytest.mark.parametrize("value", [0, 250001])
def test_valid_token_id_boundaries(value):
    inputs = make_inputs()
    inputs["input_ids"][0, 0] = value

    assert validate_model_inputs(inputs) is None


@pytest.mark.parametrize("name,value", [
    ("input_ids", -1),
    ("input_ids", 250002),
    ("attention_mask", 0),
    ("attention_mask", 2),
    ("token_type_ids", 1),
])
def test_invalid_inputs_block_inference(name, value):
    session = Mock()
    inputs = make_inputs()
    inputs[name][0, 0] = value

    with pytest.raises(EmbeddingInputError):
        run_model_inference(session, inputs)

    session.run.assert_not_called()


def test_centralized_vocabulary_limit(monkeypatch):
    from citymind.embeddings import config

    monkeypatch.setattr(config, "VOCAB_SIZE", 100)

    inputs = make_inputs()
    inputs["input_ids"][0, 0] = 99

    assert validate_model_inputs(inputs) is None

    inputs["input_ids"][0, 0] = 100

    with pytest.raises(EmbeddingInputError):
        validate_model_inputs(inputs)
