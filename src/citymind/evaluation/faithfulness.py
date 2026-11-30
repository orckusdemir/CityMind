"""CITYMIND Ragas faithfulness evaluation."""

import asyncio
import instructor

from openai import AsyncOpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness


async def evaluate_faithfulness(
    api_key, query, response, contexts
):
    async with AsyncOpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
        timeout=30,
        max_retries=0,
    ) as client:
        judge = llm_factory(
            model="openai/gpt-oss-120b",
            provider="groq",
            client=client,
            adapter="instructor",
            mode=instructor.Mode.MD_JSON,
            max_tokens=4096,
            max_retries=1,
        )
        metric = Faithfulness(llm=judge)

        result = await asyncio.wait_for(
            metric.ascore(
                user_input=query,
                response=response,
                retrieved_contexts=contexts,
            ),
            timeout=90,
        )

        return float(result.value)
