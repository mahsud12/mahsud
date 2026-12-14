# Serverga joylash (Deploy) qo'llanmasi

Loyiha **WSGI** (`wsgi:app`), **Gunicorn** (Linux/Render/Railway/Docker), **Waitress** (Windows) va **Docker** uchun tayyorlandi.

## Muhim muhit o'zgaruvchilari (`.env.example`)
- `SECRET_KEY` — majburiy ravishda uzun va maxfiy qiymat qo'ying.
- `PORT` — server porti (standart `5000`).
- `DATABASE_PATH` — SQLite baza fayli yo'li (doimiy disk/volume ulangan bo'lsa, masalan `/data/example.db`).
- `UPLOAD_FOLDER` — yuklangan rasmlar papkasi (masalan `/data/uploads`).
- `SESSION_COOKIE_SECURE` — HTTPS yoqilgan serverda `true` qiling.

> **Xavfsizlik eslatmasi:** Birinchi kirishdan so'ng standart `admin` (`admin123`) parolini albatta `/admin/password` orqali almashtiring.

---

## 1. Render / Railway / Heroku kabi platformalar
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60` (`Procfile` allaqachon mavjud)
- **Health Check Path:** `/health`

---

## 2. Linux VPS (Ubuntu + Gunicorn)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
gunicorn wsgi:app --bind 0.0.0.0:5000 --workers 2 --threads 4 --timeout 60
```

---

## 3. Docker orqali ishga tushirish
```bash
docker build -t shop-app .
docker run -d -p 5000:5000 -e SECRET_KEY="kuchli-maxfiy-kalit" -v shop_data:/data -e DATABASE_PATH=/data/example.db -e UPLOAD_FOLDER=/data/uploads shop-app
```

---

## 4. Windows Server (Waitress bilan)
```powershell
pip install -r requirements.txt
$env:SECRET_KEY = "kuchli-maxfiy-kalit"
.\.venv\Scripts\waitress-serve --host=0.0.0.0 --port=5000 wsgi:app
```
