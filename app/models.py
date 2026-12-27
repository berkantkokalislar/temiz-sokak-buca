"""sql/001_sema.sql ile birebir aynı tablolar. Birini değiştirirsen ötekini de değiştir."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Identity, Index, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Mahalle(Base):
    __tablename__ = "mahalleler"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    ad: Mapped[str] = mapped_column(unique=True)


class Konteyner(Base):
    __tablename__ = "konteynerler"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    kod: Mapped[str] = mapped_column(unique=True)
    mahalle_id: Mapped[int] = mapped_column(ForeignKey("mahalleler.id"))
    enlem: Mapped[float]
    boylam: Mapped[float]
    adres_tarifi: Mapped[str | None]
    hassas_yakin: Mapped[bool] = mapped_column(server_default=text("false"))
    aktif: Mapped[bool] = mapped_column(server_default=text("true"))


class Olay(Base):
    __tablename__ = "olaylar"
    __table_args__ = (
        # Bir konteynerin aynı anda yalnızca bir açık olayı olabilir
        Index(
            "tek_acik_olay",
            "konteyner_id",
            unique=True,
            postgresql_where=text("durum = 'acik'"),
        ),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    konteyner_id: Mapped[int] = mapped_column(ForeignKey("konteynerler.id"))
    durum: Mapped[str] = mapped_column(server_default="acik")
    bildirim_sayisi: Mapped[int] = mapped_column(server_default=text("1"))
    acilis_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    toplanma_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # TSB-31: ekibin son "Toplanamadı" kaydı; olay açık kalır
    toplanamama_sebebi: Mapped[str | None]
    toplanamama_notu: Mapped[str | None]
    toplanamama_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Bildirim(Base):
    __tablename__ = "bildirimler"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    olay_id: Mapped[int] = mapped_column(ForeignKey("olaylar.id"))
    konteyner_id: Mapped[int] = mapped_column(ForeignKey("konteynerler.id"))
    foto_yolu: Mapped[str]
    aciklama: Mapped[str | None]
    takip_kodu: Mapped[str] = mapped_column(unique=True)
    ip_hash: Mapped[str]
    olusturma_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
