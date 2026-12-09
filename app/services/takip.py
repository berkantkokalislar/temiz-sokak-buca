"""TSB-7: takip koduyla bildirimin bağlı olduğu olayın durumu."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bildirim, Konteyner, Mahalle, Olay
from app.schemas import TakipYaniti

DURUM_METINLERI = {
    "acik": ("alindi", "Alındı"),
    "toplandi": ("toplandi", "Toplandı"),
}


def kodu_duzelt(takip_kodu: str) -> str:
    """Vatandaş kodu küçük harfle ya da boşlukla yazabilir: ' tsb-7k2qx ' -> 'TSB-7K2QX'."""
    return takip_kodu.strip().upper()


def takip_bilgisi(oturum: Session, takip_kodu: str) -> TakipYaniti | None:
    sorgu = (
        select(
            Bildirim.takip_kodu,
            Bildirim.olusturma_zamani,
            Olay.durum,
            Olay.toplanma_zamani,
            Konteyner.kod,
            Mahalle.ad,
        )
        .join(Olay, Olay.id == Bildirim.olay_id)
        .join(Konteyner, Konteyner.id == Bildirim.konteyner_id)
        .join(Mahalle, Mahalle.id == Konteyner.mahalle_id)
        .where(Bildirim.takip_kodu == kodu_duzelt(takip_kodu))
    )
    satir = oturum.execute(sorgu).first()
    if satir is None:
        return None

    durum, durum_metni = DURUM_METINLERI[satir.durum]
    return TakipYaniti(
        takip_kodu=satir.takip_kodu,
        durum=durum,
        durum_metni=durum_metni,
        konteyner_kodu=satir.kod,
        mahalle=satir.ad,
        bildirim_zamani=satir.olusturma_zamani,
        toplanma_zamani=satir.toplanma_zamani if durum == "toplandi" else None,
    )
