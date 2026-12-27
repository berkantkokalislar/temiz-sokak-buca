"""TSB-31: PATCH /api/olaylar/{id}/toplanamadi"""

from pathlib import Path
from typing import get_args

import pytest
from sqlalchemy import text

from app.schemas import ToplanamamaSebebi
from app.services import foto

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def sahte_foto_baglantisi(monkeypatch):
    monkeypatch.setattr(foto, "imzali_baglanti", lambda yol, sure=300: f"https://ornek/{yol}")


def bildir(istemci):
    yanit = istemci.post(
        "/api/bildirimler",
        data={"konteyner_id": "1"},
        files={"foto": ("f.jpg", b"\xff\xd8\xff", "image/jpeg")},
    )
    assert yanit.status_code == 201, yanit.text
    return yanit.json()


def toplanamadi(istemci, olay_id, baslik, sebep="yol_kapali", **ek):
    return istemci.patch(
        f"/api/olaylar/{olay_id}/toplanamadi", headers=baslik, json={"sebep": sebep, **ek}
    )


def test_sebep_kaydedilir_olay_acik_kalir(istemci, ekip_basligi):
    olay_id = bildir(istemci)["olay_id"]
    yanit = toplanamadi(istemci, olay_id, ekip_basligi, not_metni="  Yol çalışması var ")
    assert yanit.status_code == 200, yanit.text
    govde = yanit.json()
    assert govde["durum"] == "acik"
    assert govde["toplanamama_sebebi"] == "yol_kapali"
    assert govde["toplanamama_notu"] == "Yol çalışması var"

    liste = istemci.get("/api/olaylar", headers=ekip_basligi).json()
    assert [o["id"] for o in liste] == [olay_id]
    detay = istemci.get(f"/api/olaylar/{olay_id}", headers=ekip_basligi).json()
    for satir in (liste[0], detay):
        assert satir["toplanamama_sebebi"] == "yol_kapali"
        assert satir["toplanamama_notu"] == "Yol çalışması var"
        assert satir["toplanamama_zamani"] == govde["toplanamama_zamani"]


def test_kayit_yoksa_alanlar_bos(istemci, ekip_basligi):
    bildir(istemci)
    satir = istemci.get("/api/olaylar", headers=ekip_basligi).json()[0]
    assert satir["toplanamama_sebebi"] is None
    assert satir["toplanamama_zamani"] is None


def test_ikinci_kayit_oncekinin_yerine_gecer(istemci, ekip_basligi):
    olay_id = bildir(istemci)["olay_id"]
    toplanamadi(istemci, olay_id, ekip_basligi, not_metni="ilk")
    toplanamadi(istemci, olay_id, ekip_basligi, sebep="arac_arizasi")
    satir = istemci.get("/api/olaylar", headers=ekip_basligi).json()[0]
    assert satir["toplanamama_sebebi"] == "arac_arizasi"
    assert satir["toplanamama_notu"] is None


def test_toplanamadi_sonrasi_toplanabilir_ve_yeniden_isaretlenemez(istemci, ekip_basligi):
    sonuc = bildir(istemci)
    olay_id = sonuc["olay_id"]
    toplanamadi(istemci, olay_id, ekip_basligi)
    assert istemci.get(f"/api/takip/{sonuc['takip_kodu']}").json()["durum"] == "alindi"
    topla = istemci.patch(f"/api/olaylar/{olay_id}/toplandi", headers=ekip_basligi)
    assert topla.status_code == 200
    yanit = toplanamadi(istemci, olay_id, ekip_basligi)
    assert yanit.status_code == 409
    assert yanit.json()["detail"] == "Olay zaten toplandı"


@pytest.mark.parametrize(
    "govde",
    [
        {},
        {"sebep": "canim_istemedi"},
        {"sebep": "diger"},
        {"sebep": "diger", "not_metni": "   "},
        {"sebep": "yol_kapali", "not_metni": "a" * 201},
    ],
)
def test_gecersiz_govde_422(istemci, ekip_basligi, govde):
    olay_id = bildir(istemci)["olay_id"]
    yanit = istemci.patch(f"/api/olaylar/{olay_id}/toplanamadi", headers=ekip_basligi, json=govde)
    assert yanit.status_code == 422


def test_diger_sebebi_notla_gecerli(istemci, ekip_basligi):
    olay_id = bildir(istemci)["olay_id"]
    yanit = toplanamadi(istemci, olay_id, ekip_basligi, sebep="diger", not_metni="Pazar kurulu")
    assert yanit.status_code == 200


def test_olmayan_olay_404(istemci, ekip_basligi):
    assert toplanamadi(istemci, 999, ekip_basligi).status_code == 404


def test_giris_olmadan_401(istemci, panel_hesaplari):
    olay_id = bildir(istemci)["olay_id"]
    assert toplanamadi(istemci, olay_id, {}).status_code == 401


def test_panel_sebepleri_api_ile_ayni():
    kod = (KOK / "static/js/panel.js").read_text(encoding="utf-8")
    blok = kod.split("const SEBEPLER = {")[1].split("};")[0]
    anahtarlar = [satir.split(":")[0].strip() for satir in blok.strip().splitlines()]
    assert anahtarlar == list(get_args(ToplanamamaSebebi))


def test_gecis_betigi_eski_tabloyu_yeni_semaya_getirir(motor, oturum):
    """002, sütunları olmayan tabloya ekler; ikinci kez çalışınca hata vermez."""
    sorgu = text(
        "select column_name, data_type from information_schema.columns"
        " where table_schema = 'public' and table_name = 'olaylar' order by 1"
    )
    betik = (KOK / "sql/002_toplanamadi.sql").read_text(encoding="utf-8")
    oturum.commit()
    with motor.begin() as b:
        beklenen = b.execute(sorgu).all()
        for ad in ("sebebi", "notu", "zamani"):
            b.execute(text(f"alter table olaylar drop column toplanamama_{ad}"))
    ham = motor.raw_connection()
    try:
        for _ in range(2):
            ham.cursor().execute(betik)
            ham.commit()
    finally:
        ham.close()
    with motor.begin() as b:
        assert b.execute(sorgu).all() == beklenen
