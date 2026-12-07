
from google import genai
from google.genai import types

from app.core.config import settings
from app.core.gateway import llm_router
from app.core.logger import logger
from app.schemas.order import CustomerOrder, RetentionResponse

import asyncio
import time

from fastapi import HTTPException
from typing import AsyncGenerator


class RetensionService:

    def __init__(self):
        # Google client retained for streaming functionality
        self.client = genai.Client(api_key=settings.LLM_API_KEY)

        # LiteLLM Router for normal AI responses
        self.router = llm_router

    async def generate_response(
        self,
        model_name,
        user_prompt,
        system_prompt
    ):

        response = await self.router.acompletion(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format=RetentionResponse,
        )

        raw_json = response.choices[0].message.content

        if not raw_json:
            raise ValueError("LLM returned an empty response")

        plan = RetentionResponse.model_validate_json(raw_json)

        return plan, response.usage

    async def airesponse(
        self,
        payload: CustomerOrder
    ) -> RetentionResponse:

        system_prompt = (
            "You are an expert AI FinTech retention analyst. "
            "Evaluate the customer's churn score and support ticket. "
            "If churn_score > 0.7 or sentiment is critical, set status to DANGER "
            "and offer a 15-20% discount. DO NOT exceed 20%. "
            "Otherwise set status to SAFE and 0% discount."
        )

        user_prompt = (
            f"Customer ID: {payload.customer_id}\n"
            f"Churn Score: {payload.churn_score}\n"
            f"Sentiment: {payload.sentiment}\n"
            f"Support Ticket: {payload.ticket_text}"
        )

        start_time = time.perf_counter()

        try:

            plan, usage = await asyncio.wait_for(
                self.generate_response(
                    "retension_primary",
                    user_prompt,
                    system_prompt
                ),
                timeout=15,
            )

            latency_ms = round(
                (time.perf_counter() - start_time) * 1000,
                2
            )

            if plan.discount_offered_pct > 20:
                plan.discount_offered_pct = 20

            logger.info(
                "llm_call_success",
                extra={
                    "data": {
                        "customer_id": payload.customer_id,
                        "model": "retension_primary",
                        "latency_ms": latency_ms,
                        "prompt_tokens": usage.prompt_tokens if usage else 0,
                        "output_tokens": usage.completion_tokens if usage else 0,
                        "total_tokens": usage.total_tokens if usage else 0,
                        "status": plan.status,
                        "discount_pct": plan.discount_offered_pct,}
                }
            )

            return plan

        except Exception as e:

            latency_ms = round(
                (time.perf_counter() - start_time) * 1000,
                2
            )

            logger.exception(
                "llm_call_failed",
                extra={
                    "data": {
                        "customer_id": payload.customer_id,
                        "model": "retension_primary",
                        "latency_ms": latency_ms,
                        "error": repr(e),}
                }
            )

            raise HTTPException(
                status_code=503,
                detail="AI service is temporarily unavailable"
            ) from e

    async def stream_retention_email(
        self,
        payload: CustomerOrder
    ) -> AsyncGenerator[str, None]:

        system_prompt = (
            "You are an empathetic FinTech retention specialist. "
            "Write a short, persuasive retention email to the customer."
        )

        user_prompt = (
            f"Customer ID: {payload.customer_id}\n"
            f"Churn Score: {payload.churn_score}\n"
            f"Support Ticket: {payload.ticket_text}"
        )

        response_stream = await self.client.aio.models.generate_content_stream(
            model="gemini-3.8-flash",
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
            ),
        )

        async for chunk in response_stream:

            if chunk.text:
                safe_text = chunk.text.replace("\n", "\\n")
                yield f"data: {safe_text}\n\n"

        yield "data: [DONE]\n\n"
