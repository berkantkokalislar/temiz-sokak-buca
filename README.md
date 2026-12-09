# Temiz Sokak Buca

Buca'da taşan çöp konteynerlerinin bildirimi ve toplama önceliği. Programlama 2 dönem projesi.

## Kurulum (Mac)

Python 3.12 gerekir.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # sonra .env içini doldur
uvicorn app.main:app --reload
```

- Site: http://127.0.0.1:8000
- API dokümanı: http://127.0.0.1:8000/docs

Windows'ta ilk iki satır: `py -3.12 -m venv .venv` ve `.venv\Scripts\activate`

## PR açmadan önce

```bash
ruff check .
pytest
```

Veritabanı testleri `TEST_DATABASE_URL` tanımlı değilse atlanır; GitHub'daki CI'da her zaman çalışır.
Yerelde de çalıştırmak için (Docker gerekir):

```bash
docker run -d --name tsb-test-db -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:16
export TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
pytest
```

Bu veritabanındaki her şey testlerde silinir; Supabase adresini buraya yazmayın.

## Çalışma kuralları

- `main`'e doğrudan push yok; her Jira kartı için bir dal ve bir PR.
- Dal adı: `feature/TSB-8-harita`
- Commit mesajı kart numarasıyla başlar: `TSB-8 haritaya işaretçiler eklendi`
- `.env` ve anahtarlar repoya girmez.
