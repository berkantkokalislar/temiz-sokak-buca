"""TSB-6: POST /api/bildirimler ve birleştirme servisi."""

import re
import threading

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Bildirim, Olay
from app.routers.bildirim import foto_kaydedici
from app.services import foto
from app.services.birlestirme import bildirim_kaydet, takip_kodu_uret

FOTO = ("foto.jpg", b"\xff\xd8\xff sahte jpeg", "image/jpeg")


def gonder(istemci, konteyner_id=1, aciklama=None, foto=FOTO):
    veri = {"konteyner_id": str(konteyner_id)}
    if aciklama is not None:
        veri["aciklama"] = aciklama
    return istemci.post("/api/bildirimler", data=veri, files={"foto": foto})


def test_ilk_bildirim_yeni_olay_acar(istemci, oturum):
    yanit = gonder(istemci, aciklama="Konteyner taşmış")
    assert yanit.status_code == 201
    govde = yanit.json()
    assert set(govde) == {"takip_kodu", "olay_id", "olay_bildirim_sayisi"}
    assert re.fullmatch(r"TSB-[A-Z2-9]{5}", govde["takip_kodu"])
    assert govde["olay_bildirim_sayisi"] == 1

    olay = oturum.get(Olay, govde["olay_id"])
    assert olay.durum == "acik" and olay.konteyner_id == 1


def test_ikinci_bildirim_ayni_olaya_eklenir(istemci, ikinci_istemci, oturum):
    ilk = gonder(istemci).json()
    ikinci = gonder(ikinci_istemci).json()
    assert ikinci["olay_id"] == ilk["olay_id"]
    assert ikinci["olay_bildirim_sayisi"] == 2
    assert ikinci["takip_kodu"] != ilk["takip_kodu"]
    assert oturum.scalar(select(func.count()).select_from(Olay)) == 1


def test_farkli_konteynerlerin_olaylari_ayri(istemci):
    a = gonder(istemci, konteyner_id=1).json()
    b = gonder(istemci, konteyner_id=2).json()
    assert a["olay_id"] != b["olay_id"]
    assert b["olay_bildirim_sayisi"] == 1


def test_toplanan_olaydan_sonra_yeni_olay_acilir(istemci, ikinci_istemci, oturum):
    ilk = gonder(istemci).json()
    olay = oturum.get(Olay, ilk["olay_id"])
    olay.durum = "toplandi"
    olay.toplanma_zamani = func.now()
    oturum.commit()

    yeni = gonder(ikinci_istemci).json()
    assert yeni["olay_id"] != ilk["olay_id"]
    assert yeni["olay_bildirim_sayisi"] == 1


def test_olmayan_veya_pasif_konteyner_404(istemci, oturum):
    assert gonder(istemci, konteyner_id=999).status_code == 404
    assert gonder(istemci, konteyner_id=3).status_code == 404  # aktif değil
    assert oturum.scalar(select(func.count()).select_from(Olay)) == 0


def test_foto_zorunlu_ve_bos_olamaz(istemci):
    yok = istemci.post("/api/bildirimler", data={"konteyner_id": "1"})
    assert yok.status_code == 422
    bos = gonder(istemci, foto=("bos.jpg", b"", "image/jpeg"))
    assert bos.status_code == 422


def test_aciklama_500_karakteri_gecemez(istemci):
    assert gonder(istemci, aciklama="a" * 501).status_code == 422


def test_ham_ip_saklanmaz(istemci, oturum):
    gonder(istemci)
    bildirim = oturum.scalars(select(Bildirim)).one()
    assert re.fullmatch(r"[0-9a-f]{64}", bildirim.ip_hash)
    assert "testclient" not in bildirim.ip_hash


def test_bos_aciklama_null_kaydedilir(istemci, oturum):
    gonder(istemci, aciklama="   ")
    assert oturum.scalars(select(Bildirim)).one().aciklama is None


def test_takip_kodu_bicimi():
    for _ in range(200):
        assert re.fullmatch(r"TSB-[A-HJ-NP-Z2-9]{5}", takip_kodu_uret())


def test_takip_kodu_cakisirsa_yenisi_uretilir(oturum, monkeypatch):
    """Rastgele kod nadiren de olsa var olan bir kodla aynı çıkabilir; o zaman yenisi denenir."""
    import app.services.birlestirme as birlestirme

    ilk = bildirim_kaydet(oturum, 1, "f/1.jpg", None, "hash1")
    kodlar = iter([ilk.takip_kodu, "TSB-YENI2"])
    monkeypatch.setattr(birlestirme, "takip_kodu_uret", lambda: next(kodlar))

    ikinci = bildirim_kaydet(oturum, 1, "f/2.jpg", None, "hash2")
    assert ikinci.takip_kodu == "TSB-YENI2"
    assert ikinci.olay_bildirim_sayisi == 2
    assert oturum.scalar(select(func.count()).select_from(Bildirim)) == 2


def test_es_zamanli_bildirimlerde_tek_acik_olay_kalir(motor, oturum):
    """Aynı anda 8 bildirim: hepsi tek olayda toplanmalı, sayı 8 olmalı."""
    adet = 8
    baslangic = threading.Barrier(adet)
    hatalar = []

    def calis(i):
        try:
            with Session(motor) as s:
                baslangic.wait()
                bildirim_kaydet(s, 1, f"f/{i}.jpg", None, f"hash{i}")
        except Exception as e:  # noqa: BLE001
            hatalar.append(e)

    is_parcaciklari = [threading.Thread(target=calis, args=(i,)) for i in range(adet)]
    for t in is_parcaciklari:
        t.start()
    for t in is_parcaciklari:
        t.join()

    assert hatalar == []
    olaylar = oturum.scalars(select(Olay)).all()
    assert len(olaylar) == 1
    assert olaylar[0].bildirim_sayisi == adet
    assert oturum.scalar(select(func.count()).select_from(Bildirim)) == adet


def test_islenemeyen_foto_422_doner(istemci):
    """TSB-30: bozuk ya da çok büyük fotoğraf 500 değil 422 dönmeli."""
    def bozuk_kaydedici(icerik, tur):
        raise foto.FotoIslenemedi("Fotoğraf çözümlenemedi")

    app.dependency_overrides[foto_kaydedici] = lambda: bozuk_kaydedici
    cevap = gonder(istemci)
    assert cevap.status_code == 422
    assert cevap.json()["detail"] == "Fotoğraf açılamadı, başka bir fotoğraf deneyin"
