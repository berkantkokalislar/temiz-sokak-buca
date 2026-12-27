"""TSB-7: GET /api/takip/{takip_kodu}"""

from typing import get_args

import pytest
from sqlalchemy import func

from app.models import Olay
from app.schemas import ToplanamamaSebebi
from app.services.takip import SEBEP_METINLERI


def bildir(istemci):
    return istemci.post(
        "/api/bildirimler",
        data={"konteyner_id": "1"},
        files={"foto": ("f.jpg", b"\xff\xd8\xff", "image/jpeg")},
    ).json()


def test_yeni_bildirim_alindi_gorunur(istemci):
    kod = bildir(istemci)["takip_kodu"]
    yanit = istemci.get(f"/api/takip/{kod}")
    assert yanit.status_code == 200
    govde = yanit.json()
    assert govde["durum"] == "alindi"
    assert govde["durum_metni"] == "Alındı"
    assert govde["konteyner_kodu"] == "KNT-001"
    assert govde["mahalle"] == "Kuruçeşme"
    assert govde["toplanma_zamani"] is None


def test_toplanan_olay_toplandi_ve_zamani_gorunur(istemci, oturum):
    sonuc = bildir(istemci)
    olay = oturum.get(Olay, sonuc["olay_id"])
    olay.durum = "toplandi"
    olay.toplanma_zamani = func.now()
    oturum.commit()

    govde = istemci.get(f"/api/takip/{sonuc['takip_kodu']}").json()
    assert govde["durum"] == "toplandi"
    assert govde["durum_metni"] == "Toplandı"
    assert govde["toplanma_zamani"] is not None


def test_ayni_olaydaki_tum_kodlar_ayni_durumu_gorur(istemci, ikinci_istemci, oturum):
    a = bildir(istemci)
    b = bildir(ikinci_istemci)
    olay = oturum.get(Olay, a["olay_id"])
    olay.durum = "toplandi"
    olay.toplanma_zamani = func.now()
    oturum.commit()
    for kod in (a["takip_kodu"], b["takip_kodu"]):
        assert istemci.get(f"/api/takip/{kod}").json()["durum"] == "toplandi"


def test_kucuk_harf_ve_bosluk_kabul_edilir(istemci):
    kod = bildir(istemci)["takip_kodu"]
    assert istemci.get(f"/api/takip/%20{kod.lower()}%20").status_code == 200


def test_gecersiz_kod_404(istemci):
    yanit = istemci.get("/api/takip/TSB-YOKYO")
    assert yanit.status_code == 404
    assert yanit.json()["detail"] == "Bu takip koduyla bir bildirim bulunamadı"


def test_ic_bilgiler_yanitta_yok(istemci):
    kod = bildir(istemci)["takip_kodu"]
    govde = istemci.get(f"/api/takip/{kod}").json()
    assert set(govde) == {
        "takip_kodu",
        "durum",
        "durum_metni",
        "konteyner_kodu",
        "mahalle",
        "bildirim_zamani",
        "toplanma_zamani",
        "toplanamama_metni",
        "toplanamama_zamani",
    }


# --- Toplanamadı: vatandaş sebebi görür ---


def toplanamadi(istemci, olay_id, baslik, **govde):
    yanit = istemci.patch(f"/api/olaylar/{olay_id}/toplanamadi", headers=baslik, json=govde)
    assert yanit.status_code == 200, yanit.text


def test_toplanamadi_yoksa_sebep_bos(istemci):
    govde = istemci.get(f"/api/takip/{bildir(istemci)['takip_kodu']}").json()
    assert govde["toplanamama_metni"] is None
    assert govde["toplanamama_zamani"] is None


@pytest.mark.parametrize("sebep", [s for s in get_args(ToplanamamaSebebi) if s != "diger"])
def test_vatandas_sebebi_gorur_ekip_notunu_gormez(istemci, ekip_basligi, sebep):
    sonuc = bildir(istemci)
    toplanamadi(istemci, sonuc["olay_id"], ekip_basligi, sebep=sebep, not_metni="35 ABC 123")
    yanit = istemci.get(f"/api/takip/{sonuc['takip_kodu']}")
    govde = yanit.json()
    assert govde["durum"] == "alindi"
    assert govde["toplanamama_metni"] == SEBEP_METINLERI[sebep]
    assert govde["toplanamama_zamani"] is not None
    assert "35 ABC 123" not in yanit.text


def test_diger_sebepte_yazilan_aciklama_gorunur(istemci, ekip_basligi):
    sonuc = bildir(istemci)
    toplanamadi(istemci, sonuc["olay_id"], ekip_basligi, sebep="diger", not_metni="Pazar kurulu")
    govde = istemci.get(f"/api/takip/{sonuc['takip_kodu']}").json()
    assert govde["toplanamama_metni"] == "Pazar kurulu"


def test_sonradan_toplaninca_ikisi_de_gorunur(istemci, ekip_basligi):
    sonuc = bildir(istemci)
    toplanamadi(istemci, sonuc["olay_id"], ekip_basligi, sebep="yol_kapali")
    istemci.patch(f"/api/olaylar/{sonuc['olay_id']}/toplandi", headers=ekip_basligi)
    govde = istemci.get(f"/api/takip/{sonuc['takip_kodu']}").json()
    assert govde["durum"] == "toplandi"
    assert govde["toplanamama_metni"] == "Yol kapalı"
