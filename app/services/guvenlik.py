import hashlib
import hmac
import json
import logging
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

import bcrypt
import jwt

logger = logging.getLogger(__name__)


def ip_hash(ip: str) -> str:
    """IP adresini tuzlu hash'e çevirir; ham IP hiçbir yerde saklanmaz.

    Spam kuralı (aynı IP, aynı konteyner, 1 saat) TSB-11'de bu değeri kullanacak.
    """
    tuz = os.environ.get("IP_TUZU")
    if not tuz:
        raise RuntimeError("IP_TUZU tanımlı değil (.env dosyasına bak)")
    return hmac.new(tuz.encode(), ip.encode(), hashlib.sha256).hexdigest()


# --- TSB-12: belediye paneli hesapları ve JWT ---

ROLLER = ("ekip", "yonetici")
TOKEN_SURESI = timedelta(hours=8)  # bir vardiya
JWT_ALGORITMASI = "HS256"


@dataclass(frozen=True)
class PanelKullanicisi:
    eposta: str
    sifre_hash: str
    rol: str


def panel_kullanicilari() -> dict[str, PanelKullanicisi]:
    """PANEL_KULLANICILARI ortam değişkenini okur: e-posta (küçük harf) → kullanıcı.

    Değişken yoksa ya da bozuksa boş sözlük döner: uygulama çökmez, sadece kimse giriş yapamaz.
    Her istekte yeniden okunur; Render'da hesap silinirse o hesabın token'ı da geçersiz olur.
    """
    ham = os.environ.get("PANEL_KULLANICILARI", "").strip()
    if not ham:
        return {}
    try:
        liste = json.loads(ham)
    except json.JSONDecodeError:
        logger.warning("PANEL_KULLANICILARI geçerli bir JSON değil; panel girişi kapalı")
        return {}
    if not isinstance(liste, list):
        logger.warning("PANEL_KULLANICILARI bir liste olmalı; panel girişi kapalı")
        return {}

    kullanicilar: dict[str, PanelKullanicisi] = {}
    for kayit in liste:
        try:
            eposta = str(kayit["eposta"]).strip().lower()
            sifre_hash = str(kayit["sifre_hash"])
            rol = str(kayit["rol"])
        except (KeyError, TypeError):
            logger.warning("PANEL_KULLANICILARI içinde eksik alanlı bir kayıt atlandı")
            continue
        if rol not in ROLLER:
            logger.warning("PANEL_KULLANICILARI içinde bilinmeyen rol atlandı: %s", rol)
            continue
        kullanicilar[eposta] = PanelKullanicisi(eposta, sifre_hash, rol)
    return kullanicilar


@lru_cache
def _sahte_hash() -> bytes:
    """Olmayan e-postada da bcrypt çalışsın; yanıt süresi hesabın varlığını ele vermez."""
    return bcrypt.hashpw(b"olmayan-hesap", bcrypt.gensalt())


def kullanici_dogrula(eposta: str, sifre: str) -> PanelKullanicisi | None:
    """E-posta ve şifre doğruysa kullanıcıyı, değilse None döner."""
    kullanici = panel_kullanicilari().get(eposta.strip().lower())
    hedef = kullanici.sifre_hash.encode() if kullanici else _sahte_hash()
    try:
        dogru = bcrypt.checkpw(sifre.encode(), hedef)
    except ValueError:  # bozuk hash ya da 72 bayttan uzun şifre
        dogru = False
    return kullanici if kullanici and dogru else None


def _jwt_anahtari() -> str:
    anahtar = os.environ.get("JWT_SECRET")
    if not anahtar:
        raise RuntimeError("JWT_SECRET tanımlı değil (.env dosyasına bak)")
    return anahtar


def token_uret(kullanici: PanelKullanicisi, simdi: datetime | None = None) -> str:
    simdi = simdi or datetime.now(UTC)
    yuk = {"sub": kullanici.eposta, "rol": kullanici.rol, "iat": simdi, "exp": simdi + TOKEN_SURESI}
    return jwt.encode(yuk, _jwt_anahtari(), algorithm=JWT_ALGORITMASI)


def token_coz(token: str) -> dict[str, Any]:
    """İmza ve süre kontrol edilir; geçersizse jwt.InvalidTokenError fırlatır."""
    return jwt.decode(
        token, _jwt_anahtari(), algorithms=[JWT_ALGORITMASI], options={"require": ["exp", "sub"]}
    )
