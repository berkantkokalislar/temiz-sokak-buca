"""TSB-11: dosya boyutu (413), dosya türü (415) ve spam kuralı (429)."""

from sqlalchemy import func, select

from app.models import Bildirim, Olay
from app.services.kontrol import AZAMI_BOYUT, foto_turu

JPEG = b"\xff\xd8\xff\xe0 sahte jpeg"
PNG = b"\x89PNG\r\n\x1a\n sahte png"


def gonder(istemci, icerik=JPEG, ad="foto.jpg", tur="image/jpeg", konteyner_id=1):
    return istemci.post(
        "/api/bildirimler",
        data={"konteyner_id": str(konteyner_id)},
        files={"foto": (ad, icerik, tur)},
    )


def kayit_sayisi(oturum):
    return oturum.scalar(select(func.count()).select_from(Bildirim))


def test_foto_turu_ilk_baytlardan_anlasilir():
    assert foto_turu(JPEG) == "image/jpeg"
    assert foto_turu(PNG) == "image/png"
    assert foto_turu(b"GIF89a...") is None
    assert foto_turu(b"merhaba") is None


def test_png_kabul_edilir(istemci):
    assert gonder(istemci, PNG, "foto.png", "image/png").status_code == 201


def test_5_mb_tam_sinir_kabul_edilir(istemci):
    icerik = JPEG + b"0" * (AZAMI_BOYUT - len(JPEG))
    assert len(icerik) == AZAMI_BOYUT
    assert gonder(istemci, icerik).status_code == 201


def test_5_mb_ustu_413(istemci, oturum):
    icerik = JPEG + b"0" * (AZAMI_BOYUT - len(JPEG) + 1)
    yanit = gonder(istemci, icerik)
    assert yanit.status_code == 413
    assert yanit.json()["detail"] == "Fotoğraf 5 MB'tan büyük olamaz"
    assert kayit_sayisi(oturum) == 0


def test_gif_415(istemci, oturum):
    yanit = gonder(istemci, b"GIF89a sahte gif", "foto.gif", "image/gif")
    assert yanit.status_code == 415
    assert kayit_sayisi(oturum) == 0


def test_jpg_uzantili_metin_dosyasi_415(istemci):
    """Uzantısı ve türü JPEG gibi görünse de içi metin olan dosya reddedilir."""
    assert gonder(istemci, b"bu bir fotograf degil", "foto.jpg", "image/jpeg").status_code == 415


def test_ayni_ip_ayni_konteyner_1_saat_icinde_429(istemci, oturum):
    assert gonder(istemci).status_code == 201
    yanit = gonder(istemci)
    assert yanit.status_code == 429
    assert yanit.json()["detail"] == "Bu konteyner için son 1 saatte zaten bildirim gönderdiniz"
    assert kayit_sayisi(oturum) == 1
    assert oturum.scalars(select(Olay)).one().bildirim_sayisi == 1


def test_spam_fotografi_depoya_gitmez(istemci, monkeypatch):
    from app.main import app
    from app.routers.bildirim import foto_kaydedici

    kaydedilen = []
    app.dependency_overrides[foto_kaydedici] = lambda: (
        lambda icerik, tur: kaydedilen.append(tur) or "test/foto.jpg"
    )
    gonder(istemci)
    assert gonder(istemci).status_code == 429
    assert kaydedilen == ["image/jpeg"]  # yalnızca ilk fotoğraf kaydedildi


def test_ayni_ip_farkli_konteyner_serbest(istemci):
    assert gonder(istemci, konteyner_id=1).status_code == 201
    assert gonder(istemci, konteyner_id=2).status_code == 201


def test_farkli_ip_ayni_konteyner_serbest(istemci, ikinci_istemci):
    assert gonder(istemci).status_code == 201
    assert gonder(ikinci_istemci).status_code == 201


def test_bir_saat_gecince_tekrar_bildirilebilir(istemci, oturum):
    assert gonder(istemci).status_code == 201
    bildirim = oturum.scalars(select(Bildirim)).one()
    bildirim.olusturma_zamani = func.now() - func.make_interval(
        0, 0, 0, 0, 1, 1
    )  # 1 saat 1 dk önce
    oturum.commit()
    assert gonder(istemci).status_code == 201
