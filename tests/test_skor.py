"""TSB-13: öncelik skoru. Veritabanı gerektirmez."""

from datetime import UTC, datetime, timedelta

from app.services.skor import bekleme_saati, oncelik_skoru, siralama_anahtari

SIMDI = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


def once(saat: float = 0, dakika: int = 0) -> datetime:
    return SIMDI - timedelta(hours=saat, minutes=dakika)


def test_proje_md_ornegi():
    # 3 bildirim, 8 saattir bekliyor, yakınında okul var → 30 + 8 + 20
    assert oncelik_skoru(3, once(8), True, SIMDI) == 58


def test_bildirim_puani_5_bildirimde_durur():
    assert oncelik_skoru(1, SIMDI, False, SIMDI) == 10
    assert oncelik_skoru(5, SIMDI, False, SIMDI) == 50
    assert oncelik_skoru(7, SIMDI, False, SIMDI) == 50


def test_bekleme_puani_30_saatte_durur():
    assert oncelik_skoru(1, once(30), False, SIMDI) == 10 + 30
    assert oncelik_skoru(1, once(45), False, SIMDI) == 10 + 30


def test_yalnizca_dolmus_saatler_sayilir():
    assert bekleme_saati(once(dakika=59), SIMDI) == 0
    assert bekleme_saati(once(1), SIMDI) == 1
    assert bekleme_saati(once(1, 59), SIMDI) == 1


def test_gelecek_tarihli_acilis_eksi_puan_vermez():
    assert bekleme_saati(SIMDI + timedelta(minutes=5), SIMDI) == 0
    assert oncelik_skoru(1, SIMDI + timedelta(minutes=5), False, SIMDI) == 10


def test_hassas_nokta_20_puan_ekler():
    assert oncelik_skoru(2, once(3), True, SIMDI) - oncelik_skoru(2, once(3), False, SIMDI) == 20


def test_en_yuksek_skor_100():
    assert oncelik_skoru(10, once(100), True, SIMDI) == 100


def test_siralama_skor_azalan_esitlikte_eski_olay_ustte():
    olaylar = [
        {"ad": "yeni_esit", "skor": 40, "acilis": once(2)},
        {"ad": "dusuk", "skor": 15, "acilis": once(20)},
        {"ad": "yuksek", "skor": 58, "acilis": once(1)},
        {"ad": "eski_esit", "skor": 40, "acilis": once(5)},
    ]
    sirali = sorted(olaylar, key=lambda o: siralama_anahtari(o["skor"], o["acilis"]))
    assert [o["ad"] for o in sirali] == ["yuksek", "eski_esit", "yeni_esit", "dusuk"]
