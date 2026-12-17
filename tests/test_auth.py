"""TSB-12: belediye paneli girişi ve rol kontrolü. Veritabanı gerektirmez."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.main import app
from app.routers.auth import rol_gerekli
from app.services.guvenlik import PanelKullanicisi, token_uret
from tests.conftest import TEST_EKIP, TEST_SIFRESI, TEST_YONETICI

istemci = TestClient(app)

# rol_gerekli'yi denemek için yalnızca yöneticinin girebildiği küçük bir uygulama
deneme = FastAPI()


@deneme.get("/yonetici-isi")
def yonetici_isi(
    kullanici: Annotated[PanelKullanicisi, Depends(rol_gerekli("yonetici"))],
) -> dict[str, str]:
    return {"eposta": kullanici.eposta}


deneme_istemci = TestClient(deneme)


def giris(eposta: str, sifre: str):
    return istemci.post("/api/auth/giris", json={"eposta": eposta, "sifre": sifre})


def test_dogru_giris_token_ve_rol_doner(panel_hesaplari):
    yanit = giris(TEST_YONETICI, TEST_SIFRESI)
    assert yanit.status_code == 200
    assert yanit.json()["rol"] == "yonetici"
    assert yanit.json()["token"]


def test_eposta_buyuk_harf_ve_bosluk_fark_etmez(panel_hesaplari):
    yanit = giris("  EKIP@Test.com ", TEST_SIFRESI)
    assert yanit.status_code == 200
    assert yanit.json()["rol"] == "ekip"


def test_yanlis_sifre_401(panel_hesaplari):
    yanit = giris(TEST_EKIP, "yanlis")
    assert yanit.status_code == 401
    assert yanit.json()["detail"] == "E-posta veya şifre hatalı"


def test_olmayan_hesap_ayni_mesajla_401(panel_hesaplari):
    yanit = giris("kimse@test.com", TEST_SIFRESI)
    assert yanit.status_code == 401
    assert yanit.json()["detail"] == "E-posta veya şifre hatalı"


def test_hesap_listesi_yoksa_uygulama_cokmez(monkeypatch):
    monkeypatch.delenv("PANEL_KULLANICILARI", raising=False)
    assert giris(TEST_EKIP, TEST_SIFRESI).status_code == 401
    assert istemci.get("/health").status_code == 200


def test_hesap_listesi_bozuksa_uygulama_cokmez(monkeypatch):
    monkeypatch.setenv("PANEL_KULLANICILARI", "[{bozuk json")
    assert giris(TEST_EKIP, TEST_SIFRESI).status_code == 401


def test_giris_tokeni_ile_ben(panel_hesaplari):
    token = giris(TEST_EKIP, TEST_SIFRESI).json()["token"]
    yanit = istemci.get("/api/auth/ben", headers={"Authorization": f"Bearer {token}"})
    assert yanit.status_code == 200
    assert yanit.json() == {"eposta": TEST_EKIP, "rol": "ekip"}


def test_token_yoksa_401(panel_hesaplari):
    yanit = istemci.get("/api/auth/ben")
    assert yanit.status_code == 401
    assert yanit.headers["www-authenticate"] == "Bearer"


def test_bozuk_token_401(panel_hesaplari):
    yanit = istemci.get("/api/auth/ben", headers={"Authorization": "Bearer abc.def.ghi"})
    assert yanit.status_code == 401


def test_suresi_dolmus_token_401(panel_hesaplari):
    dokuz_saat_once = datetime.now(UTC) - timedelta(hours=9)
    eski = token_uret(PanelKullanicisi(TEST_EKIP, "", "ekip"), simdi=dokuz_saat_once)
    yanit = istemci.get("/api/auth/ben", headers={"Authorization": f"Bearer {eski}"})
    assert yanit.status_code == 401
    assert yanit.json()["detail"] == "Oturum geçersiz ya da süresi dolmuş"


def test_baska_anahtarla_imzali_token_401(panel_hesaplari):
    sahte = jwt.encode(
        {"sub": TEST_YONETICI, "rol": "yonetici", "exp": datetime.now(UTC) + timedelta(hours=1)},
        "baska-bir-anahtar-en-az-32-karakter-uzunlukta",
        algorithm="HS256",
    )
    yanit = istemci.get("/api/auth/ben", headers={"Authorization": f"Bearer {sahte}"})
    assert yanit.status_code == 401


def test_hesap_silinirse_token_gecersiz(panel_hesaplari, ekip_basligi, monkeypatch):
    monkeypatch.setenv("PANEL_KULLANICILARI", "[]")
    assert istemci.get("/api/auth/ben", headers=ekip_basligi).status_code == 401


def test_yonetici_isine_yonetici_girebilir(yonetici_basligi):
    yanit = deneme_istemci.get("/yonetici-isi", headers=yonetici_basligi)
    assert yanit.status_code == 200
    assert yanit.json() == {"eposta": TEST_YONETICI}


def test_yonetici_isine_ekip_403(ekip_basligi):
    yanit = deneme_istemci.get("/yonetici-isi", headers=ekip_basligi)
    assert yanit.status_code == 403
    assert yanit.json()["detail"] == "Bu işlem için yetkiniz yok"


def test_yonetici_isine_tokensiz_401(panel_hesaplari):
    assert deneme_istemci.get("/yonetici-isi").status_code == 401


def test_swaggerda_authorize_dugmesi_var():
    semalar = istemci.get("/openapi.json").json()["components"]["securitySchemes"]
    assert any(s["type"] == "http" and s["scheme"] == "bearer" for s in semalar.values())
