from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.schemas import TakipYaniti
from app.services.takip import takip_bilgisi

router = APIRouter(prefix="/api", tags=["takip"])


@router.get("/takip/{takip_kodu}", response_model=TakipYaniti)
def takip(takip_kodu: str, oturum: Annotated[Session, Depends(oturum_al)]) -> TakipYaniti:
    """Takip koduyla bildirimin durumu: Alındı ya da Toplandı; toplanamadıysa sebebiyle."""
    bilgi = takip_bilgisi(oturum, takip_kodu)
    if bilgi is None:
        raise HTTPException(404, "Bu takip koduyla bir bildirim bulunamadı")
    return bilgi
