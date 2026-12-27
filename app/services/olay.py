"""TSB-14: belediye paneli için açık olay listesi (skora göre) ve olay detayı."""

import logging
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Bildirim, Konteyner, Olay
from app.schemas import (
    BildirimOzeti,
    OlayDetayi,
    OlayOzeti,
    ToplanamadiYaniti,
    ToplandiYaniti,
)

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
        "toplanamama_sebebi": olay.toplanamama_sebebi,
        "toplanamama_notu": olay.toplanamama_notu,
        "toplanamama_zamani": olay.toplanamama_zamani,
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


# --- TSB-15: Toplandı ---


class OlayBulunamadi(Exception):
    pass


class OlayZatenToplandi(Exception):
    pass


def olayi_topla(oturum: Session, olay_id: int) -> ToplandiYaniti:
    """Açık olayı kapatır. Tek UPDATE: iki ekip aynı anda bassa yalnızca biri başarılı olur.

    WHERE durum = 'acik' koşulu sayesinde ikinci istek satırı bulamaz ve 409 alır.
    """
    satir = oturum.execute(
        update(Olay)
        .where(Olay.id == olay_id, Olay.durum == "acik")
        .values(durum="toplandi", toplanma_zamani=func.now())
        .returning(Olay.id, Olay.toplanma_zamani)
        .execution_options(synchronize_session=False)
    ).first()
    if satir is None:
        oturum.rollback()
        if oturum.get(Olay, olay_id) is None:
            raise OlayBulunamadi
        raise OlayZatenToplandi
    oturum.commit()
    return ToplandiYaniti(id=satir.id, durum="toplandi", toplanma_zamani=satir.toplanma_zamani)


# --- TSB-31: Toplanamadı ---


def olay_toplanamadi(
    oturum: Session, olay_id: int, sebep: str, not_metni: str | None
) -> ToplanamadiYaniti:
    """Ekip gitti ama toplayamadı: sebep yazılır, olay açık kalır ve skoru artmaya devam eder.

    Aynı olay için tekrar çağrılırsa son kayıt geçerli olur. Kapalı olay değişmez.
    """
    satir = oturum.execute(
        update(Olay)
        .where(Olay.id == olay_id, Olay.durum == "acik")
        .values(
            toplanamama_sebebi=sebep,
            toplanamama_notu=not_metni,
            toplanamama_zamani=func.now(),
        )
        .returning(Olay.toplanamama_zamani)
        .execution_options(synchronize_session=False)
    ).first()
    if satir is None:
        oturum.rollback()
        if oturum.get(Olay, olay_id) is None:
            raise OlayBulunamadi
        raise OlayZatenToplandi
    oturum.commit()
    return ToplanamadiYaniti(
        id=olay_id,
        durum="acik",
        toplanamama_sebebi=sebep,
        toplanamama_notu=not_metni,
        toplanamama_zamani=satir.toplanamama_zamani,
    )
