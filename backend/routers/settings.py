import os

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from auth import get_current_admin
from database import get_db
from schemas import AISettingsOut, AISettingsUpdateIn
from services.ai_settings import get_ai_settings, update_ai_settings
from services.images import generate_image, image_config

router = APIRouter()


@router.get("/settings/chat-models")
async def public_chat_models(response: Response, db: AsyncSession = Depends(get_db)):
    from lib.ai.analyze_lead import MODEL_LABELS, selected_chat_model

    settings = await get_ai_settings(db)
    response.headers["Cache-Control"] = "no-store"
    return {
        mode: {"id": selected_chat_model(settings, mode), "label": MODEL_LABELS[selected_chat_model(settings, mode)]}
        for mode in ("designer", "sales")
    }


@router.get("/settings/ai", response_model=AISettingsOut)
async def read_ai_settings(
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_admin),
):
    return AISettingsOut(settings=await get_ai_settings(db))


@router.put("/settings/ai", response_model=AISettingsOut)
async def save_ai_settings(
    body: AISettingsUpdateIn,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_admin),
):
    from lib.ai.analyze_lead import AVAILABLE_MODELS, GATEWAY_MODEL, STRUCTURED_MODEL, gateway_available

    if GATEWAY_MODEL in (body.settings.get("ai_model"), body.settings.get("designer_ai_model")) and not gateway_available():
        raise HTTPException(status_code=422, detail="مدل APX نیازمند فعال‌سازی و تنظیم Gateway روی سرور است")

    if "ai_model" in body.settings and body.settings["ai_model"] not in AVAILABLE_MODELS:
        raise HTTPException(status_code=422, detail="مدل انتخاب‌شده برای مکالمه پشتیبانی نمی‌شود")
    if "designer_ai_model" in body.settings and body.settings["designer_ai_model"] not in ("", *AVAILABLE_MODELS):
        raise HTTPException(status_code=422, detail="مدل طراح محصول پشتیبانی نمی‌شود")
    if "structured_analysis_model" in body.settings and body.settings["structured_analysis_model"] not in ("", STRUCTURED_MODEL):
        raise HTTPException(status_code=422, detail="مدل تحلیل ساختاریافته پشتیبانی نمی‌شود")
    return AISettingsOut(settings=await update_ai_settings(db, body.settings))


class ImageTestIn(BaseModel):
    prompt: str


@router.post("/settings/ai/test-image")
async def test_image_generation(
    body: ImageTestIn,
    db: AsyncSession = Depends(get_db),
    _: dict = Depends(get_current_admin),
):
    from lib.ai.analyze_lead import _base_urls

    config = image_config(await get_ai_settings(db))
    url = await generate_image(body.prompt, config, _base_urls(), os.getenv("GAPGPT_API_KEY", ""))
    if not url:
        raise HTTPException(status_code=502, detail="تولید تصویر ناموفق بود؛ مدل و کلید API را بررسی کنید")
    return {"url": url, "model": config["model"]}
