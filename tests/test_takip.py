"""TSB-7: GET /api/takip/{takip_kodu}"""

from sqlalchemy import func

from app.models import Olay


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
    }
