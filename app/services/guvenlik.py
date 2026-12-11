import hashlib
import hmac
import os


def ip_hash(ip: str) -> str:
    """IP adresini tuzlu hash'e çevirir; ham IP hiçbir yerde saklanmaz.

    Spam kuralı (aynı IP, aynı konteyner, 1 saat) TSB-11'de bu değeri kullanacak.
    """
    tuz = os.environ.get("IP_TUZU")
    if not tuz:
        raise RuntimeError("IP_TUZU tanımlı değil (.env dosyasına bak)")
    return hmac.new(tuz.encode(), ip.encode(), hashlib.sha256).hexdigest()
