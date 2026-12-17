"""TSB-15: PATCH /api/olaylar/{id}/toplandi"""

import threading

from app.models import Olay


def bildir(istemci, konteyner_id=1):
    yanit = istemci.post(
        "/api/bildirimler",
        data={"konteyner_id": str(konteyner_id)},
        files={"foto": ("f.jpg", b"\xff\xd8\xff", "image/jpeg")},
    )
    assert yanit.status_code == 201, yanit.text
    return yanit.json()


def topla(istemci, olay_id, baslik):
    return istemci.patch(f"/api/olaylar/{olay_id}/toplandi", headers=baslik)


def test_toplandi_olayi_kapatir(istemci, oturum, ekip_basligi):
    sonuc = bildir(istemci)
    yanit = topla(istemci, sonuc["olay_id"], ekip_basligi)
    assert yanit.status_code == 200
    govde = yanit.json()
    assert set(govde) == {"id", "durum", "toplanma_zamani"}
    assert govde["id"] == sonuc["olay_id"]
    assert govde["durum"] == "toplandi"
    assert govde["toplanma_zamani"]

    oturum.expire_all()
    olay = oturum.get(Olay, sonuc["olay_id"])
    assert olay.durum == "toplandi"
    assert olay.toplanma_zamani is not None


def test_yonetici_de_toplayabilir(istemci, yonetici_basligi):
    sonuc = bildir(istemci)
    assert topla(istemci, sonuc["olay_id"], yonetici_basligi).status_code == 200


def test_vatandas_takip_sayfasi_toplandi_gorur(istemci, ekip_basligi):
    sonuc = bildir(istemci)
    topla(istemci, sonuc["olay_id"], ekip_basligi)
    takip = istemci.get(f"/api/takip/{sonuc['takip_kodu']}").json()
    assert takip["durum"] == "toplandi"
    assert takip["toplanma_zamani"] is not None


def test_toplanan_olay_panel_listesinden_kalkar(istemci, ekip_basligi):
    a = bildir(istemci, konteyner_id=1)
    bildir(istemci, konteyner_id=2)
    topla(istemci, a["olay_id"], ekip_basligi)
    liste = istemci.get("/api/olaylar", headers=ekip_basligi).json()
    assert [s["konteyner_kod"] for s in liste] == ["KNT-002"]


def test_ikinci_kez_toplandi_409(istemci, ekip_basligi):
    sonuc = bildir(istemci)
    topla(istemci, sonuc["olay_id"], ekip_basligi)
    yanit = topla(istemci, sonuc["olay_id"], ekip_basligi)
    assert yanit.status_code == 409
    assert yanit.json()["detail"] == "Olay zaten toplandı"


def test_olmayan_olay_404(istemci, ekip_basligi):
    yanit = topla(istemci, 999, ekip_basligi)
    assert yanit.status_code == 404
    assert yanit.json()["detail"] == "Olay bulunamadı"


def test_giris_olmadan_401(istemci, panel_hesaplari):
    sonuc = bildir(istemci)
    assert istemci.patch(f"/api/olaylar/{sonuc['olay_id']}/toplandi").status_code == 401


def test_toplandiktan_sonra_yeni_bildirim_yeni_olay_acar(istemci, ikinci_istemci, ekip_basligi):
    ilk = bildir(istemci)
    topla(istemci, ilk["olay_id"], ekip_basligi)
    yeni = bildir(ikinci_istemci)  # aynı IP 1 saat bildiremez; başka IP
    assert yeni["olay_id"] != ilk["olay_id"]
    assert yeni["olay_bildirim_sayisi"] == 1


def test_ayni_anda_iki_toplandi_yalnizca_biri_basarili(istemci, ekip_basligi):
    sonuc = bildir(istemci)
    adet = 2
    baslangic = threading.Barrier(adet)
    kodlar = []
    kilit = threading.Lock()

    def calis():
        baslangic.wait()
        kod = topla(istemci, sonuc["olay_id"], ekip_basligi).status_code
        with kilit:
            kodlar.append(kod)

    is_parcaciklari = [threading.Thread(target=calis) for _ in range(adet)]
    for t in is_parcaciklari:
        t.start()
    for t in is_parcaciklari:
        t.join()

    assert sorted(kodlar) == [200, 409]
