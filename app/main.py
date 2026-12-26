from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routers import admin, auth, bildirim, konteyner, olay, rota, seffaflik, takip

STATIC_KLASORU = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(
    title="Temiz Sokak Buca",
    description="Konteyner taşma bildirimi ve toplama önceliği API'si",
    version="0.1.0",
)


@app.get("/health", tags=["sistem"])
def health() -> dict[str, str]:
    """Render bu adrese bakarak servisin ayakta olduğunu anlar."""
    return {"durum": "ok"}


# Yeni router'lar buraya eklenir (önek "/api" router dosyasında tanımlı)
app.include_router(bildirim.router)
app.include_router(konteyner.router)
app.include_router(takip.router)
app.include_router(auth.router)
app.include_router(olay.router)
app.include_router(rota.router)
app.include_router(seffaflik.router)
app.include_router(admin.router)

# Statik sayfalar EN SONDA bağlanır; yoksa API adreslerinin önüne geçer.
app.mount("/", StaticFiles(directory=STATIC_KLASORU, html=True), name="static")
