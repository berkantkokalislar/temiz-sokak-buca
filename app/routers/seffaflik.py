from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.schemas import SeffaflikSatiri
from app.services.seffaflik import seffaflik_listesi

router = APIRouter(prefix="/api", tags=["seffaflik"])


@router.get("/seffaflik", response_model=list[SeffaflikSatiri])
def seffaflik(oturum: Annotated[Session, Depends(oturum_al)]) -> list[SeffaflikSatiri]:
    """Herkese açık: son 30 günde mahalle bazında toplanan olay sayısı ve ortalama süre (saat)."""
    return seffaflik_listesi(oturum)
