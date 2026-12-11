"""TSB-4: GET /api/mahalleler, /api/konteynerler, /api/konteynerler/{id}"""

from app.models import Konteyner, Mahalle

ALANLAR = {"id", "kod", "mahalle_id", "enlem", "boylam", "adres_tarifi", "acik_olay"}


def bildir(istemci, konteyner_id):
    return istemci.post(
        "/api/bildirimler",
        data={"konteyner_id": str(konteyner_id)},
        files={"foto": ("f.jpg", b"\xff\xd8\xff", "image/jpeg")},
    )


def test_mahalleler_listelenir(istemci, oturum):
    oturum.add(Mahalle(ad="Adatepe"))
    oturum.commit()
    yanit = istemci.get("/api/mahalleler")
    assert yanit.status_code == 200
    assert [m["ad"] for m in yanit.json()] == ["Adatepe", "Kuruçeşme"]
    assert set(yanit.json()[0]) == {"id", "ad"}


def test_yalnizca_aktif_konteynerler_gelir(istemci):
    govde = istemci.get("/api/konteynerler").json()
    assert [k["kod"] for k in govde] == ["KNT-001", "KNT-002"]  # KNT-003 pasif
    assert set(govde[0]) == ALANLAR  # Ayşe'nin mock verisiyle aynı alanlar


def test_mahalle_filtresi(istemci, oturum):
    adatepe = Mahalle(ad="Adatepe")
    oturum.add(adatepe)
    oturum.flush()
    oturum.add(Konteyner(kod="ADT-01", mahalle_id=adatepe.id, enlem=38.38, boylam=27.17))
    oturum.commit()

    sadece_adatepe = istemci.get(f"/api/konteynerler?mahalle_id={adatepe.id}").json()
    assert [k["kod"] for k in sadece_adatepe] == ["ADT-01"]
    assert len(istemci.get("/api/konteynerler").json()) == 3
    assert istemci.get("/api/konteynerler?mahalle_id=999").json() == []


def test_bildirimden_sonra_acik_olay_true(istemci):
    assert all(k["acik_olay"] is False for k in istemci.get("/api/konteynerler").json())
    assert bildir(istemci, 1).status_code == 201
    durumlar = {k["kod"]: k["acik_olay"] for k in istemci.get("/api/konteynerler").json()}
    assert durumlar == {"KNT-001": True, "KNT-002": False}
    assert istemci.get("/api/konteynerler/1").json()["acik_olay"] is True


def test_konteyner_detayi(istemci):
    govde = istemci.get("/api/konteynerler/2").json()
    assert govde["kod"] == "KNT-002"
    assert set(govde) == ALANLAR


def test_olmayan_ve_pasif_konteyner_404(istemci):
    assert istemci.get("/api/konteynerler/999").status_code == 404
    assert istemci.get("/api/konteynerler/3").status_code == 404
