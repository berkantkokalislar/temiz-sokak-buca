"""Fotoğraf servisi testleri. Veritabanı ya da gerçek Supabase gerektirmez."""

import io

import httpx
import pytest
from PIL import Image

from app.services import foto

GPS_IFD = 0x8825


def _gps_etiketli_jpeg(genislik: int = 2000, yukseklik: int = 1000) -> bytes:
    """Konum bilgisi (GPS) ve üretici etiketi olan bir JPEG üretir."""
    resim = Image.new("RGB", (genislik, yukseklik), (200, 30, 30))
    exif = Image.Exif()
    exif[0x010F] = "TestKamera"
    exif[GPS_IFD] = {
        1: "N",
        2: (38.0, 23.0, 0.0),
        3: "E",
        4: (27.0, 10.0, 0.0),
    }
    cikti = io.BytesIO()
    resim.save(cikti, "JPEG", exif=exif)
    return cikti.getvalue()


def _ac(bayt: bytes) -> Image.Image:
    return Image.open(io.BytesIO(bayt))


def test_gps_ve_exif_etiketleri_silinir():
    girdi = _gps_etiketli_jpeg()
    # Test geçerli: girdide gerçekten konum bilgisi var.
    assert _ac(girdi).getexif().get_ifd(GPS_IFD), "test girdisinde GPS yok"

    cikti = foto._temizle_ve_kucult(girdi, "image/jpeg")

    sonuc = _ac(cikti)
    assert sonuc.getexif().get_ifd(GPS_IFD) == {}
    assert 0x010F not in sonuc.getexif()
    assert "exif" not in sonuc.info
    assert b"TestKamera" not in cikti
    assert b"Exif\x00\x00" not in cikti


def test_uzun_kenar_1280_pikselle_sinirlanir():
    cikti = foto._temizle_ve_kucult(_gps_etiketli_jpeg(2000, 1000), "image/jpeg")
    assert _ac(cikti).size == (1280, 640)


def test_kucuk_fotograf_buyutulmez():
    cikti = foto._temizle_ve_kucult(_gps_etiketli_jpeg(400, 300), "image/jpeg")
    assert _ac(cikti).size == (400, 300)


def test_png_bicimi_korunur():
    resim = Image.new("RGBA", (1600, 800), (0, 128, 0, 255))
    kaynak = io.BytesIO()
    resim.save(kaynak, "PNG")

    cikti = foto._temizle_ve_kucult(kaynak.getvalue(), "image/png")

    sonuc = _ac(cikti)
    assert sonuc.format == "PNG"
    assert sonuc.size == (1280, 640)


def test_bozuk_dosya_fotograf_hatasi_firlatir():
    with pytest.raises(foto.FotoIslenemedi):
        foto._temizle_ve_kucult(b"\xff\xd8\xff bozuk veri", "image/jpeg")


def test_foto_kaydet_islenmis_dosyayi_yukler_ve_yol_dondurur(monkeypatch):
    yuklenenler = []

    def sahte_yukle(yol, icerik, icerik_turu):
        yuklenenler.append((yol, icerik, icerik_turu))

    monkeypatch.setattr(foto, "_yukle", sahte_yukle)

    yol = foto.foto_kaydet(_gps_etiketli_jpeg(), "image/jpeg")

    assert yol.endswith(".jpg")
    assert "/" not in yol
    ((yuklenen_yol, yuklenen_icerik, yuklenen_tur),) = yuklenenler
    assert yuklenen_yol == yol
    assert yuklenen_tur == "image/jpeg"
    assert b"TestKamera" not in yuklenen_icerik
    assert _ac(yuklenen_icerik).getexif().get_ifd(GPS_IFD) == {}


def test_yukleme_dogru_adrese_ve_yetkiyle_yapilir(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://ornek.supabase.co/")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "gizli-anahtar")
    istekler = []

    def yonlendir(istek: httpx.Request) -> httpx.Response:
        istekler.append(istek)
        return httpx.Response(200, json={"Key": "fotograflar/x.jpg"})

    monkeypatch.setattr(
        foto, "_istemci", lambda: httpx.Client(transport=httpx.MockTransport(yonlendir))
    )

    foto._yukle("abc.jpg", b"veri", "image/jpeg")

    (istek,) = istekler
    assert str(istek.url) == "https://ornek.supabase.co/storage/v1/object/fotograflar/abc.jpg"
    assert istek.headers["Authorization"] == "Bearer gizli-anahtar"
    assert istek.headers["Content-Type"] == "image/jpeg"
    assert istek.content == b"veri"


def test_imzali_baglanti_suresi_ve_adresi_dogru(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://ornek.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "gizli-anahtar")
    istekler = []

    def yonlendir(istek: httpx.Request) -> httpx.Response:
        istekler.append(istek)
        return httpx.Response(200, json={"signedURL": "/object/sign/fotograflar/abc.jpg?token=t"})

    monkeypatch.setattr(
        foto, "_istemci", lambda: httpx.Client(transport=httpx.MockTransport(yonlendir))
    )

    baglanti = foto.imzali_baglanti("abc.jpg")

    (istek,) = istekler
    assert str(istek.url) == "https://ornek.supabase.co/storage/v1/object/sign/fotograflar/abc.jpg"
    assert istek.read() == b'{"expiresIn":300}'
    assert (
        baglanti == "https://ornek.supabase.co/storage/v1/object/sign/fotograflar/abc.jpg?token=t"
    )


def test_cok_buyuk_fotograf_reddedilir(monkeypatch):
    """TSB-30: piksel sınırının 2 katını aşan görüntü FotoIslenemedi'ye dönüşür."""
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)
    cikti = io.BytesIO()
    Image.new("RGB", (100, 100), (10, 20, 30)).save(cikti, "PNG")
    with pytest.raises(foto.FotoIslenemedi):
        foto._temizle_ve_kucult(cikti.getvalue(), "image/png")
