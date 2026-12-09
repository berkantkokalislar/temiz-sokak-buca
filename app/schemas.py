from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class BildirimYaniti(BaseModel):
    """POST /api/bildirimler yanıtı."""

    takip_kodu: str
    olay_id: int
    olay_bildirim_sayisi: int


class TakipYaniti(BaseModel):
    """GET /api/takip/{takip_kodu} yanıtı. ip_hash, foto yolu gibi iç bilgiler bilerek yok."""

    takip_kodu: str
    durum: Literal["alindi", "toplandi"]
    durum_metni: str
    konteyner_kodu: str
    mahalle: str
    bildirim_zamani: datetime
    toplanma_zamani: datetime | None
