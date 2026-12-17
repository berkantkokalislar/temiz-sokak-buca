"""TSB-16: şeffaflık panosu sorgusu.

Son 30 günde toplanan olaylar, mahalle bazında: kaç olay toplandı ve bildirimden
toplanmaya kadar ortalama kaç saat geçti (1 ondalık).
"""

from sqlalchemy import Numeric, cast, func, select
from sqlalchemy.orm import Session

from app.models import Konteyner, Mahalle, Olay
from app.schemas import SeffaflikSatiri

GUN_SAYISI = 30


def seffaflik_listesi(oturum: Session) -> list[SeffaflikSatiri]:
    saat = func.extract("epoch", Olay.toplanma_zamani - Olay.acilis_zamani) / 3600
    ort_saat = func.round(cast(func.avg(saat), Numeric), 1)
    sorgu = (
        select(
            Mahalle.ad.label("mahalle"),
            func.count(Olay.id).label("toplanan_olay"),
            ort_saat.label("ort_saat"),
        )
        .join(Konteyner, Konteyner.id == Olay.konteyner_id)
        .join(Mahalle, Mahalle.id == Konteyner.mahalle_id)
        .where(
            Olay.durum == "toplandi",
            Olay.toplanma_zamani >= func.now() - func.make_interval(0, 0, 0, GUN_SAYISI),
        )
        .group_by(Mahalle.ad)
        .order_by(Mahalle.ad)
    )
    return [
        SeffaflikSatiri(
            mahalle=satir.mahalle,
            toplanan_olay=satir.toplanan_olay,
            ort_saat=float(satir.ort_saat),
        )
        for satir in oturum.execute(sorgu)
    ]
