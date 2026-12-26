"""TSB-32: GET /api/rota ve durak sıralaması."""

import random
from datetime import UTC, datetime
from itertools import permutations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Konteyner, Olay
from app.schemas import OlayOzeti, RotaBaslangici, RotaYaniti
from app.services.ice_aktar import haversine_metre
from app.services.rota import AZAMI_DURAK, BASLANGIC, durak_sirasi, yol_uzunlugu


def nokta(no, enlem, boylam, skor=10):
    return OlayOzeti(
        id=no,
        konteyner_id=no,
        konteyner_kod=f"T-{no}",
        adres_tarifi=None,
        enlem=enlem,
        boylam=boylam,
        bildirim_sayisi=1,
        acilis_zamani=datetime.now(UTC),
        bekleme_saati=0,
        hassas_yakin=False,
        skor=skor,
        # TSB-31 birleşince gelecek isteğe bağlı alanlar; şemada yoksa yok sayılır
        toplanamama_sebebi=None,
        toplanamama_notu=None,
        toplanamama_zamani=None,
    )


# --- Sıralama (veritabanı gerektirmez) ---


def test_bos_ve_tek_durak():
    assert durak_sirasi([]) == []
    tek = nokta(1, 38.38, 27.16)
    assert durak_sirasi([tek]) == [tek]


def test_garajdan_baslar_skor_sirayi_belirlemez():
    """Garaj güneyde: skoru en düşük olsa da önce garaja en yakın olana gidilir."""
    garaj = RotaBaslangici(ad="Test garajı", enlem=38.379, boylam=27.16)
    a, uzak, orta, yakin = (
        nokta(1, 38.380, 27.16, skor=20),
        nokta(2, 38.386, 27.16, skor=90),
        nokta(3, 38.384, 27.16, skor=40),
        nokta(4, 38.382, 27.16, skor=30),
    )
    assert [d.id for d in durak_sirasi([uzak, orta, yakin, a], garaj)] == [1, 4, 3, 2]


@pytest.mark.parametrize("tohum", range(15))
def test_rastgele_noktalarda_en_kisa_yolu_bulur(tohum):
    """Sonuç, bütün sıralar tek tek denenerek bulunan en kısa yolla aynı; durak kaybolmaz."""
    rastgele = random.Random(tohum)
    olaylar = [
        nokta(i, 38.38 + rastgele.random() / 100, 27.16 + rastgele.random() / 100) for i in range(7)
    ]
    rota = durak_sirasi(olaylar)
    assert sorted(d.id for d in rota) == list(range(7))
    en_kisa = min(yol_uzunlugu(list(p)) for p in permutations(olaylar))
    assert yol_uzunlugu(rota) == pytest.approx(en_kisa)


# --- Uç nokta ---


def konteyner_ve_olay(oturum, sayi):
    """KNT-101… adlı konteynerler; n. olayın n bildirimi var (skoru n × 10)."""
    for n in range(1, sayi + 1):
        k = Konteyner(kod=f"KNT-{100 + n}", mahalle_id=1, enlem=38.38 + n / 1000, boylam=27.16)
        oturum.add(k)
        oturum.flush()
        oturum.add(Olay(konteyner_id=k.id, bildirim_sayisi=n))
    oturum.commit()


def test_giris_olmadan_401(istemci):
    assert istemci.get("/api/rota").status_code == 401


def test_acik_olay_yoksa_bos_rota(istemci, ekip_basligi):
    yanit = istemci.get("/api/rota", headers=ekip_basligi)
    assert yanit.status_code == 200
    govde = yanit.json()
    assert govde["duraklar"] == []
    assert govde["toplam_mesafe_m"] == 0
    assert govde["acik_olay_sayisi"] == 0


def test_rota_sirasi_ve_mesafeler(istemci, oturum, yonetici_basligi):
    konteyner_ve_olay(oturum, 4)
    govde = istemci.get("/api/rota", headers=yonetici_basligi).json()
    assert [d["konteyner_kod"] for d in govde["duraklar"]] == [
        "KNT-104",
        "KNT-103",
        "KNT-102",
        "KNT-101",
    ]
    assert [d["sira"] for d in govde["duraklar"]] == [1, 2, 3, 4]
    garajdan = haversine_metre(BASLANGIC.enlem, BASLANGIC.boylam, 38.384, 27.16)
    assert govde["baslangic"] == BASLANGIC.model_dump()
    assert [d["onceki_mesafe_m"] for d in govde["duraklar"]] == [round(garajdan), 111, 111, 111]
    assert govde["toplam_mesafe_m"] == pytest.approx(garajdan + 334, abs=1)
    assert govde["acik_olay_sayisi"] == 4


def test_yalnizca_en_acil_olaylar_alinir(istemci, oturum, ekip_basligi):
    konteyner_ve_olay(oturum, 4)
    govde = istemci.get("/api/rota?azami_durak=2", headers=ekip_basligi).json()
    assert {d["konteyner_kod"] for d in govde["duraklar"]} == {"KNT-104", "KNT-103"}
    assert govde["acik_olay_sayisi"] == 4


def test_en_fazla_on_durak(istemci, oturum, ekip_basligi):
    konteyner_ve_olay(oturum, 12)
    govde = istemci.get("/api/rota", headers=ekip_basligi).json()
    assert len(govde["duraklar"]) == AZAMI_DURAK
    assert govde["acik_olay_sayisi"] == 12


def test_toplanan_olay_rotadan_cikar(istemci, oturum, ekip_basligi):
    konteyner_ve_olay(oturum, 2)
    ilk = istemci.get("/api/rota", headers=ekip_basligi).json()["duraklar"][0]
    istemci.patch(f"/api/olaylar/{ilk['olay_id']}/toplandi", headers=ekip_basligi)
    kalan = istemci.get("/api/rota", headers=ekip_basligi).json()["duraklar"]
    assert [d["konteyner_kod"] for d in kalan] == ["KNT-101"]


@pytest.mark.parametrize("deger", ["0", "11", "abc"])
def test_gecersiz_durak_sayisi_422(istemci, ekip_basligi, deger):
    yanit = istemci.get(f"/api/rota?azami_durak={deger}", headers=ekip_basligi)
    assert yanit.status_code == 422


# --- Sayfa ---


def test_panel_rota_dosyalarini_yukluyor():
    sayfa = TestClient(app)
    html = sayfa.get("/panel.html").text
    assert 'id="rota-buton"' in html
    assert html.index("/js/panel.js") < html.index("/js/rota.js")
    assert sayfa.get("/css/rota.css").status_code == 200
    assert "/api/rota" in sayfa.get("/js/rota.js").text
    RotaYaniti.model_validate(sayfa.get("/mock/rota.json").json())
