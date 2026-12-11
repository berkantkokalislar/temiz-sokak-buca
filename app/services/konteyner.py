"""TSB-4: harita için mahalle ve konteyner listeleri."""

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import Konteyner, Mahalle, Olay
from app.schemas import KonteynerYaniti, MahalleYaniti

# Konteynerin açık (toplanmamış) bir olayı var mı? Haritada kırmızı/yeşil rengi bu belirler.
ACIK_OLAY = (
    exists().where(Olay.konteyner_id == Konteyner.id, Olay.durum == "acik").label("acik_olay")
)


def mahalle_listesi(oturum: Session) -> list[MahalleYaniti]:
    mahalleler = oturum.scalars(select(Mahalle).order_by(Mahalle.ad))
    return [MahalleYaniti(id=m.id, ad=m.ad) for m in mahalleler]


def _yanit(konteyner: Konteyner, acik_olay: bool) -> KonteynerYaniti:
    return KonteynerYaniti(
        id=konteyner.id,
        kod=konteyner.kod,
        mahalle_id=konteyner.mahalle_id,
        enlem=konteyner.enlem,
        boylam=konteyner.boylam,
        adres_tarifi=konteyner.adres_tarifi,
        acik_olay=acik_olay,
    )


def konteyner_listesi(oturum: Session, mahalle_id: int | None = None) -> list[KonteynerYaniti]:
    """Yalnızca aktif konteynerler; mahalle_id verilirse o mahalleninkiler."""
    sorgu = select(Konteyner, ACIK_OLAY).where(Konteyner.aktif).order_by(Konteyner.kod)
    if mahalle_id is not None:
        sorgu = sorgu.where(Konteyner.mahalle_id == mahalle_id)
    return [_yanit(k, acik) for k, acik in oturum.execute(sorgu)]


def konteyner_detayi(oturum: Session, konteyner_id: int) -> KonteynerYaniti | None:
    sorgu = select(Konteyner, ACIK_OLAY).where(Konteyner.id == konteyner_id, Konteyner.aktif)
    satir = oturum.execute(sorgu).first()
    return None if satir is None else _yanit(*satir)
