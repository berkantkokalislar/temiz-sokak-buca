"""TSB-20 şeffaflık sayfası ve Sprint 2 mock dosyaları (API sözleşmesiyle aynı biçimde mi?)."""

from fastapi.testclient import TestClient

from app.main import app

istemci = TestClient(app)

OLAY_ALANLARI = {
    "id",
    "konteyner_id",
    "konteyner_kod",
    "adres_tarifi",
    "enlem",
    "boylam",
    "bildirim_sayisi",
    "acilis_zamani",
    "bekleme_saati",
    "hassas_yakin",
    "skor",
    "toplanamama_sebebi",
    "toplanamama_notu",
    "toplanamama_zamani",
}


def _skor(olay: dict) -> int:
    hassas = 20 if olay["hassas_yakin"] else 0
    return min(olay["bildirim_sayisi"], 5) * 10 + min(olay["bekleme_saati"], 30) + hassas


def test_seffaflik_sayfasi_aciliyor():
    yanit = istemci.get("/seffaflik.html")
    assert yanit.status_code == 200
    assert 'id="sf-tablo"' in yanit.text
    assert 'href="/seffaflik.html" aria-current="page"' in yanit.text
    assert "/js/seffaflik.js" in yanit.text


def test_seffaflik_dosyalari_sunuluyor():
    for adres in ("/js/seffaflik.js", "/css/seffaflik.css"):
        assert istemci.get(adres).status_code == 200, adres


def test_mock_seffaflik_sozlesmeye_uygun():
    satirlar = istemci.get("/mock/seffaflik.json").json()
    assert len(satirlar) == 1
    for s in satirlar:
        assert set(s) == {"mahalle", "toplanan_olay", "ort_saat"}
        assert isinstance(s["toplanan_olay"], int)
        assert isinstance(s["ort_saat"], float)


def test_mock_olaylar_sozlesmeye_uygun():
    olaylar = istemci.get("/mock/olaylar.json").json()
    assert 4 <= len(olaylar) <= 5
    for o in olaylar:
        assert set(o) == OLAY_ALANLARI
        assert o["skor"] == _skor(o)
    skorlar = [o["skor"] for o in olaylar]
    assert skorlar == sorted(skorlar, reverse=True)
    assert any(o["hassas_yakin"] for o in olaylar)


def test_mock_olay_detayi_sozlesmeye_uygun():
    detay = istemci.get("/mock/olay-detay.json").json()
    assert OLAY_ALANLARI | {"durum", "toplanma_zamani", "bildirimler"} == set(detay)
    assert detay["durum"] == "acik"
    assert len(detay["bildirimler"]) == 2
    for b in detay["bildirimler"]:
        assert set(b) == {"foto_url", "aciklama", "olusturma_zamani"}
        assert istemci.get(b["foto_url"]).status_code == 200


def test_mock_giris_sozlesmeye_uygun():
    assert istemci.get("/mock/giris.json").json() == {"token": "sahte", "rol": "ekip"}
