# tests/test_api.py
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.order import RetentionResponse

client = TestClient(app)


def test_health_endpoint():
    """Verify container liveness probe returns 200 OK."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_invalid_payload_rejected_by_pydantic():
    """Verify Pydantic blocks invalid churn_score (> 1.0) with 422."""
    bad_payload = {
        "customer_id": "CUST_999",
        "churn_score": 5.5,  # Invalid: must be <= 1.0
        "sentiment": "negative",
        "ticket_text": "Cancel my account",
    }
    response = client.post("/check-customer", json=bad_payload)
    assert response.status_code == 422


def test_discount_guardrail_clamps_llm_hallucination():
    """Force a fake LLM to hallucinate a 35% discount and prove our code clamps it to 20%."""
    # 1. Build a fake Gemini response object with a 35% discount hallucination
    fake_plan = RetentionResponse.model_construct(
        customer_id="CUST_101",
        status="DANGER",
        discount_offered_pct=35,  # Hallucination!
        policy_clause_used="VIP_RETENTION",
        draft_email="Here is 35% off!",
    )
    fake_usage = SimpleNamespace(
        prompt_token_count=100,
        candidates_token_count=50,
        total_token_count=150,
    )
    fake_gemini_response = SimpleNamespace(
        parsed=fake_plan,
        usage_metadata=fake_usage,
    )

    # 2. Patch the Gemini network method with an AsyncMock returning our fake object
    with patch(
        "app.core.chef.RetensionService.generate_response_with_retry",
        new_callable=AsyncMock,
        return_value=fake_gemini_response,
    ):
        payload = {
            "customer_id": "CUST_101",
            "churn_score": 0.92,
            "sentiment": "critical",
            "ticket_text": "I am leaving unless you give me a huge discount.",
        }
        response = client.post("/check-customer", json=payload)

    # 3. Assert our deterministic Python clamp caught the 35% and capped it at 20%
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "DANGER"
    assert data["discount_offered_pct"] == 20