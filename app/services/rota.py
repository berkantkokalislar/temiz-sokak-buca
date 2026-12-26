"""TSB-32: ekip için basit toplama rotası.

1. Nereden? Araçların durduğu varsayılan yerden: BASLANGIC (ESHOT Adatepe Garajı).
2. Hangi konteynerler? Öncelik Skoru en yüksek açık olaylar (en fazla AZAMI_DURAK).
3. Hangi sırayla? Garajdan çıkıp hepsine uğrayan en kısa yol; son durakta biter, garaja dönmez.
   Dinamik programlama (Held-Karp): "şu durakları gezip şurada bitirmenin en kısa yolu" küçük
   kümelerden büyüğe hesaplanır, aynı hesap iki kez yapılmaz. 10 durakta sonuç kesin en kısadır.

Mesafeler kuş uçuşudur (haversine). Hiçbir şey saklanmaz; rota istendiğinde hesaplanır.
"""

from itertools import combinations

from sqlalchemy.orm import Session

from app.schemas import OlayOzeti, RotaBaslangici, RotaDuragi, RotaYaniti
from app.services.ice_aktar import haversine_metre
from app.services.olay import acik_olaylar

AZAMI_DURAK = 10

# Varsayım: çöp araçları buradan çıkıyor. Gerçek garaj belli olunca yalnızca burası değişir.
BASLANGIC = RotaBaslangici(ad="ESHOT Adatepe Garajı", enlem=38.385287, boylam=27.186341)

Nokta = RotaBaslangici | OlayOzeti


def _mesafe(a: Nokta, b: Nokta) -> float:
    return haversine_metre(a.enlem, a.boylam, b.enlem, b.boylam)


def yol_uzunlugu(duraklar: list[OlayOzeti], baslangic: RotaBaslangici = BASLANGIC) -> float:
    noktalar = [baslangic, *duraklar]
    return sum(_mesafe(a, b) for a, b in zip(noktalar, noktalar[1:], strict=False))


def durak_sirasi(
    olaylar: list[OlayOzeti], baslangic: RotaBaslangici = BASLANGIC
) -> list[OlayOzeti]:
    """Başlangıçtan çıkıp bütün olaylara uğrayan en kısa sıra."""
    if not olaylar:
        return []
    n = len(olaylar)
    m = [[_mesafe(a, b) for b in olaylar] for a in olaylar]

    # en_iyi[(gezilenler, son)] = (yol uzunluğu, sıra)
    en_iyi = {(frozenset([i]), i): (_mesafe(baslangic, olaylar[i]), (i,)) for i in range(n)}
    for boyut in range(2, n + 1):
        for kume in map(frozenset, combinations(range(n), boyut)):
            for son in kume:
                onceki = kume - {son}
                en_iyi[(kume, son)] = min(
                    (en_iyi[(onceki, k)][0] + m[k][son], (*en_iyi[(onceki, k)][1], son))
                    for k in onceki
                )
    hepsi = frozenset(range(n))
    _, sira = min(en_iyi[(hepsi, son)] for son in hepsi)
    return [olaylar[i] for i in sira]


def rota_oner(oturum: Session, azami_durak: int = AZAMI_DURAK) -> RotaYaniti:
    olaylar = acik_olaylar(oturum)
    rota = durak_sirasi(olaylar[:azami_durak])
    duraklar = [
        RotaDuragi(
            sira=i + 1,
            olay_id=o.id,
            konteyner_kod=o.konteyner_kod,
            adres_tarifi=o.adres_tarifi,
            enlem=o.enlem,
            boylam=o.boylam,
            skor=o.skor,
            onceki_mesafe_m=round(_mesafe(rota[i - 1] if i else BASLANGIC, o)),
        )
        for i, o in enumerate(rota)
    ]
    return RotaYaniti(
        baslangic=BASLANGIC,
        duraklar=duraklar,
        toplam_mesafe_m=round(yol_uzunlugu(rota)),
        acik_olay_sayisi=len(olaylar),
    )
