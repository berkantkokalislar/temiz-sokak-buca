"""TSB-17: içe aktarma servisi (app/services/ice_aktar.py)."""

import json
from math import pi
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models import Konteyner, Mahalle
from app.services import ice_aktar
from app.services.ice_aktar import (
    HassasNokta,
    IceAktarmaHatasi,
    hassas_csv_oku,
    hassas_yakin_mi,
    hassas_yakin_yeniden_hesapla,
    haversine_metre,
    konteyner_csv_oku,
    konteyner_geojson_oku,
    konteynerleri_yukle,
)

VERI = Path(__file__).resolve().parent.parent / "data"
METRE_BASINA_DERECE = 180 / (pi * ice_aktar.DUNYA_YARICAPI_M)  # enlem yönünde

KONTEYNER_CSV = """kod,mahalle,enlem,boylam,adres_tarifi
ADT-01,Adatepe,38.384651,27.183069,Okul önü
ADT-02,Adatepe,38.383481,27.181291,
"""


# --- Mesafe ---


def test_bilinen_iki_nokta_arasi_mesafe():
    # Enlemde 0,001 derece ≈ 111,19 m
    assert haversine_metre(38.0, 27.0, 38.001, 27.0) == pytest.approx(111.19, abs=1)
    # Ekvatorda boylamda 1 derece = 2πR / 360 ≈ 111 194,9 m
    assert haversine_metre(0.0, 0.0, 0.0, 1.0) == pytest.approx(111_194.9, abs=1)


def test_149_metre_yakin_151_metre_degil():
    okul = [HassasNokta(ad="Okul", tur="okul", enlem=38.38, boylam=27.18)]
    assert hassas_yakin_mi(38.38 + 149 * METRE_BASINA_DERECE, 27.18, okul) is True
    assert hassas_yakin_mi(38.38 + 151 * METRE_BASINA_DERECE, 27.18, okul) is False


# --- Okuma ---


def test_csv_okunur_ve_bos_adres_null_olur():
    satirlar = konteyner_csv_oku(KONTEYNER_CSV)
    assert [s.kod for s in satirlar] == ["ADT-01", "ADT-02"]
    assert satirlar[0].enlem == 38.384651 and satirlar[0].boylam == 27.183069
    assert satirlar[0].adres_tarifi == "Okul önü"
    assert satirlar[1].adres_tarifi is None


def test_hatali_satirda_satir_numarali_hata():
    metin = KONTEYNER_CSV + "ADT-03,Adatepe,kirk,27.18,\n"
    with pytest.raises(IceAktarmaHatasi, match=r"^4\. satır: enlem sayı değil$"):
        konteyner_csv_oku(metin)


def test_eksik_baslik_ve_ayni_kod_hata_verir():
    with pytest.raises(IceAktarmaHatasi, match="eksik başlık: boylam"):
        konteyner_csv_oku("kod,mahalle,enlem\nA,B,38\n")
    with pytest.raises(IceAktarmaHatasi, match=r"3\. satır: ADT-01 kodu 2\. satır ile aynı"):
        konteyner_csv_oku("kod,mahalle,enlem,boylam,adres_tarifi\n" + "ADT-01,A,38,27,\n" * 2)


def test_geojson_enlem_boylam_sirasi_dogru():
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [27.183069, 38.384651]},
                "properties": {"kod": "ADT-01", "mahalle": "Adatepe", "adres_tarifi": "Köşe"},
            }
        ],
    }
    [satir] = konteyner_geojson_oku(json.dumps(geojson))
    assert satir.enlem == 38.384651
    assert satir.boylam == 27.183069
    assert (satir.kod, satir.mahalle, satir.adres_tarifi) == ("ADT-01", "Adatepe", "Köşe")


def test_geojson_point_olmayan_geometri_hata():
    geojson = {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": {"type": "LineString"}, "properties": {}}],
    }
    with pytest.raises(IceAktarmaHatasi, match=r"1\. kayıt: geometri Point olmalı"):
        konteyner_geojson_oku(json.dumps(geojson))


def test_hassas_tur_kontrolu():
    with pytest.raises(IceAktarmaHatasi, match=r"2\. satır: tur okul, saglik ya da pazar"):
        hassas_csv_oku("ad,tur,enlem,boylam\nCami,ibadet,38.38,27.18\n")


def test_repodaki_veri_dosyalari_gecerli():
    konteynerler = konteyner_csv_oku((VERI / "konteynerler.csv").read_text(encoding="utf-8"))
    noktalar = hassas_csv_oku((VERI / "hassas_noktalar.csv").read_text(encoding="utf-8"))
    assert len(konteynerler) == 28
    assert {n.tur for n in noktalar} <= ice_aktar.HASSAS_TURLER


# --- Veritabanı ---


def konteyner_sayisi(oturum):
    return oturum.scalar(select(func.count()).select_from(Konteyner))


def test_yeni_kodlar_eklenir_mahalle_olusturulur(oturum):
    sonuc = konteynerleri_yukle(oturum, konteyner_csv_oku(KONTEYNER_CSV))
    assert (sonuc.eklenen, sonuc.guncellenen) == (2, 0)
    assert oturum.scalar(select(Mahalle).where(Mahalle.ad == "Adatepe")) is not None
    assert konteyner_sayisi(oturum) == 5  # fixture'daki 3 + 2


def test_ayni_kod_ikinci_yuklemede_guncellenir(oturum):
    konteynerleri_yukle(oturum, konteyner_csv_oku(KONTEYNER_CSV))
    degisik = KONTEYNER_CSV.replace("Okul önü", "Yeni tarif").replace("38.383481", "38.4")
    sonuc = konteynerleri_yukle(oturum, konteyner_csv_oku(degisik))

    assert (sonuc.eklenen, sonuc.guncellenen) == (0, 2)
    assert konteyner_sayisi(oturum) == 5
    oturum.expire_all()
    adt1 = oturum.scalar(select(Konteyner).where(Konteyner.kod == "ADT-01"))
    adt2 = oturum.scalar(select(Konteyner).where(Konteyner.kod == "ADT-02"))
    assert adt1.adres_tarifi == "Yeni tarif"
    assert adt2.enlem == 38.4


def test_hatali_dosyada_tabloya_bir_sey_yazilmaz(oturum):
    metin = KONTEYNER_CSV + "ADT-03,Adatepe,38.38,doksan,\n"
    with pytest.raises(IceAktarmaHatasi):
        konteynerleri_yukle(oturum, konteyner_csv_oku(metin))
    assert konteyner_sayisi(oturum) == 3
    assert oturum.scalar(select(Mahalle).where(Mahalle.ad == "Adatepe")) is None


def test_hassas_yakin_yeniden_hesaplanir(oturum):
    # Fixture: KNT-001 (38.39, 27.17), KNT-002 (38.391, 27.171), KNT-003 pasif (38.392, 27.172)
    for k in oturum.scalars(select(Konteyner)):
        k.hassas_yakin = True
    oturum.commit()

    # KNT-001'in 100 m güneyi; KNT-002 ≈ 230 m uzakta kalır
    okul = HassasNokta(ad="Okul", tur="okul", enlem=38.39 - 100 * METRE_BASINA_DERECE, boylam=27.17)
    isaretlenen = hassas_yakin_yeniden_hesapla(oturum, [okul])

    assert isaretlenen == 1
    durum = dict(oturum.execute(select(Konteyner.kod, Konteyner.hassas_yakin)).all())
    assert durum == {"KNT-001": True, "KNT-002": False, "KNT-003": False}
