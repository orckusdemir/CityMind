from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from citymind.embeddings.errors import (
    EmbeddingInferenceError,
    EmbeddingInputError,
    EmbeddingModelError,
    EmbeddingOutputError,
)
from citymind.embeddings.onnx_provider import ONNXEmbeddingProvider
from citymind.embeddings.provider import EmbeddingProvider


@pytest.mark.parametrize("method,is_query", [
    ("embed_query", True),
    ("embed_document", False),
])
def test_embedding_role_routing(method, is_query):
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)
    text = "Izmir hava kalitesi"
    expected = [0.0] * 384

    with patch.object(provider, "_embed",
                      return_value=expected) as embed:
        result = getattr(provider, method)(text)

        embed.assert_called_once_with(text, is_query=is_query)
        assert result is expected


@pytest.mark.parametrize("is_query", [True, False])
def test_embedding_pipeline_data_flow(is_query):
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)
    provider._tokenizer = object()
    provider._session = object()

    module = "citymind.embeddings.onnx_provider"
    mask = object()
    inputs = {"attention_mask": mask}
    hidden = object()
    expected = [1.0] + [0.0] * 383
    text = "Izmir hava kalitesi"

    with (
        patch(f"{module}.prepare_model_inputs",
              return_value=inputs) as tokenize,
        patch(f"{module}.run_model_inference",
              return_value=hidden) as inference,
        patch(f"{module}.pool_and_normalize",
              return_value=expected) as pooling,
    ):
        result = provider._embed(text, is_query=is_query)

        tokenize.assert_called_once_with(
            provider._tokenizer, text, is_query=is_query
        )
        inference.assert_called_once_with(
            provider._session, inputs
        )
        pooling.assert_called_once_with(hidden, mask)
        assert result is expected


def test_pipeline_execution_order():
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)
    provider._tokenizer = object()
    provider._session = object()

    module = "citymind.embeddings.onnx_provider"
    tracker = Mock()

    tracker.tokenize.return_value = {"attention_mask": object()}
    tracker.inference.return_value = object()
    tracker.pooling.return_value = [1.0] + [0.0] * 383

    with (
        patch(f"{module}.prepare_model_inputs", tracker.tokenize),
        patch(f"{module}.run_model_inference", tracker.inference),
        patch(f"{module}.pool_and_normalize", tracker.pooling),
    ):
        provider.embed_query("Izmir hava kalitesi")

    assert [call[0] for call in tracker.mock_calls] == [
        "tokenize",
        "inference",
        "pooling",
    ]


@pytest.mark.parametrize("stage,error", [
    ("tokenize", EmbeddingInputError),
    ("inference", EmbeddingInferenceError),
    ("pooling", EmbeddingOutputError),
])
@pytest.mark.parametrize("method", [
    "embed_query",
    "embed_document",
])
def test_pipeline_error_propagation(stage, error, method):
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)
    provider._tokenizer = object()
    provider._session = object()

    module = "citymind.embeddings.onnx_provider"
    tracker = Mock()

    tracker.tokenize.return_value = {"attention_mask": object()}
    tracker.inference.return_value = object()

    failure = error("Test pipeline failure")
    getattr(tracker, stage).side_effect = failure

    with (
        patch(f"{module}.prepare_model_inputs", tracker.tokenize),
        patch(f"{module}.run_model_inference", tracker.inference),
        patch(f"{module}.pool_and_normalize", tracker.pooling),
    ):
        with pytest.raises(error) as caught:
            getattr(provider, method)("Izmir hava kalitesi")

    assert caught.value is failure

    stages = ["tokenize", "inference", "pooling"]
    expected = stages[:stages.index(stage) + 1]

    assert [call[0] for call in tracker.mock_calls] == expected


def make_interface_provider():
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)
    provider._session = Mock()

    provider._session.get_inputs.return_value = [
        SimpleNamespace(
            name=name,
            type="tensor(int64)",
            shape=["batch_size", "sequence_length"],
        )
        for name in [
            "input_ids",
            "attention_mask",
            "token_type_ids",
        ]
    ]

    provider._session.get_outputs.return_value = [
        SimpleNamespace(
            name="last_hidden_state",
            type="tensor(float)",
            shape=["batch_size", "sequence_length", 384],
        )
    ]

    return provider


def test_valid_model_interface():
    provider = make_interface_provider()
    provider._validate_model_interface()

    provider._session.get_inputs.assert_called_once_with()
    provider._session.get_outputs.assert_called_once_with()


@pytest.mark.parametrize("case", [
    "missing_input",
    "extra_input",
    "duplicate_name",
    "invalid_name",
    "invalid_dtype",
    "invalid_rank",
])
def test_invalid_model_input_interface(case):
    provider = make_interface_provider()
    inputs = provider._session.get_inputs.return_value

    if case == "missing_input":
        inputs.pop()
    elif case == "extra_input":
        inputs.append(inputs[0])
    elif case == "duplicate_name":
        inputs[1].name = inputs[0].name
    elif case == "invalid_name":
        inputs[0].name = "unknown_input"
    elif case == "invalid_dtype":
        inputs[0].type = "tensor(float)"
    elif case == "invalid_rank":
        inputs[0].shape = ["sequence_length"]

    with pytest.raises(EmbeddingModelError):
        provider._validate_model_interface()

    provider._session.get_outputs.assert_not_called()


