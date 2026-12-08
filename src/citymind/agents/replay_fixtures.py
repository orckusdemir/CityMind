"""Data-configured adapters for non-operational replay."""

import asyncio
import json
from dataclasses import dataclass
from typing import ClassVar, Literal

from citymind.detection.anomaly import detect_pm25_anomaly
from citymind.llm.errors import LLMConnectionError
from citymind.llm.parser import MAX_RESPONSE_BYTES
from citymind.llm.structured import MAX_PROMPT_CHARS
from citymind.mcp.errors import MCPConnectionError, MCPToolExecutionError
from citymind.tools.city_information import get_city_information
from citymind.tools.measurement_quality import measurement_quality_tool
from citymind.tools.validation import validate_tool_arguments


@dataclass(frozen=True, slots=True)
class ReplayModelFixture:
    """Return bounded scripted text or copy the supported claim candidates."""

    selection_response: str = '{"tool_name":"get_city_information","reason":"Verify city context"}'
    grounding_response: str | None = None
    unavailable_stage: Literal["selection", "grounding", "both"] | None = None
    closed: ClassVar[bool] = False

    def __post_init__(self):
        for response in (self.selection_response, self.grounding_response):
            if response is not None and (
                type(response) is not str or len(response) > MAX_RESPONSE_BYTES
                or len(response.encode("utf-8")) > MAX_RESPONSE_BYTES
            ):
                raise ValueError("Invalid replay response fixture")
        if type(self.selection_response) is not str:
            raise ValueError("Replay requires a selection response fixture")
        stage = self.unavailable_stage
        if stage is not None and (type(stage) is not str or stage not in (
            "selection", "grounding", "both",
        )):
            raise ValueError("Invalid replay stage fixture")

    def generate(self, prompt: str, *, system_prompt: str | None = None) -> str:
        if type(prompt) is not str or len(prompt) > MAX_PROMPT_CHARS:
            raise ValueError("Invalid replay prompt")
        payload = json.loads(prompt)
        stage = "selection" if "measurement_evidence" in payload else "grounding"
        if self.unavailable_stage in (stage, "both"):
            raise LLMConnectionError("Simulated model unavailability")
        if stage == "selection":
            return self.selection_response
        if self.grounding_response is not None:
            return self.grounding_response
        return json.dumps({"claims": list(reversed(payload["supported_claims"]))})

    def close(self) -> None:
        """The fixture holds no resources."""

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        return False


@dataclass(frozen=True, slots=True)
class ReplayEmbeddingFixture:
    """Supply constant normalized vectors for exercising the local corpus."""

    model_id: ClassVar[str] = "citymind-replay-fixture-v1"
    dimension: ClassVar[int] = 384

    def embed_document(self, text: str) -> list[float]:
        return [1.0] + [0.0] * (self.dimension - 1)

    def embed_query(self, text: str) -> list[float]:
        return self.embed_document(text)


@dataclass(frozen=True, slots=True)
class ReplayToolFixture:
    """Return local read-only tool results through the transport interface."""

    failure: Literal["timeout", "connection", "execution", "invalid"] | None = None

    def __post_init__(self):
        failure = self.failure
        if failure is not None and (type(failure) is not str or failure not in (
            "timeout", "connection", "execution", "invalid",
        )):
            raise ValueError("Invalid replay tool fixture")

    async def __call__(self, tool_name: str, arguments: dict) -> dict:
        arguments = validate_tool_arguments(tool_name, arguments)
        if self.failure == "timeout":
            await asyncio.sleep(1)
            raise TimeoutError("Simulated tool timeout")
        if self.failure == "connection":
            raise MCPConnectionError("Simulated transport failure")
        if self.failure == "execution":
            raise MCPToolExecutionError("Simulated tool failure")
        if self.failure == "invalid":
            return {}
        if tool_name == "get_city_information":
            return get_city_information(arguments["city_id"])
        measurement = {
            "value": arguments["value"],
            "period": {"datetimeTo": {"utc": arguments["measured_at"]}},
        }
        if tool_name == "analyze_pm25":
            return detect_pm25_anomaly(measurement)
        if tool_name == "check_measurement_quality":
            return measurement_quality_tool(measurement)
        raise ValueError("Unsupported replay tool")
