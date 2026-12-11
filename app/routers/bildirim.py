from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.schemas import BildirimYaniti
from app.services import foto
from app.services.birlestirme import KonteynerBulunamadi, bildirim_kaydet, konteyner_dogrula
from app.services.guvenlik import ip_hash

router = APIRouter(prefix="/api", tags=["bildirim"])


def foto_kaydedici() -> Callable[[bytes, str], str]:
    """Testlerde değiştirilebilsin diye bağımlılık olarak veriliyor."""
    return foto.foto_kaydet


@router.post("/bildirimler", response_model=BildirimYaniti, status_code=201)
def bildirim_gonder(
    request: Request,
    konteyner_id: Annotated[int, Form()],
    foto_dosyasi: Annotated[UploadFile, File(alias="foto")],
    oturum: Annotated[Session, Depends(oturum_al)],
    kaydet: Annotated[Callable[[bytes, str], str], Depends(foto_kaydedici)],
    aciklama: Annotated[str | None, Form(max_length=500)] = None,
) -> BildirimYaniti:
    """Fotoğraflı taşma bildirimi. Aynı konteynerin açık olayı varsa ona eklenir."""
    try:
        konteyner_dogrula(oturum, konteyner_id)
    except KonteynerBulunamadi:
        raise HTTPException(404, "Konteyner bulunamadı") from None

    icerik = foto_dosyasi.file.read()
    if not icerik:
        raise HTTPException(422, "Fotoğraf boş")
    # Dosya türü (415), boyut (413) ve spam (429) kontrolleri TSB-11'de buraya eklenecek.

    foto_yolu = kaydet(icerik, foto_dosyasi.content_type or "")
    aciklama = (aciklama or "").strip() or None
    istemci_ip = request.client.host if request.client else "bilinmiyor"

    try:
        sonuc = bildirim_kaydet(
            oturum,
            konteyner_id=konteyner_id,
            foto_yolu=foto_yolu,
            aciklama=aciklama,
            ip_hash=ip_hash(istemci_ip),
        )
    except KonteynerBulunamadi:  # bu arada pasif yapılmış olabilir
        raise HTTPException(404, "Konteyner bulunamadı") from None

    return BildirimYaniti(
        takip_kodu=sonuc.takip_kodu,
        olay_id=sonuc.olay_id,
        olay_bildirim_sayisi=sonuc.olay_bildirim_sayisi,
    )