@pytest.mark.parametrize("case", [
    "missing_output",
    "extra_output",
    "invalid_name",
    "invalid_dtype",
    "invalid_rank",
    "invalid_dimension",
])
def test_invalid_model_output_interface(case):
    provider = make_interface_provider()
    outputs = provider._session.get_outputs.return_value

    if case == "missing_output":
        outputs.clear()
    elif case == "extra_output":
        outputs.append(outputs[0])
    elif case == "invalid_name":
        outputs[0].name = "unknown_output"
    elif case == "invalid_dtype":
        outputs[0].type = "tensor(double)"
    elif case == "invalid_rank":
        outputs[0].shape = ["batch_size", 384]
    elif case == "invalid_dimension":
        outputs[0].shape[-1] = 768

    with pytest.raises(EmbeddingModelError):
        provider._validate_model_interface()

    provider._session.run.assert_not_called()


@pytest.mark.parametrize("providers", [
    [],
    ["CUDAExecutionProvider"],
    ["AzureExecutionProvider"],
    ["CPUExecutionProvider", "AzureExecutionProvider"],
])
def test_unexpected_execution_provider(providers):
    module = "citymind.embeddings.onnx_provider"

    with (
        patch(f"{module}.config.resolve_model_directory"),
        patch(f"{module}.verify_model_file"),
        patch(f"{module}.Tokenizer.from_file") as tokenizer,
        patch(f"{module}.ort.InferenceSession") as session,
        patch.object(
            ONNXEmbeddingProvider, "_validate_model_interface"
        ) as validate,
    ):
        tokenizer.return_value.get_vocab_size.return_value = 250002
        session.return_value.get_providers.return_value = providers

        with pytest.raises(
            EmbeddingModelError,
            match="Unexpected execution provider",
        ):
            ONNXEmbeddingProvider()

        validate.assert_not_called()
        session.return_value.run.assert_not_called()


@pytest.mark.parametrize("stage", ["tokenizer", "session", "fallback"])
def test_constructor_error_handling(stage):
    module = "citymind.embeddings.onnx_provider"

    with (
        patch(f"{module}.config.resolve_model_directory"),
        patch(f"{module}.verify_model_file"),
        patch(f"{module}.Tokenizer.from_file") as tokenizer,
        patch(f"{module}.ort.InferenceSession") as session,
    ):
        tokenizer.return_value.get_vocab_size.return_value = 250002

        failure = RuntimeError("Sensitive internal model details")

        if stage == "tokenizer":
            tokenizer.side_effect = failure
        elif stage == "session":
            session.side_effect = failure
        else:
            session.return_value.disable_fallback.side_effect = failure

        with pytest.raises(EmbeddingModelError) as caught:
            ONNXEmbeddingProvider()

        assert str(caught.value) == (
            "Unable to initialize local embedding model"
        )
        assert caught.value.__suppress_context__ is True
        session.return_value.run.assert_not_called()


@pytest.mark.parametrize("method", [
    "get_providers",
    "get_inputs",
    "get_outputs",
])
def test_model_metadata_error_handling(method):
    module = "citymind.embeddings.onnx_provider"
    provider = make_interface_provider()
    session = provider._session
    session.get_providers.return_value = ["CPUExecutionProvider"]

    getattr(session, method).side_effect = RuntimeError(
        "Sensitive internal metadata details"
    )

    with (
        patch(f"{module}.config.resolve_model_directory"),
        patch(f"{module}.verify_model_file"),
        patch(f"{module}.Tokenizer.from_file") as tokenizer,
        patch(f"{module}.ort.InferenceSession", return_value=session),
    ):
        tokenizer.return_value.get_vocab_size.return_value = 250002

        with pytest.raises(EmbeddingModelError) as caught:
            ONNXEmbeddingProvider()

        assert str(caught.value) == (
            "Unable to validate local embedding model"
        )
        assert caught.value.__suppress_context__ is True
        getattr(session, method).assert_called_once_with()
        session.run.assert_not_called()


def test_onnx_provider_protocol_compliance():
    provider = ONNXEmbeddingProvider.__new__(ONNXEmbeddingProvider)

    assert isinstance(provider, EmbeddingProvider)
    assert isinstance(provider.model_id, str)
    assert provider.model_id
    assert type(provider.dimension) is int
    assert provider.dimension == 384
    assert callable(provider.embed_query)
    assert callable(provider.embed_document)

def test_incomplete_provider_rejected():
    provider = SimpleNamespace(
        model_id="test-model",
        dimension=384,
        embed_query=lambda text: [0.0] * 384,
    )

    assert not isinstance(provider, EmbeddingProvider)
