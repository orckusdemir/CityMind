"""CITYMIND DeepEval judge adapter for Groq."""

import asyncio

from deepeval.models import DeepEvalBaseLLM
from openai import OpenAI


class GroqJudge(DeepEvalBaseLLM):
    def __init__(self, api_key):
        self._api_key = api_key
        super().__init__(model="openai/gpt-oss-120b")

    def load_model(self):
        return OpenAI(
            api_key=self._api_key,
            base_url="https://api.groq.com/openai/v1",
            timeout=30,
            max_retries=0,
        )

    def generate(self, prompt, schema=None):
        response = self.model.chat.completions.create(
            model=self.name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_completion_tokens=4096,
        )
        choice = response.choices[0]
        content = choice.message.content
        if choice.finish_reason != "stop" or not content:
            raise ValueError("Incomplete judge response")
        if schema is not None:
            return schema.model_validate_json(content)
        return content

    async def a_generate(self, prompt, schema=None):
        return await asyncio.to_thread(
            self.generate, prompt, schema
        )

    def get_model_name(self):
        return self.name

    def supports_log_probs(self):
        return False

    def close(self):
        self.model.close()
