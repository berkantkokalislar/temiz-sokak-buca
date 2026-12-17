"""Veritabanı gerektiren testler için ortak hazırlık.

Testler gerçek bir PostgreSQL'e ihtiyaç duyar (tek_acik_olay kısmi indeksi SQLite'ta yok).
TEST_DATABASE_URL tanımlı değilse bu testler atlanır; CI'da tanımlı olduğu için hep çalışır.
Yerelde: docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:16
         export TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres

DİKKAT: Bu veritabanındaki her şey silinir. Supabase adresini asla buraya yazmayın.
"""

import json
import os
from pathlib import Path

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.db import baglanti_adresi, oturum_al
from app.main import app
from app.models import Konteyner, Mahalle
from app.routers.bildirim import foto_kaydedici
from app.services.guvenlik import PanelKullanicisi, token_uret

SEMA = Path(__file__).resolve().parent.parent / "sql" / "001_sema.sql"
TEST_ADRESI = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def motor():
    if not TEST_ADRESI:
        if os.environ.get("CI"):
            pytest.fail("CI'da TEST_DATABASE_URL tanımlı olmalı")
        pytest.skip("TEST_DATABASE_URL tanımlı değil; veritabanı testleri atlandı")
    if "supabase" in TEST_ADRESI:
        pytest.fail("Testler veritabanını siler; Supabase adresi kullanılamaz")

    motor = create_engine(baglanti_adresi(TEST_ADRESI))
    with motor.begin() as baglanti:
        baglanti.execute(text("drop schema if exists public cascade; create schema public;"))
    ham = motor.raw_connection()
    try:
        ham.cursor().execute(SEMA.read_text(encoding="utf-8"))
        ham.commit()
    finally:
        ham.close()
    yield motor
    motor.dispose()


@pytest.fixture
def oturum(motor):
    """Her test temiz tablolarla başlar: 1 mahalle, 2 aktif + 1 pasif konteyner."""
    with motor.begin() as baglanti:
        baglanti.execute(
            text("truncate bildirimler, olaylar, konteynerler, mahalleler restart identity cascade")
        )
    with Session(motor) as s:
        mahalle = Mahalle(ad="Kuruçeşme")
        s.add(mahalle)
        s.flush()
        s.add_all(
            [
                Konteyner(kod="KNT-001", mahalle_id=mahalle.id, enlem=38.39, boylam=27.17),
                Konteyner(kod="KNT-002", mahalle_id=mahalle.id, enlem=38.391, boylam=27.171),
                Konteyner(
                    kod="KNT-003", mahalle_id=mahalle.id, enlem=38.392, boylam=27.172, aktif=False
                ),
            ]
        )
        s.commit()
        yield s


@pytest.fixture
def istemci(motor, oturum, monkeypatch):
    monkeypatch.setenv("IP_TUZU", "test-tuzu")

    def test_oturumu():
        with Session(motor) as s:
            yield s

    app.dependency_overrides[oturum_al] = test_oturumu
    app.dependency_overrides[foto_kaydedici] = lambda: lambda icerik, tur: "test/foto.jpg"
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def ikinci_istemci(istemci):
    """Başka bir IP'den gelen istemci (TSB-11 spam kuralı aynı IP'yi 1 saat engelliyor)."""
    return TestClient(app, client=("10.0.0.2", 50000))


# --- TSB-12: panel hesapları (veritabanı gerektirmez) ---

TEST_SIFRESI = "test-sifre-123"
TEST_YONETICI = "yonetici@test.com"
TEST_EKIP = "ekip@test.com"


@pytest.fixture
def panel_hesaplari(monkeypatch):
    """1 yönetici + 1 ekip hesabı; ikisinin şifresi de TEST_SIFRESI."""
    sifre_hash = bcrypt.hashpw(TEST_SIFRESI.encode(), bcrypt.gensalt(rounds=4)).decode()
    monkeypatch.setenv(
        "PANEL_KULLANICILARI",
        json.dumps(
            [
                {"eposta": TEST_YONETICI, "sifre_hash": sifre_hash, "rol": "yonetici"},
                {"eposta": TEST_EKIP, "sifre_hash": sifre_hash, "rol": "ekip"},
            ]
        ),
    )
    monkeypatch.setenv("JWT_SECRET", "test-jwt-anahtari-en-az-32-karakter-uzunlukta")
    return sifre_hash


def _baslik(eposta: str, rol: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_uret(PanelKullanicisi(eposta, '', rol))}"}


@pytest.fixture
def yonetici_basligi(panel_hesaplari) -> dict[str, str]:
    """Yönetici olarak istek: istemci.get(..., headers=yonetici_basligi)"""
    return _baslik(TEST_YONETICI, "yonetici")


@pytest.fixture
def ekip_basligi(panel_hesaplari) -> dict[str, str]:
    """Ekip olarak istek: istemci.get(..., headers=ekip_basligi)"""
    return _baslik(TEST_EKIP, "ekip")
