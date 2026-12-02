# app/api/routes.py
from fastapi import APIRouter, status
from app.schemas.order import CustomerOrder, RetentionResponse
from app.core.chef import RetensionService 
from app.core.config import settings

router = APIRouter()

@router.post(
    "/check-customer",
    response_model=RetentionResponse,
    status_code=status.HTTP_200_OK,
    summary="Asynchronous churn & retention evaluation endpoint"
)
async def check_customer(order: CustomerOrder) -> RetentionResponse:
    # Await the async service call so FastAPI can handle other requests concurrently
    return await RetensionService().airesponse(payload=order)



@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check() -> dict:
    return {
        "status": "ok",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }

from fastapi.responses import StreamingResponse

@router.post("/stream-email")
async def stream_email(order: CustomerOrder):
    service = RetensionService()
    return StreamingResponse(
        service.stream_retention_email(order),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )