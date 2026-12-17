from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.schemas import BildirimYaniti
from app.services import foto
from app.services.birlestirme import KonteynerBulunamadi, bildirim_kaydet, konteyner_dogrula
from app.services.guvenlik import ip_hash
from app.services.kontrol import AZAMI_BOYUT, foto_turu, yakin_zamanda_bildirdi_mi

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

    # Sınırdan 1 bayt fazlasını okumak, dosyanın büyük olup olmadığını anlamaya yeter.
    icerik = foto_dosyasi.file.read(AZAMI_BOYUT + 1)
    if not icerik:
        raise HTTPException(422, "Fotoğraf boş")
    if len(icerik) > AZAMI_BOYUT:
        raise HTTPException(413, "Fotoğraf 5 MB'tan büyük olamaz")
    icerik_turu = foto_turu(icerik)
    if icerik_turu is None:
        raise HTTPException(415, "Yalnızca JPEG veya PNG fotoğraf yüklenebilir")

    istemci_ip = request.client.host if request.client else "bilinmiyor"
    istemci_hash = ip_hash(istemci_ip)
    # Spam kontrolü fotoğraf yüklenmeden önce: reddedilecek fotoğraf depoya hiç gitmesin.
    if yakin_zamanda_bildirdi_mi(oturum, konteyner_id, istemci_hash):
        raise HTTPException(429, "Bu konteyner için son 1 saatte zaten bildirim gönderdiniz")

    try:
        foto_yolu = kaydet(icerik, icerik_turu)
    except foto.FotoIslenemedi:
        raise HTTPException(422, "Fotoğraf açılamadı, başka bir fotoğraf deneyin") from None
    aciklama = (aciklama or "").strip() or None

    try:
        sonuc = bildirim_kaydet(
            oturum,
            konteyner_id=konteyner_id,
            foto_yolu=foto_yolu,
            aciklama=aciklama,
            ip_hash=istemci_hash,
        )
    except KonteynerBulunamadi:  # bu arada pasif yapılmış olabilir
        raise HTTPException(404, "Konteyner bulunamadı") from None

    return BildirimYaniti(
        takip_kodu=sonuc.takip_kodu,
        olay_id=sonuc.olay_id,
        olay_bildirim_sayisi=sonuc.olay_bildirim_sayisi,
    )
