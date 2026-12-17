"""TSB-16: GET /api/seffaflik"""

from datetime import UTC, datetime, timedelta

from app.models import Konteyner, Mahalle, Olay


def olay_ekle(oturum, konteyner_id, acilis_once, toplanma_once=None):
    """acilis_once / toplanma_once: şimdiden ne kadar önce (timedelta)."""
    simdi = datetime.now(UTC)
    olay = Olay(
        konteyner_id=konteyner_id,
        durum="toplandi" if toplanma_once is not None else "acik",
        acilis_zamani=simdi - acilis_once,
        toplanma_zamani=simdi - toplanma_once if toplanma_once is not None else None,
    )
    oturum.add(olay)
    oturum.commit()
    return olay


def test_veri_yoksa_bos_liste(istemci):
    yanit = istemci.get("/api/seffaflik")
    assert yanit.status_code == 200
    assert yanit.json() == []


def test_yalnizca_son_30_gunde_toplananlar_sayilir(istemci, oturum):
    # 10 gün önce açıldı, 6 saat sonra toplandı → sayılır
    olay_ekle(oturum, 1, timedelta(days=10, hours=6), timedelta(days=10))
    # 40 gün önce toplandı → sayılmaz
    olay_ekle(oturum, 1, timedelta(days=40, hours=3), timedelta(days=40))
    # Açık olay → sayılmaz
    olay_ekle(oturum, 2, timedelta(hours=2))

    yanit = istemci.get("/api/seffaflik")
    assert yanit.status_code == 200
    assert yanit.json() == [{"mahalle": "Kuruçeşme", "toplanan_olay": 1, "ort_saat": 6.0}]


def test_ortalama_saat_bir_ondalik_ve_mahalle_bazinda(istemci, oturum):
    adatepe = Mahalle(ad="Adatepe")
    oturum.add(adatepe)
    oturum.flush()
    konteyner = Konteyner(kod="ADT-01", mahalle_id=adatepe.id, enlem=38.38, boylam=27.18)
    oturum.add(konteyner)
    oturum.commit()

    # Kuruçeşme: 2 saat ve 3 saat 30 dk → ort. 2,75 → 2,8
    olay_ekle(oturum, 1, timedelta(days=5, hours=2), timedelta(days=5))
    olay_ekle(oturum, 2, timedelta(days=3, hours=3, minutes=30), timedelta(days=3))
    # Adatepe: 5 saat 24 dk → 5,4
    olay_ekle(oturum, konteyner.id, timedelta(days=1, hours=5, minutes=24), timedelta(days=1))

    assert istemci.get("/api/seffaflik").json() == [
        {"mahalle": "Adatepe", "toplanan_olay": 1, "ort_saat": 5.4},
        {"mahalle": "Kuruçeşme", "toplanan_olay": 2, "ort_saat": 2.8},
    ]
