import os
from collections.abc import Iterator
from functools import lru_cache

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

load_dotenv()


def baglanti_adresi(adres: str) -> str:
    """Supabase 'postgresql://' verir; SQLAlchemy'ye psycopg 3 kullanacağını söyleriz."""
    for onek in ("postgresql://", "postgres://"):
        if adres.startswith(onek):
            return "postgresql+psycopg://" + adres.removeprefix(onek)
    return adres


@lru_cache
def motor() -> Engine:
    """İlk veritabanı isteğinde bağlanır; DATABASE_URL olmadan da /health çalışır."""
    adres = os.environ.get("DATABASE_URL")
    if not adres:
        raise RuntimeError("DATABASE_URL tanımlı değil (.env dosyasına bak)")
    return create_engine(baglanti_adresi(adres), pool_pre_ping=True)


def oturum_al() -> Iterator[Session]:
    """FastAPI bağımlılığı: oturum: Session = Depends(oturum_al)"""
    with Session(motor()) as oturum:
        yield oturum
