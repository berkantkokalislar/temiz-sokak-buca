from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.schemas import KonteynerYaniti, MahalleYaniti
from app.services.konteyner import konteyner_detayi, konteyner_listesi, mahalle_listesi

router = APIRouter(prefix="/api", tags=["konteyner"])


@router.get("/mahalleler", response_model=list[MahalleYaniti])
def mahalleler(oturum: Annotated[Session, Depends(oturum_al)]) -> list[MahalleYaniti]:
    """Mahalle listesi, ada göre sıralı."""
    return mahalle_listesi(oturum)


@router.get("/konteynerler", response_model=list[KonteynerYaniti])
def konteynerler(
    oturum: Annotated[Session, Depends(oturum_al)],
    mahalle_id: int | None = None,
) -> list[KonteynerYaniti]:
    """Harita için aktif konteynerler; acik_olay true ise toplanmamış bir taşma bildirimi var."""
    return konteyner_listesi(oturum, mahalle_id)


@router.get("/konteynerler/{konteyner_id}", response_model=KonteynerYaniti)
def konteyner(konteyner_id: int, oturum: Annotated[Session, Depends(oturum_al)]) -> KonteynerYaniti:
    detay = konteyner_detayi(oturum, konteyner_id)
    if detay is None:
        raise HTTPException(404, "Konteyner bulunamadı")
    return detay
