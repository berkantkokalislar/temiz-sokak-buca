from fastapi.testclient import TestClient

from app.db import baglanti_adresi
from app.main import app
from app.models import Base

istemci = TestClient(app)


def test_health_calisiyor():
    yanit = istemci.get("/health")
    assert yanit.status_code == 200
    assert yanit.json() == {"durum": "ok"}


def test_swagger_aciliyor():
    assert istemci.get("/docs").status_code == 200


def test_ana_sayfa_aciliyor():
    yanit = istemci.get("/")
    assert yanit.status_code == 200
    assert "Temiz Sokak Buca" in yanit.text


def test_dort_tablo_tanimli():
    assert set(Base.metadata.tables) == {"mahalleler", "konteynerler", "olaylar", "bildirimler"}


def test_supabase_adresi_psycopg_icin_cevriliyor():
    assert baglanti_adresi("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"


def test_harita_dosyalari_sunuluyor():
    for adres in ("/css/stil.css", "/js/harita.js", "/mock/konteynerler.json", "/sablon.html"):
        assert istemci.get(adres).status_code == 200, adres


def test_mock_veri_api_sozlesmesine_uygun():
    mahalleler = istemci.get("/mock/mahalleler.json").json()
    konteynerler = istemci.get("/mock/konteynerler.json").json()
    mahalle_idleri = {m["id"] for m in mahalleler}
    assert len(mahalleler) == 1  # örnek veri yalnızca Adatepe (TSB-3)
    assert len(konteynerler) == 40
    for k in konteynerler:
        assert {"id", "kod", "mahalle_id", "enlem", "boylam", "adres_tarifi", "acik_olay"} <= set(k)
        assert k["mahalle_id"] in mahalle_idleri
        assert isinstance(k["acik_olay"], bool)


def test_bildirim_formu_ana_sayfada():
    yanit = istemci.get("/")
    assert 'id="bildirim-dialog"' in yanit.text
    assert 'name="foto"' in yanit.text
    assert "/js/bildirim.js" in yanit.text


def test_bildirim_js_sunuluyor():
    assert istemci.get("/js/bildirim.js").status_code == 200
