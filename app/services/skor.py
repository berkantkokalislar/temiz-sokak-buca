"""TSB-13: Öncelik Skoru (0–100). Formül PROJE.md §4'te.

Skor = B + S + H
  B (bildirim)   = min(bildirim_sayısı, 5) × 10   → en fazla 50
  S (bekleme)    = min(bekleme_saati, 30)          → en fazla 30 (dolmuş her saat 1 puan)
  H (hassasiyet) = 20, konteynerin 150 m çevresinde okul / sağlık ocağı / pazar yeri varsa

Skor veritabanında saklanmaz: bekleme süresi sürekli değiştiği için liste istendiğinde hesaplanır.
"""

from datetime import datetime

BILDIRIM_PUANI = 10
AZAMI_BILDIRIM = 5
AZAMI_BEKLEME_SAATI = 30
HASSAS_PUANI = 20


def bekleme_saati(acilis: datetime, simdi: datetime) -> int:
    """Olay açılalı kaç TAM saat geçti. Saat farkı yüzünden eksi çıkarsa 0 sayılır."""
    return max(int((simdi - acilis).total_seconds() // 3600), 0)


def oncelik_skoru(
    bildirim_sayisi: int, acilis: datetime, hassas_yakin: bool, simdi: datetime
) -> int:
    b = min(bildirim_sayisi, AZAMI_BILDIRIM) * BILDIRIM_PUANI
    s = min(bekleme_saati(acilis, simdi), AZAMI_BEKLEME_SAATI)
    h = HASSAS_PUANI if hassas_yakin else 0
    return b + s + h


def siralama_anahtari(skor: int, acilis: datetime) -> tuple[int, datetime]:
    """sorted(..., key=...) için: skor azalan, eşitlikte daha önce açılan olay üstte."""
    return (-skor, acilis)
