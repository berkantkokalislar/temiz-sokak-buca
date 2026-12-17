"""Fotoğraf servisi.

Yüklenen fotoğrafı:
  1. Uzun kenarı en fazla 1280 px olacak şekilde küçültür (Pillow).
  2. Tüm meta veriyi siler: EXIF, GPS konumu ve diğer etiketler (KVKK).
  3. Supabase Storage'daki özel `fotograflar` bucket'ına yükler ve bucket içindeki yolunu döndürür.

Bu dosyadaki `foto_kaydet` imzası çağıran tarafla (app/routers/bildirim.py) uyumludur:
girdi bayt + içerik türü, çıktı veritabanına yazılacak yol.

Gerekli ortam değişkenleri: SUPABASE_URL, SUPABASE_SERVICE_KEY.
"""

import io
import os
import uuid

import httpx
from PIL import Image, ImageOps

# Çok büyük (sıkıştırma bombası) görüntüleri reddet. Pillow bu sınırın 1 katında yalnızca uyarır,
# 2 katında DecompressionBombError atar: hata sınırı 50M piksel olur, 48 MP telefon fotoğrafları
# geçer, Render'ın 512 MB belleği korunur.
Image.MAX_IMAGE_PIXELS = 25_000_000

BUCKET = "fotograflar"
AZAMI_KENAR = 1280  # piksel; uzun kenar bu değeri geçerse orantılı küçültülür
JPEG_KALITE = 85
IMZALI_BAGLANTI_SURESI = 300  # saniye; panelde fotoğrafı açmak için kısa süreli bağlantı

UZANTILAR = {"image/jpeg": "jpg", "image/png": "png"}
KAYIT_BICIMI = {"image/jpeg": "JPEG", "image/png": "PNG"}


class FotoIslenemedi(Exception):
    """Dosya fotoğraf olarak çözümlenemedi ya da bozuk."""


def _temizle_ve_kucult(icerik: bytes, icerik_turu: str) -> bytes:
    """Fotoğrafı küçültür ve meta verisiz olarak yeniden kodlar."""
    try:
        with Image.open(io.BytesIO(icerik)) as kaynak:
            # Döndürme bilgisini (EXIF Orientation) görüntüye uygula; etiketi bundan sonra atacağız.
            resim = ImageOps.exif_transpose(kaynak)
            resim.load()
    except (OSError, ValueError, Image.DecompressionBombError) as hata:
        raise FotoIslenemedi("Fotoğraf çözümlenemedi") from hata

    if max(resim.size) > AZAMI_KENAR:
        resim.thumbnail((AZAMI_KENAR, AZAMI_KENAR), Image.Resampling.LANCZOS)

    # Meta veri, içerikten bağımsız olarak kopyalanmasın diye bilgi sözlüğünü boşaltıyoruz.
    resim.info = {}
    if icerik_turu == "image/jpeg" and resim.mode not in ("RGB", "L"):
        resim = resim.convert("RGB")

    cikti = io.BytesIO()
    if icerik_turu == "image/jpeg":
        resim.save(cikti, KAYIT_BICIMI[icerik_turu], quality=JPEG_KALITE)
    else:
        resim.save(cikti, KAYIT_BICIMI[icerik_turu])
    return cikti.getvalue()


def _istemci() -> httpx.Client:
    return httpx.Client(timeout=15)


def _supabase_adresi() -> str:
    return os.environ["SUPABASE_URL"].rstrip("/")


def _yetki_basliklari() -> dict[str, str]:
    anahtar = os.environ["SUPABASE_SERVICE_KEY"]
    return {"Authorization": f"Bearer {anahtar}", "apikey": anahtar}


def _yukle(yol: str, icerik: bytes, icerik_turu: str) -> None:
    adres = f"{_supabase_adresi()}/storage/v1/object/{BUCKET}/{yol}"
    basliklar = {**_yetki_basliklari(), "Content-Type": icerik_turu, "x-upsert": "false"}
    with _istemci() as istemci:
        cevap = istemci.post(adres, headers=basliklar, content=icerik)
    cevap.raise_for_status()


def imzali_baglanti(yol: str, sure: int = IMZALI_BAGLANTI_SURESI) -> str:
    """Özel bucket'taki fotoğraf için `sure` saniye geçerli bir bağlantı üretir."""
    adres = f"{_supabase_adresi()}/storage/v1/object/sign/{BUCKET}/{yol}"
    with _istemci() as istemci:
        cevap = istemci.post(adres, headers=_yetki_basliklari(), json={"expiresIn": sure})
    cevap.raise_for_status()
    return f"{_supabase_adresi()}/storage/v1{cevap.json()['signedURL']}"


def foto_kaydet(icerik: bytes, icerik_turu: str) -> str:
    """Fotoğrafı işleyip depoya yazar; bucket içindeki yolunu döndürür."""
    uzanti = UZANTILAR[icerik_turu]
    islenmis = _temizle_ve_kucult(icerik, icerik_turu)
    yol = f"{uuid.uuid4().hex}.{uzanti}"
    _yukle(yol, islenmis, icerik_turu)
    return yol
