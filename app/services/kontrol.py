"""TSB-11: bildirim gönderiminde dosya ve spam kontrolleri."""

from datetime import timedelta

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.models import Bildirim

AZAMI_BOYUT = 5 * 1024 * 1024  # 5 MB
SPAM_SURESI = timedelta(hours=1)

# Dosyanın türünü uzantısına ya da tarayıcının söylediğine değil, ilk baytlarına bakarak anlıyoruz.
IMZALAR = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
}


def foto_turu(icerik: bytes) -> str | None:
    """JPEG ya da PNG ise içerik türünü, değilse None döner."""
    for tur, imza in IMZALAR.items():
        if icerik.startswith(imza):
            return tur
    return None


def yakin_zamanda_bildirdi_mi(oturum: Session, konteyner_id: int, ip_hash: str) -> bool:
    """Aynı IP aynı konteynere son 1 saat içinde bildirim gönderdi mi?"""
    sorgu = select(
        exists().where(
            Bildirim.konteyner_id == konteyner_id,
            Bildirim.ip_hash == ip_hash,
            Bildirim.olusturma_zamani > func.now() - SPAM_SURESI,
        )
    )
    return bool(oturum.scalar(sorgu))
