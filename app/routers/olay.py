"""TSB-14: belediye paneli olay uç noktaları. Hepsi ekip ya da yönetici girişi ister."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.routers.auth import rol_gerekli
from app.schemas import OlayDetayi, OlayOzeti
from app.services.olay import acik_olaylar, olay_detayi

router = APIRouter(
    prefix="/api",
    tags=["belediye paneli"],
    dependencies=[Depends(rol_gerekli("ekip", "yonetici"))],
)


@router.get("/olaylar", response_model=list[OlayOzeti])
def olaylar(
    oturum: Annotated[Session, Depends(oturum_al)],
    durum: Literal["acik"] = "acik",
) -> list[OlayOzeti]:
    """Açık olaylar, Öncelik Skoru'na göre azalan (eşitlikte daha önce açılan üstte)."""
    return acik_olaylar(oturum)


@router.get("/olaylar/{olay_id}", response_model=OlayDetayi)
def olay(olay_id: int, oturum: Annotated[Session, Depends(oturum_al)]) -> OlayDetayi:
    """Olay detayı: bildirimler ve 5 dakika geçerli fotoğraf bağlantıları."""
    detay = olay_detayi(oturum, olay_id)
    if detay is None:
        raise HTTPException(404, "Olay bulunamadı")
    return detay
