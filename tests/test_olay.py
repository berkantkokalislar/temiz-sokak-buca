"""TSB-14: GET /api/olaylar (skora göre sıralı) ve GET /api/olaylar/{id}."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Konteyner, Olay
from app.services import foto

OZET_ALANLARI = {
    "id",
    "konteyner_id",
    "konteyner_kod",
    "adres_tarifi",
    "enlem",
    "boylam",
    "bildirim_sayisi",
    "acilis_zamani",
    "bekleme_saati",
    "hassas_yakin",
    "skor",
    "toplanamama_sebebi",
    "toplanamama_notu",
    "toplanamama_zamani",
}


@pytest.fixture(autouse=True)
def sahte_foto_baglantisi(monkeypatch):
    """Testler Supabase'e gitmesin: imzalı bağlantı yerine tahmin edilebilir bir adres."""
    monkeypatch.setattr(foto, "imzali_baglanti", lambda yol, sure=300: f"https://ornek/{yol}")


def bildir(istemci, konteyner_id=1, aciklama=None):
    veri = {"konteyner_id": str(konteyner_id)}
    if aciklama:
        veri["aciklama"] = aciklama
    yanit = istemci.post(
        "/api/bildirimler", data=veri, files={"foto": ("f.jpg", b"\xff\xd8\xff", "image/jpeg")}
    )
    assert yanit.status_code == 201, yanit.text
    return yanit.json()


def ac_gecmise_al(oturum, olay_id, **sure):
    olay = oturum.get(Olay, olay_id)
    olay.acilis_zamani = datetime.now(UTC) - timedelta(**sure)
    oturum.commit()


def liste(istemci, baslik):
    yanit = istemci.get("/api/olaylar", headers=baslik)
    assert yanit.status_code == 200, yanit.text
    return yanit.json()


def test_giris_olmadan_401(istemci):
    assert istemci.get("/api/olaylar").status_code == 401
    assert istemci.get("/api/olaylar/1").status_code == 401


def test_acik_olay_yoksa_bos_liste(istemci, ekip_basligi):
    assert liste(istemci, ekip_basligi) == []


def test_yonetici_de_gorebilir(istemci, yonetici_basligi):
    assert istemci.get("/api/olaylar", headers=yonetici_basligi).status_code == 200


def test_alanlar_sozlesmeyle_ayni(istemci, ekip_basligi):
    bildir(istemci)
    satir = liste(istemci, ekip_basligi)[0]
    assert set(satir) == OZET_ALANLARI
    assert satir["konteyner_kod"] == "KNT-001"
    assert satir["bildirim_sayisi"] == 1
    assert satir["bekleme_saati"] == 0
    assert satir["skor"] == 10


def test_cok_bildirimli_olay_ustte(istemci, ikinci_istemci, ekip_basligi):
    bildir(istemci, konteyner_id=2)
    bildir(istemci, konteyner_id=1)
    bildir(ikinci_istemci, konteyner_id=1)
    sirali = liste(istemci, ekip_basligi)
    assert [s["konteyner_kod"] for s in sirali] == ["KNT-001", "KNT-002"]
    assert [s["skor"] for s in sirali] == [20, 10]


def test_hassas_nokta_ve_bekleme_skora_eklenir(istemci, oturum, ekip_basligi):
    sonuc = bildir(istemci, konteyner_id=2)
    oturum.get(Konteyner, 2).hassas_yakin = True
    oturum.commit()
    ac_gecmise_al(oturum, sonuc["olay_id"], hours=8, minutes=10)

    satir = liste(istemci, ekip_basligi)[0]
    assert satir["hassas_yakin"] is True
    assert satir["bekleme_saati"] == 8
    assert satir["skor"] == 10 + 8 + 20


def test_esit_skorda_once_acilan_ustte(istemci, oturum, ekip_basligi):
    a = bildir(istemci, konteyner_id=1)
    b = bildir(istemci, konteyner_id=2)
    ac_gecmise_al(oturum, a["olay_id"], minutes=10)
    ac_gecmise_al(oturum, b["olay_id"], minutes=40)  # ikisi de 0 saat, skor eşit

    sirali = liste(istemci, ekip_basligi)
    assert [s["skor"] for s in sirali] == [10, 10]
    assert [s["konteyner_kod"] for s in sirali] == ["KNT-002", "KNT-001"]


def test_toplanan_olay_listede_yok(istemci, oturum, ekip_basligi):
    sonuc = bildir(istemci)
    olay = oturum.get(Olay, sonuc["olay_id"])
    olay.durum = "toplandi"
    olay.toplanma_zamani = datetime.now(UTC)
    oturum.commit()
    assert liste(istemci, ekip_basligi) == []


def test_yalnizca_acik_durumu_istenebilir(istemci, ekip_basligi):
    assert istemci.get("/api/olaylar?durum=toplandi", headers=ekip_basligi).status_code == 422


def test_detay_bildirimler_ve_foto_baglantilari(istemci, ikinci_istemci, ekip_basligi):
    ilk = bildir(istemci, aciklama="Taşmış")
    bildir(ikinci_istemci, aciklama="Hâlâ dolu")

    yanit = istemci.get(f"/api/olaylar/{ilk['olay_id']}", headers=ekip_basligi)
    assert yanit.status_code == 200
    detay = yanit.json()
    assert set(detay) == OZET_ALANLARI | {"durum", "toplanma_zamani", "bildirimler"}
    assert detay["durum"] == "acik"
    assert detay["toplanma_zamani"] is None
    assert detay["bildirim_sayisi"] == 2
    assert [b["aciklama"] for b in detay["bildirimler"]] == ["Taşmış", "Hâlâ dolu"]
    assert all(b["foto_url"] == "https://ornek/test/foto.jpg" for b in detay["bildirimler"])


def test_toplanmis_olayda_bekleme_toplanma_aninda_durur(istemci, oturum, ekip_basligi):
    sonuc = bildir(istemci)
    olay = oturum.get(Olay, sonuc["olay_id"])
    olay.acilis_zamani = datetime.now(UTC) - timedelta(hours=10)
    olay.durum = "toplandi"
    olay.toplanma_zamani = datetime.now(UTC) - timedelta(hours=7)
    oturum.commit()

    detay = istemci.get(f"/api/olaylar/{sonuc['olay_id']}", headers=ekip_basligi).json()
    assert detay["durum"] == "toplandi"
    assert detay["bekleme_saati"] == 3


def test_foto_baglantisi_alinamazsa_detay_yine_acilir(istemci, ekip_basligi, monkeypatch):
    def hata(yol, sure=300):
        raise httpx.ConnectError("Supabase'e ulaşılamadı")

    monkeypatch.setattr(foto, "imzali_baglanti", hata)
    sonuc = bildir(istemci)
    yanit = istemci.get(f"/api/olaylar/{sonuc['olay_id']}", headers=ekip_basligi)
    assert yanit.status_code == 200
    assert yanit.json()["bildirimler"][0]["foto_url"] is None


def test_olmayan_olay_404(istemci, ekip_basligi):
    yanit = istemci.get("/api/olaylar/999", headers=ekip_basligi)
    assert yanit.status_code == 404
    assert yanit.json()["detail"] == "Olay bulunamadı"


def test_swaggerda_kilitli_gorunur():
    yollar = TestClient(app).get("/openapi.json").json()["paths"]
    assert "security" in yollar["/api/olaylar"]["get"]
