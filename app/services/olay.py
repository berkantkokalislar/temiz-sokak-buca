"""TSB-14: belediye paneli için açık olay listesi (skora göre) ve olay detayı."""

import logging
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bildirim, Konteyner, Olay
from app.schemas import BildirimOzeti, OlayDetayi, OlayOzeti

# Modül olarak import: testlerde monkeypatch.setattr(foto, "imzali_baglanti", ...) işe yarasın.
from app.services import foto, skor

logger = logging.getLogger(__name__)


def _ozet_alanlari(olay: Olay, konteyner: Konteyner, an: datetime) -> dict[str, Any]:
    """Liste ve detayın ortak alanları; bekleme ve skor `an` anına göre hesaplanır."""
    return {
        "id": olay.id,
        "konteyner_id": konteyner.id,
        "konteyner_kod": konteyner.kod,
        "adres_tarifi": konteyner.adres_tarifi,
        "enlem": konteyner.enlem,
        "boylam": konteyner.boylam,
        "bildirim_sayisi": olay.bildirim_sayisi,
        "acilis_zamani": olay.acilis_zamani,
        "bekleme_saati": skor.bekleme_saati(olay.acilis_zamani, an),
        "hassas_yakin": konteyner.hassas_yakin,
        "skor": skor.oncelik_skoru(
            olay.bildirim_sayisi, olay.acilis_zamani, konteyner.hassas_yakin, an
        ),
    }


def acik_olaylar(oturum: Session, simdi: datetime | None = None) -> list[OlayOzeti]:
    """Açık olaylar: skor azalan, eşitlikte daha önce açılan üstte."""
    simdi = simdi or datetime.now(UTC)
    sorgu = (
        select(Olay, Konteyner)
        .join(Konteyner, Konteyner.id == Olay.konteyner_id)
        .where(Olay.durum == "acik")
    )
    ozetler = [OlayOzeti(**_ozet_alanlari(o, k, simdi)) for o, k in oturum.execute(sorgu).all()]
    return sorted(ozetler, key=lambda o: skor.siralama_anahtari(o.skor, o.acilis_zamani))


def _foto_url(yol: str) -> str | None:
    """İmzalı bağlantı alınamazsa (Supabase'e ulaşılamadı vb.) detay yine açılsın."""
    try:
        return foto.imzali_baglanti(yol)
    except (httpx.HTTPError, KeyError):
        logger.warning("Fotoğraf bağlantısı üretilemedi: %s", yol)
        return None


def olay_detayi(oturum: Session, olay_id: int, simdi: datetime | None = None) -> OlayDetayi | None:
    satir = oturum.execute(
        select(Olay, Konteyner)
        .join(Konteyner, Konteyner.id == Olay.konteyner_id)
        .where(Olay.id == olay_id)
    ).first()
    if satir is None:
        return None
    olay, konteyner = satir

    bildirimler = oturum.scalars(
        select(Bildirim)
        .where(Bildirim.olay_id == olay.id)
        .order_by(Bildirim.olusturma_zamani, Bildirim.id)
    ).all()

    # Toplanmış olayda bekleme süresi toplanma anında durur.
    an = olay.toplanma_zamani or simdi or datetime.now(UTC)
    return OlayDetayi(
        **_ozet_alanlari(olay, konteyner, an),
        durum=olay.durum,
        toplanma_zamani=olay.toplanma_zamani,
        bildirimler=[
            BildirimOzeti(
                foto_url=_foto_url(b.foto_yolu),
                aciklama=b.aciklama,
                olusturma_zamani=b.olusturma_zamani,
            )
            for b in bildirimler
        ],
    )
