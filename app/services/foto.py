"""Fotoğraf servisi.

GEÇİCİ: TSB-5 (Tarık) bu dosyayı dolduracak: Pillow ile 1280 px'e küçültme, EXIF silme,
Supabase Storage'daki özel `fotograflar` bucket'ına yükleme ve imzalı URL üretme.

Şimdilik fotoğraf hiçbir yere kaydedilmiyor; yalnızca veritabanına yazılacak yol üretiliyor.
TSB-6'daki endpoint bu fonksiyonu çağırıyor, imzası (girdi: bayt + içerik türü, çıktı: yol)
aynı kalırsa endpoint'te değişiklik gerekmez.
"""

import uuid

UZANTILAR = {"image/jpeg": "jpg", "image/png": "png"}


def foto_kaydet(icerik: bytes, icerik_turu: str) -> str:
    uzanti = UZANTILAR.get(icerik_turu, "bin")
    return f"kaydedilmedi/{uuid.uuid4().hex}.{uzanti}"
