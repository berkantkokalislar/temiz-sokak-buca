"""TSB-18: uçtan uca akış. Bildirim → birleştirme → panel listesi → Toplandı → takip → şeffaflık.

Fotoğraf yüklemesi conftest'teki foto_kaydedici override'ı ile sahte; detayda imzalı bağlantı
Supabase'e gitmesin diye taklit ediliyor.
"""

from fastapi.testclient import TestClient

from app.main import app
from app.services import foto

FOTO = ("foto.jpg", b"\xff\xd8\xff sahte jpeg", "image/jpeg")


def bildir(istemci, konteyner_id=1):
    cevap = istemci.post(
        "/api/bildirimler", data={"konteyner_id": str(konteyner_id)}, files={"foto": FOTO}
    )
    assert cevap.status_code == 201, cevap.text
    return cevap.json()


def test_bildirimden_toplandiya_akis(istemci, ikinci_istemci, ekip_basligi, monkeypatch):
    monkeypatch.setattr(foto, "imzali_baglanti", lambda yol, sure=300: "https://ornek/" + yol)

    # 1. Vatandaş bildirim atar, takip kodu alır
    ilk = bildir(istemci)
    takip_kodu = ilk["takip_kodu"]
    olay_id = ilk["olay_id"]
    assert ilk["olay_bildirim_sayisi"] == 1

    # 2. Başka IP'den aynı konteynere bildirim → aynı olay, 2 bildirim
    ikinci = bildir(ikinci_istemci)
    assert ikinci["olay_id"] == olay_id
    assert ikinci["olay_bildirim_sayisi"] == 2

    # 3. Ekip listesinde olay var, skor = 2 × 10 (bekleme 0, hassas değil)
    liste = istemci.get("/api/olaylar?durum=acik", headers=ekip_basligi)
    assert liste.status_code == 200
    [satir] = [o for o in liste.json() if o["id"] == olay_id]
    assert satir["bildirim_sayisi"] == 2
    assert satir["hassas_yakin"] is False
    assert satir["skor"] == 20

    detay = istemci.get(f"/api/olaylar/{olay_id}", headers=ekip_basligi)
    assert detay.status_code == 200
    assert [b["foto_url"] for b in detay.json()["bildirimler"]] == [
        "https://ornek/test/foto.jpg"
    ] * 2

    # 4. Ekip Toplandı işaretler
    toplandi = istemci.patch(f"/api/olaylar/{olay_id}/toplandi", headers=ekip_basligi)
    assert toplandi.status_code == 200
    assert toplandi.json()["durum"] == "toplandi"

    # 5. Vatandaşın takip sayfası Toplandı gösterir
    takip = istemci.get(f"/api/takip/{takip_kodu}").json()
    assert takip["durum"] == "toplandi"
    assert takip["toplanma_zamani"] is not None

    # Toplanan olay açık listeden düşer
    acik = istemci.get("/api/olaylar?durum=acik", headers=ekip_basligi).json()
    assert olay_id not in [o["id"] for o in acik]

    # 6. İkinci kez Toplandı → 409
    tekrar = istemci.patch(f"/api/olaylar/{olay_id}/toplandi", headers=ekip_basligi)
    assert tekrar.status_code == 409

    # 7. Üçüncü IP'den aynı konteynere yeni bildirim → yeni olay
    ucuncu_istemci = TestClient(app, client=("10.0.0.3", 50000))
    yeni = bildir(ucuncu_istemci)
    assert yeni["olay_id"] != olay_id
    assert yeni["olay_bildirim_sayisi"] == 1

    # 8. Şeffaflık panosunda toplanan 1 olay
    seffaflik = istemci.get("/api/seffaflik")
    assert seffaflik.status_code == 200
    [mahalle] = seffaflik.json()
    assert mahalle["mahalle"] == "Kuruçeşme"
    assert mahalle["toplanan_olay"] == 1
