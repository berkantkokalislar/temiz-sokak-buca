"""TSB-32: önerilen toplama rotası. Ekip ya da yönetici girişi ister."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.routers.auth import rol_gerekli
from app.schemas import RotaYaniti
from app.services.rota import AZAMI_DURAK, rota_oner

router = APIRouter(
    prefix="/api",
    tags=["belediye paneli"],
    dependencies=[Depends(rol_gerekli("ekip", "yonetici"))],
)


@router.get("/rota", response_model=RotaYaniti)
def rota(
    oturum: Annotated[Session, Depends(oturum_al)],
    azami_durak: Annotated[int, Query(ge=1, le=AZAMI_DURAK)] = AZAMI_DURAK,
) -> RotaYaniti:
    """En yüksek skorlu açık olaylar; garajdan çıkıp hepsine uğrayan en kısa sırayla."""
    return rota_oner(oturum, azami_durak)
