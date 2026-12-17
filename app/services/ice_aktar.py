"""TSB-17: konteyner ve hassas nokta içe aktarma.

- Konteynerler: CSV (kod,mahalle,enlem,boylam,adres_tarifi) ya da GeoJSON (Point'li
  FeatureCollection; properties: kod, mahalle, adres_tarifi). Koda göre upsert: kod varsa
  güncellenir, yoksa eklenir. Mahalle tabloda yoksa oluşturulur.
- Hassas noktalar: CSV (ad,tur,enlem,boylam; tur: okul, saglik, pazar). Noktalar tabloya
  yazılmaz; tüm konteynerlerin hassas_yakin alanı bu listeye göre yeniden hesaplanır
  (150 m içinde nokta varsa true, yoksa false).

Hatalı bir satırda IceAktarmaHatasi("3. satır: enlem sayı değil") atılır ve hiçbir şey
yazılmaz: önce bütün dosya doğrulanır, yazma tek transaction'da yapılır.
Satır numarası dosyadaki satırdır (başlık 1. satır).
"""

import csv
import io
import json
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Konteyner, Mahalle

DUNYA_YARICAPI_M = 6_371_000
HASSAS_MESAFE_M = 150
HASSAS_TURLER = {"okul", "saglik", "pazar"}
KONTEYNER_ALANLARI = ["kod", "mahalle", "enlem", "boylam", "adres_tarifi"]
HASSAS_ALANLARI = ["ad", "tur", "enlem", "boylam"]


class IceAktarmaHatasi(ValueError):
    """Dosyada kullanıcıya gösterilecek bir hata var; hiçbir şey yazılmadı."""


@dataclass(frozen=True)
class KonteynerSatiri:
    kod: str
    mahalle: str
    enlem: float
    boylam: float
    adres_tarifi: str | None


@dataclass(frozen=True)
class HassasNokta:
    ad: str
    tur: str
    enlem: float
    boylam: float


@dataclass(frozen=True)
class KonteynerSonucu:
    eklenen: int
    guncellenen: int


def haversine_metre(enlem1: float, boylam1: float, enlem2: float, boylam2: float) -> float:
    """İki nokta arasındaki kuş uçuşu mesafe (metre)."""
    e1, b1, e2, b2 = map(radians, (enlem1, boylam1, enlem2, boylam2))
    a = sin((e2 - e1) / 2) ** 2 + cos(e1) * cos(e2) * sin((b2 - b1) / 2) ** 2
    return 2 * DUNYA_YARICAPI_M * asin(sqrt(a))


def hassas_yakin_mi(enlem: float, boylam: float, noktalar: list[HassasNokta]) -> bool:
    return any(
        haversine_metre(enlem, boylam, n.enlem, n.boylam) <= HASSAS_MESAFE_M for n in noktalar
    )


# --- Okuma ve doğrulama -------------------------------------------------------------------


def _metin(deger: object) -> str:
    return "" if deger is None else str(deger).strip()


def _zorunlu(yer: str, alan: str, deger: object) -> str:
    metin = _metin(deger)
    if not metin:
        raise IceAktarmaHatasi(f"{yer}: {alan} boş")
    return metin


def _koordinat(yer: str, alan: str, deger: object) -> float:
    try:
        sayi = float(_metin(deger).replace(",", "."))
    except ValueError:
        raise IceAktarmaHatasi(f"{yer}: {alan} sayı değil") from None
    sinir = 90 if alan == "enlem" else 180
    if not -sinir <= sayi <= sinir:
        raise IceAktarmaHatasi(f"{yer}: {alan} -{sinir} ile {sinir} arasında olmalı")
    return sayi


def _csv_satirlari(metin: str, beklenen: list[str]):
    okuyucu = csv.DictReader(io.StringIO(metin.lstrip("\ufeff")))
    basliklar = [_metin(b) for b in (okuyucu.fieldnames or [])]
    eksik = [b for b in beklenen if b not in basliklar]
    if eksik:
        raise IceAktarmaHatasi(f"1. satır: eksik başlık: {', '.join(eksik)}")
    okuyucu.fieldnames = basliklar
    for satir in okuyucu:
        if not any(_metin(v) for v in satir.values()):
            continue  # boş satırları atla
        yield f"{okuyucu.line_num}. satır", satir


def _kod_tekrari_yok(satirlar: list[tuple[str, KonteynerSatiri]]) -> list[KonteynerSatiri]:
    gorulen: dict[str, str] = {}
    for yer, satir in satirlar:
        if satir.kod in gorulen:
            raise IceAktarmaHatasi(f"{yer}: {satir.kod} kodu {gorulen[satir.kod]} ile aynı")
        gorulen[satir.kod] = yer
    return [satir for _, satir in satirlar]


def konteyner_csv_oku(metin: str) -> list[KonteynerSatiri]:
    satirlar = []
    for yer, s in _csv_satirlari(metin, KONTEYNER_ALANLARI):
        satirlar.append(
            (
                yer,
                KonteynerSatiri(
                    kod=_zorunlu(yer, "kod", s["kod"]),
                    mahalle=_zorunlu(yer, "mahalle", s["mahalle"]),
                    enlem=_koordinat(yer, "enlem", s["enlem"]),
                    boylam=_koordinat(yer, "boylam", s["boylam"]),
                    adres_tarifi=_metin(s["adres_tarifi"]) or None,
                ),
            )
        )
    return _kod_tekrari_yok(satirlar)


