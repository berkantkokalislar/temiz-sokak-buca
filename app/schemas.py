from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class BildirimYaniti(BaseModel):
    """POST /api/bildirimler yanıtı."""

    takip_kodu: str
    olay_id: int
    olay_bildirim_sayisi: int


class TakipYaniti(BaseModel):
    """GET /api/takip/{takip_kodu} yanıtı. ip_hash, foto yolu gibi iç bilgiler bilerek yok."""

    takip_kodu: str
    durum: Literal["alindi", "toplandi"]
    durum_metni: str
    konteyner_kodu: str
    mahalle: str
    bildirim_zamani: datetime
    toplanma_zamani: datetime | None
    # Ekip gidip toplayamadıysa vatandaşa gösterilen sebep; yoksa ikisi de null
    toplanamama_metni: str | None
    toplanamama_zamani: datetime | None


class MahalleYaniti(BaseModel):
    """GET /api/mahalleler satırı."""

    id: int
    ad: str


class KonteynerYaniti(BaseModel):
    """GET /api/konteynerler satırı. Ayşe'nin static/mock/konteynerler.json'u ile aynı alanlar."""

    id: int
    kod: str
    mahalle_id: int
    enlem: float
    boylam: float
    adres_tarifi: str | None
    acik_olay: bool


# --- TSB-12: belediye paneli girişi ---


class GirisIstegi(BaseModel):
    """POST /api/auth/giris gövdesi."""

    eposta: str = Field(min_length=3, max_length=254, examples=["ekip1@temizsokak.com"])
    sifre: str = Field(min_length=1, max_length=200)


class GirisYaniti(BaseModel):
    """Giriş başarılıysa: panel isteklerinde Authorization: Bearer <token> olarak gönderilir."""

    token: str
    rol: Literal["ekip", "yonetici"]


class KullaniciYaniti(BaseModel):
    """GET /api/auth/ben: token'ın sahibi."""

    eposta: str
    rol: Literal["ekip", "yonetici"]


# --- TSB-14: belediye paneli olay listesi ve detayı ---


class OlayOzeti(BaseModel):
    """GET /api/olaylar satırı. Ayşe'nin static/mock/olaylar.json'u ile aynı alanlar."""

    id: int
    konteyner_id: int
    konteyner_kod: str
    adres_tarifi: str | None
    enlem: float
    boylam: float
    bildirim_sayisi: int
    acilis_zamani: datetime
    bekleme_saati: int
    hassas_yakin: bool
    skor: int
    # TSB-31: ekip gidip toplayamadıysa son kayıt; yoksa üçü de null
    toplanamama_sebebi: str | None
    toplanamama_notu: str | None
    toplanamama_zamani: datetime | None


class BildirimOzeti(BaseModel):
    """Olay detayındaki bildirim. foto_url 5 dk geçerli; alınamazsa null."""

    foto_url: str | None
    aciklama: str | None
    olusturma_zamani: datetime


class OlayDetayi(OlayOzeti):
    """GET /api/olaylar/{id}. Toplanmış olayda bekleme ve skor toplanma anına göre hesaplanır."""

    durum: Literal["acik", "toplandi"]
    toplanma_zamani: datetime | None
    bildirimler: list[BildirimOzeti]


# --- TSB-15: Toplandı ---


class ToplandiYaniti(BaseModel):
    """PATCH /api/olaylar/{id}/toplandi yanıtı."""

    id: int
    durum: Literal["toplandi"]
    toplanma_zamani: datetime


# --- TSB-16 ---
class SeffaflikSatiri(BaseModel):
    """GET /api/seffaflik satırı. Ayşe'nin şeffaflık sayfası bu alanları kullanıyor."""

    mahalle: str
    toplanan_olay: int
    ort_saat: float


# --- TSB-32: önerilen toplama rotası ---


class RotaBaslangici(BaseModel):
    """Araçların çıktığı yer; durak sayılmaz."""

    ad: str
    enlem: float
    boylam: float


class RotaDuragi(BaseModel):
    """Rotadaki bir durak. onceki_mesafe_m kuş uçuşudur; ilk durakta garajdan ölçülür."""

    sira: int
    olay_id: int
    konteyner_kod: str
    adres_tarifi: str | None
    enlem: float
    boylam: float
    skor: int
    onceki_mesafe_m: int


class RotaYaniti(BaseModel):
    """GET /api/rota yanıtı. acik_olay_sayisi durak sayısından büyükse kalanlar rotada değil."""

    baslangic: RotaBaslangici
    duraklar: list[RotaDuragi]
    toplam_mesafe_m: int
    acik_olay_sayisi: int


# --- TSB-17: yönetici içe aktarma ---


class KonteynerAktarmaYaniti(BaseModel):
    """POST /api/admin/konteynerler/ice-aktar"""

    eklenen: int
    guncellenen: int


class HassasAktarmaYaniti(BaseModel):
    """POST /api/admin/hassas-noktalar/ice-aktar"""

    hassas_isaretlenen: int


# --- TSB-31: Toplanamadı ---

ToplanamamaSebebi = Literal[
    "yol_kapali", "arac_engeli", "arac_arizasi", "konteyner_hasarli", "hava_kosullari", "diger"
]


class ToplanamadiIstegi(BaseModel):
    """PATCH /api/olaylar/{id}/toplanamadi gövdesi. Sebep "diger" ise not zorunlu."""

    sebep: ToplanamamaSebebi
    not_metni: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def notu_denetle(self) -> "ToplanamadiIstegi":
        self.not_metni = (self.not_metni or "").strip() or None
        if self.sebep == "diger" and self.not_metni is None:
            raise ValueError("Sebep diğer ise kısa bir not yazılmalı")
        return self


class ToplanamadiYaniti(BaseModel):
    """PATCH /api/olaylar/{id}/toplanamadi yanıtı. Olay açık kalır."""

    id: int
    durum: Literal["acik"]
    toplanamama_sebebi: ToplanamamaSebebi
    toplanamama_notu: str | None
    toplanamama_zamani: datetime
