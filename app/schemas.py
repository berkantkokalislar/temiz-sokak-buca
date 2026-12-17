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


class MahalleYaniti(BaseModel):
    """GET /api/mahalleler satırı."""

    id: int
    ad: str


class KonteynerYaniti(BaseModel):
    """GET /api/konteynerler satırı. Ayşe'nin static/mock/konteynerler.json'u ile aynı alanlar."""

    id: int
    kod: str
    mahalle_id: int
    enlem: float
    boylam: float
    adres_tarifi: str | None
    acik_olay: bool


# --- TSB-16 ---
class SeffaflikSatiri(BaseModel):
    """GET /api/seffaflik satırı. Ayşe'nin şeffaflık sayfası bu alanları kullanıyor."""

    mahalle: str
    toplanan_olay: int
    ort_saat: float