def konteyner_geojson_oku(metin: str) -> list[KonteynerSatiri]:
    try:
        veri = json.loads(metin.lstrip("\ufeff"))
    except json.JSONDecodeError:
        raise IceAktarmaHatasi("Dosya geçerli bir GeoJSON değil") from None
    if not isinstance(veri, dict) or veri.get("type") != "FeatureCollection":
        raise IceAktarmaHatasi("GeoJSON bir FeatureCollection olmalı")
    ogeler = veri.get("features")
    if not isinstance(ogeler, list):
        raise IceAktarmaHatasi("GeoJSON'da features listesi yok")

    satirlar = []
    for sira, oge in enumerate(ogeler, start=1):
        yer = f"{sira}. kayıt"
        geometri = (oge or {}).get("geometry") or {}
        koordinatlar = geometri.get("coordinates")
        if geometri.get("type") != "Point" or not isinstance(koordinatlar, list):
            raise IceAktarmaHatasi(f"{yer}: geometri Point olmalı")
        if len(koordinatlar) < 2:
            raise IceAktarmaHatasi(f"{yer}: koordinat eksik")
        ozellikler = oge.get("properties") or {}
        # GeoJSON'da sıra [boylam, enlem]
        satirlar.append(
            (
                yer,
                KonteynerSatiri(
                    kod=_zorunlu(yer, "kod", ozellikler.get("kod")),
                    mahalle=_zorunlu(yer, "mahalle", ozellikler.get("mahalle")),
                    enlem=_koordinat(yer, "enlem", koordinatlar[1]),
                    boylam=_koordinat(yer, "boylam", koordinatlar[0]),
                    adres_tarifi=_metin(ozellikler.get("adres_tarifi")) or None,
                ),
            )
        )
    return _kod_tekrari_yok(satirlar)


def hassas_csv_oku(metin: str) -> list[HassasNokta]:
    noktalar = []
    for yer, s in _csv_satirlari(metin, HASSAS_ALANLARI):
        tur = _zorunlu(yer, "tur", s["tur"]).lower()
        if tur not in HASSAS_TURLER:
            raise IceAktarmaHatasi(f"{yer}: tur okul, saglik ya da pazar olmalı")
        noktalar.append(
            HassasNokta(
                ad=_zorunlu(yer, "ad", s["ad"]),
                tur=tur,
                enlem=_koordinat(yer, "enlem", s["enlem"]),
                boylam=_koordinat(yer, "boylam", s["boylam"]),
            )
        )
    return noktalar


# --- Veritabanına yazma -------------------------------------------------------------------


def konteynerleri_yukle(oturum: Session, satirlar: list[KonteynerSatiri]) -> KonteynerSonucu:
    """Koda göre upsert. Tek transaction: hata olursa hiçbir şey yazılmaz.

    hassas_yakin yeni konteynerde false başlar, var olanda korunur; doğru değer için
    hassas noktalar yeniden yüklenir.
    """
    if not satirlar:
        return KonteynerSonucu(eklenen=0, guncellenen=0)
    try:
        mahalle_adlari = {s.mahalle for s in satirlar}
        oturum.execute(
            insert(Mahalle)
            .values([{"ad": ad} for ad in sorted(mahalle_adlari)])
            .on_conflict_do_nothing(index_elements=["ad"])
        )
        mahalle_idleri = dict(
            oturum.execute(
                select(Mahalle.ad, Mahalle.id).where(Mahalle.ad.in_(mahalle_adlari))
            ).all()
        )
        kodlar = [s.kod for s in satirlar]
        var_olan = set(oturum.scalars(select(Konteyner.kod).where(Konteyner.kod.in_(kodlar))))

        ifade = insert(Konteyner).values(
            [
                {
                    "kod": s.kod,
                    "mahalle_id": mahalle_idleri[s.mahalle],
                    "enlem": s.enlem,
                    "boylam": s.boylam,
                    "adres_tarifi": s.adres_tarifi,
                }
                for s in satirlar
            ]
        )
        ifade = ifade.on_conflict_do_update(
            index_elements=["kod"],
            set_={k: ifade.excluded[k] for k in ("mahalle_id", "enlem", "boylam", "adres_tarifi")},
        )
        oturum.execute(ifade)
        oturum.commit()
    except Exception:
        oturum.rollback()
        raise
    guncellenen = len(var_olan)
    return KonteynerSonucu(eklenen=len(satirlar) - guncellenen, guncellenen=guncellenen)


def hassas_yakin_yeniden_hesapla(oturum: Session, noktalar: list[HassasNokta]) -> int:
    """Tüm konteynerlerin hassas_yakin alanını günceller; true olanların sayısını döndürür."""
    try:
        konteynerler = oturum.scalars(select(Konteyner)).all()
        isaretlenen = 0
        for konteyner in konteynerler:
            konteyner.hassas_yakin = hassas_yakin_mi(konteyner.enlem, konteyner.boylam, noktalar)
            isaretlenen += konteyner.hassas_yakin
        oturum.commit()
    except Exception:
        oturum.rollback()
        raise
    return isaretlenen
