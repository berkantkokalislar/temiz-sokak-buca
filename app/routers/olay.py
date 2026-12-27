"""TSB-14: belediye paneli olay uç noktaları. Hepsi ekip ya da yönetici girişi ister."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.routers.auth import rol_gerekli
from app.schemas import (
    OlayDetayi,
    OlayOzeti,
    ToplanamadiIstegi,
    ToplanamadiYaniti,
    ToplandiYaniti,
)
from app.services.olay import (
    OlayBulunamadi,
    OlayZatenToplandi,
    acik_olaylar,
    olay_detayi,
    olay_toplanamadi,
    olayi_topla,
)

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


@router.patch("/olaylar/{olay_id}/toplandi", response_model=ToplandiYaniti)
def toplandi(olay_id: int, oturum: Annotated[Session, Depends(oturum_al)]) -> ToplandiYaniti:
    """Olayı kapatır; vatandaşın takip sayfası "Toplandı" gösterir. Kapalı olayda 409."""
    try:
        return olayi_topla(oturum, olay_id)
    except OlayBulunamadi:
        raise HTTPException(404, "Olay bulunamadı") from None
    except OlayZatenToplandi:
        raise HTTPException(409, "Olay zaten toplandı") from None


@router.patch("/olaylar/{olay_id}/toplanamadi", response_model=ToplanamadiYaniti)
def toplanamadi(
    olay_id: int, istek: ToplanamadiIstegi, oturum: Annotated[Session, Depends(oturum_al)]
) -> ToplanamadiYaniti:
    """Ekip gitti ama toplayamadı: sebep kaydedilir, olay listede açık kalır. Kapalı olayda 409."""
    try:
        return olay_toplanamadi(oturum, olay_id, istek.sebep, istek.not_metni)
    except OlayBulunamadi:
        raise HTTPException(404, "Olay bulunamadı") from None
    except OlayZatenToplandi:
        raise HTTPException(409, "Olay zaten toplandı") from None
