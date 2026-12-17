---
name: temiz-sokak-kurallari
description: Temiz Sokak Buca reposunda FastAPI uç noktası, servis, şema, model ya da test yazarken veya değiştirirken kullan.
---

# Temiz Sokak Buca kod kuralları

## Klasörler
- Uç noktalar `app/routers/<ad>.py`; her router `APIRouter(prefix="/api", tags=[...])` ile başlar ve `app/main.py`'de `app.include_router(...)` ile eklenir. `app.mount("/", StaticFiles(...))` satırı her zaman en altta kalır.
- İş mantığı router'da değil `app/services/<ad>.py` içinde. Router yalnızca isteği alır, servisi çağırır, servis hatasını HTTP koduna çevirir.
- Pydantic giriş/çıkış şemaları `app/schemas.py`'de, dosyanın sonuna kart numaralı bir başlık altında: `# --- TSB-xx: kısa açıklama ---`.
- Tablolar `app/models.py` ile `sql/001_sema.sql` birebir aynıdır; birini değiştiren ötekini de değiştirir. 4 tablo var (mahalleler, konteynerler, olaylar, bildirimler); hassas nokta ve kullanıcı tablosu yok.

## Adlandırma
- Dosya, fonksiyon, değişken ve şema adları Türkçe ve ASCII snake_case/PascalCase: `olay_detayi`, `OlayOzeti`, `bekleme_saati`.
- Kullanıcıya dönen hata mesajları Türkçe ve tam cümle: `HTTPException(404, "Olay bulunamadı")`.

## Yetki
- Belediye paneli uç noktaları `from app.routers.auth import rol_gerekli` ile korunur: `Depends(rol_gerekli("ekip", "yonetici"))` ya da yalnızca yönetici için `rol_gerekli("yonetici")`. Token yok/geçersiz → 401, rol yetmiyor → 403.
- Hesaplar `PANEL_KULLANICILARI` ortam değişkeninden okunur (JSON, bcrypt hash). Şifre, hash, anahtar ya da `.env` içeriği koda, teste, commit'e veya PR açıklamasına yazılmaz.

## Testler
- Her yeni servis fonksiyonu ve uç nokta için `tests/test_<ad>.py` içinde pytest testi yazılır; hata kodları (401/403/404/409/422) da test edilir.
- Veritabanı testleri `istemci` ve `oturum` fixture'larını kullanır (`tests/conftest.py`); `TEST_DATABASE_URL` yoksa yerelde atlanır, CI'da Postgres 16 ile çalışır. Supabase adresi test için asla kullanılmaz.
- Panel istekleri için `ekip_basligi` ve `yonetici_basligi` fixture'ları; ikinci IP gerekiyorsa `ikinci_istemci`.
- Supabase'e giden çağrılar testte taklit edilir: `monkeypatch.setattr(foto, "imzali_baglanti", ...)`. Bunun için servislerde `from app.services import foto` ve `foto.imzali_baglanti(...)` biçimi kullanılır.
- PR'dan önce: `ruff check . && pytest`.

## Git
- Dal: `feature/TSB-xx-kisa-ad`. Commit mesajı `TSB-xx ...` ile başlar. PR başlığı da `TSB-xx ...` ile başlar (squash merge'de commit mesajı olur).
- `main` korumalı: PR + 1 onay + yeşil CI. Kimse kendi PR'ını onaylamaz. Squash merge, birleşen dal silinir.
- Aynı dosyaya (`app/main.py`, `app/schemas.py`) birden çok PR ekleme yapıyorsa, birleştirmeden önce `git merge origin/main` ile dal güncellenir ve iki tarafın satırları da tutulur.
