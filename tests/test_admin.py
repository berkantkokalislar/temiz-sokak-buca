"""TSB-17: yönetici içe aktarma uç noktaları."""

from pathlib import Path

from sqlalchemy import select

from app.models import Konteyner

VERI = Path(__file__).resolve().parent.parent / "data"

KONTEYNER_CSV = (
    "kod,mahalle,enlem,boylam,adres_tarifi\n"
    "KNT-001,Kuruçeşme,38.3905,27.1705,Güncellenen adres\n"
    "ADT-99,Adatepe,38.3846,27.1830,Yeni konteyner\n"
)
GEOJSON = (
    '{"type": "FeatureCollection", "features": [{"type": "Feature", '
    '"geometry": {"type": "Point", "coordinates": [27.1830, 38.3846]}, '
    '"properties": {"kod": "ADT-98", "mahalle": "Adatepe", "adres_tarifi": "Köşe"}}]}'
)


def yukle(istemci, yol, ad, icerik, baslik):
    return istemci.post(yol, files={"dosya": (ad, icerik, "text/csv")}, headers=baslik)


def test_konteyner_csv_eklenir_ve_guncellenir(istemci, oturum, yonetici_basligi):
    yanit = yukle(
        istemci, "/api/admin/konteynerler/ice-aktar", "k.csv", KONTEYNER_CSV, yonetici_basligi
    )
    assert yanit.status_code == 200, yanit.text
    assert yanit.json() == {"eklenen": 1, "guncellenen": 1}
    oturum.expire_all()
    guncel = oturum.scalar(select(Konteyner).where(Konteyner.kod == "KNT-001"))
    assert guncel.adres_tarifi == "Güncellenen adres"


def test_geojson_yuklenir(istemci, oturum, yonetici_basligi):
    yanit = yukle(
        istemci, "/api/admin/konteynerler/ice-aktar", "k.geojson", GEOJSON, yonetici_basligi
    )
    assert yanit.status_code == 200, yanit.text
    assert yanit.json() == {"eklenen": 1, "guncellenen": 0}
    yeni = oturum.scalar(select(Konteyner).where(Konteyner.kod == "ADT-98"))
    assert (yeni.enlem, yeni.boylam) == (38.3846, 27.1830)


def test_repodaki_adatepe_dosyalari_yuklenir(istemci, yonetici_basligi):
    konteyner = (VERI / "konteynerler.csv").read_text(encoding="utf-8")
    hassas = (VERI / "hassas_noktalar.csv").read_text(encoding="utf-8")
    yanit = yukle(
        istemci, "/api/admin/konteynerler/ice-aktar", "k.csv", konteyner, yonetici_basligi
    )
    assert yanit.json() == {"eklenen": 28, "guncellenen": 0}
    yanit = yukle(
        istemci, "/api/admin/hassas-noktalar/ice-aktar", "h.csv", hassas, yonetici_basligi
    )
    assert yanit.status_code == 200
    assert yanit.json()["hassas_isaretlenen"] > 0


def test_hassas_nokta_konteyneri_isaretler(istemci, oturum, yonetici_basligi):
    hassas = "ad,tur,enlem,boylam\nOkul,okul,38.3901,27.1701\n"  # KNT-001'e ~15 m
    yanit = yukle(
        istemci, "/api/admin/hassas-noktalar/ice-aktar", "h.csv", hassas, yonetici_basligi
    )
    assert yanit.status_code == 200, yanit.text
    oturum.expire_all()
    assert oturum.scalar(select(Konteyner.hassas_yakin).where(Konteyner.kod == "KNT-001"))


def test_hatali_satir_400_ve_hicbir_sey_yazilmaz(istemci, oturum, yonetici_basligi):
    bozuk = "kod,mahalle,enlem,boylam,adres_tarifi\nADT-77,Adatepe,abc,27.18,\n"
    yanit = yukle(istemci, "/api/admin/konteynerler/ice-aktar", "k.csv", bozuk, yonetici_basligi)
    assert yanit.status_code == 400
    assert "2. satır" in yanit.json()["detail"]
    assert oturum.scalar(select(Konteyner).where(Konteyner.kod == "ADT-77")) is None


def test_yanlis_uzanti_400(istemci, yonetici_basligi):
    yanit = yukle(istemci, "/api/admin/konteynerler/ice-aktar", "k.txt", "x", yonetici_basligi)
    assert yanit.status_code == 400


def test_bos_dosya_400(istemci, yonetici_basligi):
    yanit = yukle(istemci, "/api/admin/konteynerler/ice-aktar", "k.csv", "", yonetici_basligi)
    assert yanit.status_code == 400


def test_ekip_rolu_403(istemci, ekip_basligi):
    yanit = yukle(
        istemci, "/api/admin/konteynerler/ice-aktar", "k.csv", KONTEYNER_CSV, ekip_basligi
    )
    assert yanit.status_code == 403
    yanit = yukle(istemci, "/api/admin/hassas-noktalar/ice-aktar", "h.csv", "x", ekip_basligi)
    assert yanit.status_code == 403


def test_giris_olmadan_401(istemci, panel_hesaplari):
    yanit = istemci.post(
        "/api/admin/konteynerler/ice-aktar", files={"dosya": ("k.csv", KONTEYNER_CSV)}
    )
    assert yanit.status_code == 401
