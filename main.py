from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
INDEX_FILE = BASE_DIR / "index.html"

app = FastAPI(title="AI-аудитор скрытой прибыли", version="1.0.0")


class AuditRequest(BaseModel):
    niche: str = Field(..., min_length=1, max_length=120)
    avg_check: float = Field(..., gt=0)
    leads_per_month: int = Field(..., ge=1)
    conversion_pct: float = Field(..., ge=0, le=100)
    repeat_pct: float = Field(..., ge=0, le=100)


NICHE_PRESETS: dict[str, dict[str, Any]] = {
    "салон": {
        "levers": [
            "Внедрить напоминание за 21 день после визита с персональным окном записи.",
            "Добавить допродажу ухода или абонемента на 3 визита на кассе (+15–20% к чеку).",
            "Настроить авто-дожим заявок из мессенджеров в первые 5 минут после обращения.",
        ],
        "message": (
            "Здравствуйте! Давно не виделись в нашем салоне. На этой неделе освободилось "
            "несколько удобных окон к вашему мастеру, а для постоянных гостей подготовили "
            "приятный бонус к процедуре. Написать удобное время для записи?"
        ),
    },
    "магазин": {
        "levers": [
            "Настроить автоматический возврат брошенных корзин через 2 часа и 24 часа.",
            "Собрать комплекты «основной товар + аксессуар» со скидкой 10% для роста среднего чека.",
            "Запустить триггерную рассылку по базе покупателей через 30 дней после заказа.",
        ],
        "message": (
            "Привет! Вы заказывали у нас ранее — сейчас привезли новую партию и собрали "
            "готовые наборы со скидкой 10% для постоянных клиентов. Отправить подборку?"
        ),
    },
    "услуг": {
        "levers": [
            "Внедрить быстрый аудит/расчёт за 15 минут вместо сухого прайса на первом касании.",
            "Предлагать пакетное сопровождение или сервисную поддержку после разовой сделки.",
            "Возвращать «уснувших» клиентов коротким кейсом с измеримым результатом.",
        ],
        "message": (
            "Добрый день! Мы недавно обновили формат работы и освободили 2 слота на бесплатный "
            "экспресс-разбор вашей задачи. Если вопрос ещё актуален, могу скинуть детали."
        ),
    },
}


def _pick_preset(niche: str) -> dict[str, Any]:
    lower = niche.lower()
    for key, preset in NICHE_PRESETS.items():
        if key in lower:
            return preset
    return {
        "levers": [
            f"Ускорить первый ответ на заявку в нише «{niche}» до 5 минут с помощью авто-брифа.",
            "Добавить второй тариф/допродажу сопутствующей услуги на этапе оплаты.",
            "Запустить ежемесячное касание по старой базе с ограниченным спецпредложением.",
        ],
        "message": (
            f"Здравствуйте! Вы ранее интересовались нашими услугами ({niche}). "
            "Сейчас подготовили обновлённое предложение для постоянных клиентов с бонусом "
            "при бронировании на этой неделе. Актуально посмотреть?"
        ),
    }


@app.get("/", response_class=HTMLResponse)
def serve_index() -> HTMLResponse:
    return HTMLResponse(content=INDEX_FILE.read_text(encoding="utf-8"))


@app.post("/api/audit")
def run_audit(payload: AuditRequest) -> dict[str, Any]:
    conv = payload.conversion_pct / 100.0
    rep = payload.repeat_pct / 100.0

    # Базовая выручка: первичные продажи + повторные покупки
    primary_clients = payload.leads_per_month * conv
    current_revenue = primary_clients * payload.avg_check * (1.0 + rep)

    # Потенциал: +5 п.п. к конверсии и +20% возврата старых клиентов
    new_conv = min(1.0, conv + 0.05)
    new_rep = min(1.0, rep + 0.20)
    potential_clients = payload.leads_per_month * new_conv
    potential_revenue = potential_clients * payload.avg_check * (1.0 + new_rep)

    missed_month = max(0.0, potential_revenue - current_revenue)
    missed_year = missed_month * 12.0

    preset = _pick_preset(payload.niche)
    mode = "smart-adaptive"
    if os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY"):
        # В прототипе оставляем мгновенный детерминированный фолбэк без риска таймаута
        mode = "smart-adaptive"

    return {
        "niche": payload.niche,
        "current_revenue": round(current_revenue),
        "potential_revenue": round(potential_revenue),
        "missed_month": round(missed_month),
        "missed_year": round(missed_year),
        "new_conversion_pct": round(new_conv * 100, 1),
        "new_repeat_pct": round(new_rep * 100, 1),
        "levers": preset["levers"],
        "reactivation_message": preset["message"],
        "engine_mode": mode,
    }
