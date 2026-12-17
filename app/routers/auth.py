"""TSB-12: belediye paneli girişi ve rol kontrolü.

Başka router'larda kullanım:
    from app.routers.auth import rol_gerekli

    @router.get("/olaylar", dependencies=[Depends(rol_gerekli("ekip", "yonetici"))])
    ya da kullanıcıyı almak için:
    def olaylar(kullanici: Annotated[PanelKullanicisi, Depends(rol_gerekli("ekip", "yonetici"))]):
"""

from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.schemas import GirisIstegi, GirisYaniti, KullaniciYaniti
from app.services.guvenlik import (
    PanelKullanicisi,
    kullanici_dogrula,
    panel_kullanicilari,
    token_coz,
    token_uret,
)

router = APIRouter(prefix="/api", tags=["belediye girişi"])

# auto_error=False: başlık yoksa FastAPI'nin 403'ü yerine kendi 401 mesajımızı döneriz.
# /docs'taki "Authorize" düğmesi bu tanım sayesinde çıkar.
_bearer = HTTPBearer(auto_error=False, description="POST /api/auth/giris ile alınan token")

GIRIS_GEREKLI = {"WWW-Authenticate": "Bearer"}


@router.post("/auth/giris", response_model=GirisYaniti)
def giris(istek: GirisIstegi) -> GirisYaniti:
    """Belediye ekibi ve yönetici girişi. Dönen token 8 saat geçerlidir."""
    kullanici = kullanici_dogrula(istek.eposta, istek.sifre)
    if kullanici is None:
        raise HTTPException(401, "E-posta veya şifre hatalı")
    return GirisYaniti(token=token_uret(kullanici), rol=kullanici.rol)


def rol_gerekli(*roller: str) -> Callable[..., PanelKullanicisi]:
    """Bağımlılık üretir: token yok/geçersiz/süresi dolmuş → 401, rol yetmiyor → 403."""

    def kontrol(
        kimlik: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    ) -> PanelKullanicisi:
        if kimlik is None:
            raise HTTPException(401, "Giriş yapmanız gerekiyor", headers=GIRIS_GEREKLI)
        try:
            yuk = token_coz(kimlik.credentials)
        except jwt.InvalidTokenError:
            raise HTTPException(
                401, "Oturum geçersiz ya da süresi dolmuş", headers=GIRIS_GEREKLI
            ) from None
        # Rol token'dan değil, güncel hesap listesinden okunur: hesap silinirse token da geçersiz.
        kullanici = panel_kullanicilari().get(yuk["sub"])
        if kullanici is None:
            raise HTTPException(401, "Oturum geçersiz ya da süresi dolmuş", headers=GIRIS_GEREKLI)
        if kullanici.rol not in roller:
            raise HTTPException(403, "Bu işlem için yetkiniz yok")
        return kullanici

    return kontrol


@router.get("/auth/ben", response_model=KullaniciYaniti)
def ben(
    kullanici: Annotated[PanelKullanicisi, Depends(rol_gerekli("ekip", "yonetici"))],
) -> KullaniciYaniti:
    """Token kimin? Panel sayfası açılışta oturumun hâlâ geçerli olduğunu bununla anlayabilir."""
    return KullaniciYaniti(eposta=kullanici.eposta, rol=kullanici.rol)
