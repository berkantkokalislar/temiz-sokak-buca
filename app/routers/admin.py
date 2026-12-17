"""TSB-17: yönetici içe aktarma uç noktaları. Yalnızca yönetici rolü."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db import oturum_al
from app.routers.auth import rol_gerekli
from app.schemas import HassasAktarmaYaniti, KonteynerAktarmaYaniti
from app.services.ice_aktar import (
    IceAktarmaHatasi,
    hassas_csv_oku,
    hassas_yakin_yeniden_hesapla,
    konteyner_csv_oku,
    konteyner_geojson_oku,
    konteynerleri_yukle,
)

router = APIRouter(
    prefix="/api/admin",
    tags=["yönetici"],
    dependencies=[Depends(rol_gerekli("yonetici"))],
)

AZAMI_DOSYA = 2 * 1024 * 1024  # 2 MB; binlerce konteyner için bile yeter


def _metin(dosya: UploadFile) -> str:
    icerik = dosya.file.read(AZAMI_DOSYA + 1)
    if not icerik:
        raise HTTPException(400, "Dosya boş")
    if len(icerik) > AZAMI_DOSYA:
        raise HTTPException(413, "Dosya 2 MB'tan büyük olamaz")
    try:
        return icerik.decode("utf-8-sig")  # Excel'in eklediği BOM'u da temizler
    except UnicodeDecodeError:
        raise HTTPException(400, "Dosya UTF-8 metin olmalı") from None


def _uzanti(dosya: UploadFile) -> str:
    return (dosya.filename or "").rsplit(".", 1)[-1].lower()


@router.post("/konteynerler/ice-aktar", response_model=KonteynerAktarmaYaniti)
def konteyner_ice_aktar(
    dosya: UploadFile, oturum: Annotated[Session, Depends(oturum_al)]
) -> KonteynerAktarmaYaniti:
    """CSV (kod,mahalle,enlem,boylam,adres_tarifi) ya da GeoJSON. Aynı kod güncellenir."""
    uzanti = _uzanti(dosya)
    if uzanti not in {"csv", "geojson", "json"}:
        raise HTTPException(400, "Yalnızca .csv, .geojson ya da .json dosyası yüklenebilir")
    metin = _metin(dosya)
    try:
        satirlar = konteyner_csv_oku(metin) if uzanti == "csv" else konteyner_geojson_oku(metin)
        sonuc = konteynerleri_yukle(oturum, satirlar)
    except IceAktarmaHatasi as hata:
        raise HTTPException(400, str(hata)) from None
    return KonteynerAktarmaYaniti(eklenen=sonuc.eklenen, guncellenen=sonuc.guncellenen)


@router.post("/hassas-noktalar/ice-aktar", response_model=HassasAktarmaYaniti)
def hassas_ice_aktar(
    dosya: UploadFile, oturum: Annotated[Session, Depends(oturum_al)]
) -> HassasAktarmaYaniti:
    """CSV (ad,tur,enlem,boylam). Tüm konteynerlerin hassas_yakin alanı yeniden hesaplanır."""
    if _uzanti(dosya) != "csv":
        raise HTTPException(400, "Yalnızca .csv dosyası yüklenebilir")
    metin = _metin(dosya)
    try:
        isaretlenen = hassas_yakin_yeniden_hesapla(oturum, hassas_csv_oku(metin))
    except IceAktarmaHatasi as hata:
        raise HTTPException(400, str(hata)) from None
    return HassasAktarmaYaniti(hassas_isaretlenen=isaretlenen)
