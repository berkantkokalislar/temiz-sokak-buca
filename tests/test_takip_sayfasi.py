from fastapi.testclient import TestClient

from app.main import app

istemci = TestClient(app)


def test_takip_sayfasi_aciliyor():
    yanit = istemci.get("/takip.html")
    assert yanit.status_code == 200
    assert 'id="takip-form"' in yanit.text
    assert 'name="kod"' in yanit.text
    assert "/js/takip.js" in yanit.text


def test_takip_dosyalari_sunuluyor():
    for adres in ("/js/takip.js", "/css/takip.css"):
        assert istemci.get(adres).status_code == 200, adres
