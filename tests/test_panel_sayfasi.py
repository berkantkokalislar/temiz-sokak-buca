"""TSB-19 belediye paneli sayfası."""

from fastapi.testclient import TestClient

from app.main import app

istemci = TestClient(app)


def test_panel_sayfasi_aciliyor():
    yanit = istemci.get("/panel.html")
    assert yanit.status_code == 200
    assert 'id="giris-form"' in yanit.text
    assert 'id="olay-listesi"' in yanit.text
    assert 'id="detay-dialog"' in yanit.text
    assert 'href="/panel.html" aria-current="page"' in yanit.text
    assert "/js/panel.js" in yanit.text


def test_panel_dosyalari_sunuluyor():
    for adres in ("/js/panel.js", "/css/panel.css"):
        assert istemci.get(adres).status_code == 200, adres


def test_panel_gercek_api_kullaniyor():
    kod = istemci.get("/js/panel.js").text
    assert "const MOCK_VERI = false;" in kod
    for adres in ("/api/auth/giris", "/api/olaylar", "/toplandi", "/toplanamadi", "/api/auth/ben"):
        assert adres in kod, adres
