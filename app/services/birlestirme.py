"""TSB-6: bildirimleri konteyner bazında tek bir açık olay altında birleştirme."""

import secrets
from dataclasses import dataclass

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Bildirim, Konteyner, Olay

# Karışan karakterler (0/O, 1/I) yok; 32^5 ≈ 33 milyon farklı kod
TAKIP_ALFABESI = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
DENEME_SAYISI = 5


class KonteynerBulunamadi(Exception):
    pass


@dataclass
class BildirimSonucu:
    takip_kodu: str
    olay_id: int
    olay_bildirim_sayisi: int


def takip_kodu_uret() -> str:
    return "TSB-" + "".join(secrets.choice(TAKIP_ALFABESI) for _ in range(5))


def konteyner_dogrula(oturum: Session, konteyner_id: int) -> Konteyner:
    """Konteyner yoksa veya aktif değilse KonteynerBulunamadi fırlatır."""
    konteyner = oturum.get(Konteyner, konteyner_id)
    if konteyner is None or not konteyner.aktif:
        raise KonteynerBulunamadi(konteyner_id)
    return konteyner


def _olaya_bagla(oturum: Session, konteyner_id: int) -> tuple[int, int]:
    """Açık olay varsa sayısını 1 artırır, yoksa yeni olay açar. (olay_id, bildirim_sayisi) döner.

    Aynı anda iki istek gelip ikisi de "açık olay yok" görürse, ikisi de yeni olay açmaya
    çalışır; veritabanındaki tek_acik_olay indeksi ikincisini reddeder. İkinci istek
    IntegrityError alınca baştan dener ve bu kez birincinin açtığı olayı bulup sayıyı artırır.
    """
    for _ in range(DENEME_SAYISI):
        artir = (
            update(Olay)
            .where(Olay.konteyner_id == konteyner_id, Olay.durum == "acik")
            .values(bildirim_sayisi=Olay.bildirim_sayisi + 1)
            .returning(Olay.id, Olay.bildirim_sayisi)
            .execution_options(synchronize_session=False)
        )
        mevcut = oturum.execute(artir).first()
        if mevcut is not None:
            return mevcut.id, mevcut.bildirim_sayisi

        try:
            with oturum.begin_nested():
                olay = Olay(konteyner_id=konteyner_id, bildirim_sayisi=1)
                oturum.add(olay)
                oturum.flush()
            return olay.id, 1
        except IntegrityError:
            continue  # başka bir istek aynı anda olay açtı; tekrar dene, UPDATE onu bulacak

    raise RuntimeError(f"Konteyner {konteyner_id} için olay açılamadı")


def bildirim_kaydet(
    oturum: Session,
    konteyner_id: int,
    foto_yolu: str,
    aciklama: str | None,
    ip_hash: str,
) -> BildirimSonucu:
    """Tek transaction: olaya bağla (veya yeni olay aç), bildirimi kaydet, takip kodu üret."""
    try:
        konteyner_dogrula(oturum, konteyner_id)
        olay_id, sayi = _olaya_bagla(oturum, konteyner_id)

        for _ in range(DENEME_SAYISI):
            kod = takip_kodu_uret()
            try:
                with oturum.begin_nested():
                    oturum.add(
                        Bildirim(
                            olay_id=olay_id,
                            konteyner_id=konteyner_id,
                            foto_yolu=foto_yolu,
                            aciklama=aciklama,
                            takip_kodu=kod,
                            ip_hash=ip_hash,
                        )
                    )
                    oturum.flush()
                break
            except IntegrityError:
                continue  # çok düşük ihtimal: aynı takip kodu zaten var
        else:
            raise RuntimeError("Benzersiz takip kodu üretilemedi")

        oturum.commit()
    except Exception:
        oturum.rollback()
        raise

    return BildirimSonucu(takip_kodu=kod, olay_id=olay_id, olay_bildirim_sayisi=sayi)
