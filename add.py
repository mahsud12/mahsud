from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file, send_from_directory, flash
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO
from urllib.parse import urlparse
import sqlite3
import csv
import json
import os
import shutil
import tempfile
import uuid
import secrets
import string
from collections import Counter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BUNDLED_DATABASE = os.path.join(BASE_DIR, "example.db")
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
IS_PYTHONANYWHERE = bool(os.environ.get("PYTHONANYWHERE_DOMAIN") or os.environ.get("PYTHONANYWHERE_SITE"))
IS_READONLY_FS = IS_VERCEL or not os.access(BASE_DIR, os.W_OK)

if os.environ.get("DATABASE_PATH"):
    DATABASE = os.environ["DATABASE_PATH"]
elif IS_READONLY_FS:
    DATABASE = os.path.join(tempfile.gettempdir(), "example.db")
else:
    DATABASE = BUNDLED_DATABASE

if os.environ.get("UPLOAD_FOLDER"):
    UPLOAD_FOLDER = os.environ["UPLOAD_FOLDER"]
elif IS_READONLY_FS:
    UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), "uploads")
else:
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")

DEFAULT_JOURNAL_MODE = "DELETE" if (IS_VERCEL or IS_PYTHONANYWHERE or IS_READONLY_FS) else "WAL"
SQLITE_JOURNAL_MODE = os.environ.get("SQLITE_JOURNAL_MODE", DEFAULT_JOURNAL_MODE).upper()
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.secret_key = os.environ.get("SECRET_KEY", "mahsud2012-local-secret-key")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
app.permanent_session_lifetime = timedelta(days=30)

CATEGORIES = ["Barchasi", "Telefon", "Noutbuk", "Televizor", "Aqlli soat", "Quloqchin", "Planshet", "Aksessuar"]
CITIES = ["Toshkent", "Samarqand", "Buxoro", "Andijon", "Farg'ona", "Namangan", "Urganch", "Qarshi"]
ORDER_STATUSES = ["Yangi", "Tasdiqlangan", "Yetkazilmoqda", "Bajarilgan", "Bekor qilingan"]
REPORT_PERIODS = ("today", "week", "month", "all")


def ensure_runtime_paths():
    db_dir = os.path.dirname(os.path.abspath(DATABASE))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    if os.path.abspath(DATABASE) != os.path.abspath(BUNDLED_DATABASE):
        if not os.path.exists(DATABASE) and os.path.exists(BUNDLED_DATABASE):
            shutil.copy2(BUNDLED_DATABASE, DATABASE)


def get_db():
    if not os.path.exists(DATABASE):
        ensure_runtime_paths()
    conn = sqlite3.connect(DATABASE, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def seed_demo_data(conn):
    """Add starter Uzum-style demo products and reviews when the catalog only has test/empty data."""
    product_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if product_count > 1:
        return

    today = date.today().isoformat()
    end_date = (date.today() + timedelta(days=30)).isoformat()
    demo_products = [
        (
            "Samsung Galaxy S24 Ultra 12/256 GB, Titanium Gray",
            14990000,
            "6.8 dyuymli Dynamic AMOLED 2X displey, Snapdragon 8 Gen 3 protsessori, 200 MP asosiy kamera va o'rnatilgan S Pen bilan flagman smartfon.",
            "/static/demo/phone_s24.svg",
            "Telefon",
            "Chegirmada",
            15,
            4.9,
            128,
            today,
            end_date,
            14,
            3,
        ),
        (
            "iPhone 15 Pro 256 GB, Natural Titanium",
            15490000,
            "Titan korpus, A17 Pro chip, 120 Hz ProMotion Super Retina XDR ekran va USB-C portiga ega original smartfon.",
            "/static/demo/phone_iphone.svg",
            "Telefon",
            "Tavsiya etiladi",
            8,
            5.0,
            94,
            today,
            end_date,
            9,
            3,
        ),
        (
            "MacBook Air 13 M3 8/256 GB, Midnight",
            14200000,
            "Apple M3 protsessorli yengil va jim noutbuk, 18 soatgacha avtonom ishlash va yorqin Liquid Retina displey.",
            "/static/demo/laptop_pro.svg",
            "Noutbuk",
            "Chegirmada",
            10,
            4.9,
            64,
            today,
            end_date,
            7,
            2,
        ),
        (
            "Artel QLED Smart TV 55\" 4K UHD Google TV",
            6490000,
            "55 dyuymli 4K QLED ekran, HDR10+, Dolby Audio ovoz tizimi va Google TV ilovalar do'koni bilan aqlli televizor.",
            "/static/demo/tv_qled.svg",
            "Televizor",
            "Chegirmada",
            18,
            4.8,
            51,
            today,
            end_date,
            11,
            3,
        ),
        (
            "Apple Watch Ultra 2 49mm Titanium, Orange Loop",
            9890000,
            "49 mm mustahkam titan korpus, ikki diapazonli GPS, 3000 nit yorqinlik va 36 soatgacha batareya quvvati.",
            "/static/demo/watch_ultra.svg",
            "Aqlli soat",
            "Yangi",
            0,
            4.9,
            37,
            None,
            None,
            12,
            4,
        ),
        (
            "Sony WH-1000XM5 Simsiz Quloqchin (ANC)",
            4190000,
            "Faol shovqinni bosish (ANC) tizimi, 30 soatlik batareya, Multipoint ulanish va studiya darajasidagi toza ovoz.",
            "/static/demo/headphones.svg",
            "Quloqchin",
            "Chegirmada",
            20,
            4.9,
            82,
            today,
            end_date,
            19,
            5,
        ),
        (
            "Xiaomi Pad 6 8/256 GB Wi-Fi Planshet",
            4350000,
            "11 dyuymli 144 Hz WQHD+ displey, Snapdragon 870 protsessor, 4 ta Dolby Atmos dinamik va 8840 mAh batareya.",
            "/static/demo/tablet_pad.svg",
            "Planshet",
            "Tavsiya etiladi",
            12,
            4.7,
            45,
            today,
            end_date,
            15,
            4,
        ),
        (
            "Baseus Bipow 20000 mAh 22.5W Tezkor Powerbank",
            389000,
            "20000 mAh sig'imli raqamli displeyli powerbank, PD va QC 3.0 tezkor quvvatlashni qo'llab-quvvatlaydi.",
            "/static/demo/powerbank.svg",
            "Aksessuar",
            "Chegirmada",
            25,
            4.8,
            116,
            today,
            end_date,
            35,
            5,
        ),
    ]

    for prod in demo_products:
        exists = conn.execute("SELECT id FROM products WHERE title = ?", (prod[0],)).fetchone()
        if not exists:
            cursor = conn.execute(
                """INSERT INTO products(
                    title, price, description, image, category, status, discount,
                    rating, reviews, discount_start, discount_end, stock, low_stock
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                prod,
            )
            pid = cursor.lastrowid
            if prod[0].startswith("Samsung"):
                conn.execute(
                    "INSERT INTO reviews(product_id, customer_name, rating, comment) VALUES (?, ?, ?, ?)",
                    (pid, "Azizbek R.", 5, "Zo'r smartfon, 1 kunda topshirish punktiga yetib keldi!"),
                )
            elif prod[0].startswith("Sony"):
                conn.execute(
                    "INSERT INTO reviews(product_id, customer_name, rating, comment) VALUES (?, ?, ?, ?)",
                    (pid, "Dilnoza K.", 5, "Shovqinni juda yaxshi bosadi, qadoqlanishi ham a'lo."),
                )


def init_db():
    ensure_runtime_paths()
    conn = get_db()
    try:
        conn.execute(f"PRAGMA journal_mode = {SQLITE_JOURNAL_MODE}")
    except sqlite3.Error:
        pass
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL, price INTEGER NOT NULL, description TEXT NOT NULL,
        image TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'Barchasi',
        status TEXT NOT NULL DEFAULT 'Yangi', discount INTEGER NOT NULL DEFAULT 0,
        rating REAL NOT NULL DEFAULT 5.0, reviews INTEGER NOT NULL DEFAULT 0,
        discount_start TEXT, discount_end TEXT, stock INTEGER NOT NULL DEFAULT 0,
        low_stock INTEGER NOT NULL DEFAULT 5
    );
    CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT, customer_name TEXT NOT NULL,
        phone TEXT NOT NULL, address TEXT NOT NULL, payment TEXT NOT NULL,
        items TEXT NOT NULL, total INTEGER NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        status TEXT NOT NULL DEFAULT 'Yangi', customer_id INTEGER,
        delivery_type TEXT DEFAULT 'Topshirish punkti',
        city TEXT DEFAULT 'Toshkent',
        user_id INTEGER
    );
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'customer',
        first_name TEXT, last_name TEXT, phone TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS password_changes(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
        username TEXT NOT NULL, reason TEXT NOT NULL, ip_address TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS activity_log(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
        username TEXT NOT NULL, action TEXT NOT NULL, details TEXT,
        entity_type TEXT, entity_id INTEGER,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS notifications(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
        message TEXT NOT NULL, level TEXT NOT NULL DEFAULT 'info',
        is_read INTEGER NOT NULL DEFAULT 0, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS customers(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        phone TEXT NOT NULL UNIQUE, address TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS otp_codes(
        id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL,
        code TEXT NOT NULL, purpose TEXT NOT NULL DEFAULT 'register',
        expires_at DATETIME NOT NULL, consumed INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS manager_invites(
        id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE,
        created_by INTEGER, expires_at DATETIME NOT NULL,
        used_by INTEGER, used INTEGER NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS reviews(
        id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL,
        customer_name TEXT NOT NULL, rating INTEGER NOT NULL,
        comment TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    conn.commit()

    user_columns = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "first_name" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN first_name TEXT")
    if "last_name" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN last_name TEXT")
    if "phone" not in user_columns:
        conn.execute("ALTER TABLE users ADD COLUMN phone TEXT")

    order_columns = {row[1] for row in conn.execute("PRAGMA table_info(orders)").fetchall()}
    if "delivery_type" not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN delivery_type TEXT DEFAULT 'Topshirish punkti'")
    if "city" not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN city TEXT DEFAULT 'Toshkent'")
    if "user_id" not in order_columns:
        conn.execute("ALTER TABLE orders ADD COLUMN user_id INTEGER")

    log_columns = {row[1] for row in conn.execute("PRAGMA table_info(activity_log)").fetchall()}
    if "entity_type" not in log_columns:
        conn.execute("ALTER TABLE activity_log ADD COLUMN entity_type TEXT")
    if "entity_id" not in log_columns:
        conn.execute("ALTER TABLE activity_log ADD COLUMN entity_id INTEGER")
    conn.commit()

    admin = conn.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()
    if not admin:
        conn.execute("INSERT INTO users(username, password_hash, role) VALUES (?, ?, ?)",
                     ("admin", generate_password_hash("admin123"), "admin"))
        conn.commit()

    seed_demo_data(conn)
    conn.commit()
    conn.close()


@app.template_filter("uzs")
def format_uzs(value):
    try:
        return f"{int(value):,}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


@app.template_filter("short_uzs")
def format_short_uzs(value):
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        return str(value)
    sign = "-" if number < 0 else ""
    number = abs(number)
    if number >= 1_000_000_000:
        return f"{sign}{number / 1_000_000_000:.1f} mlrd"
    if number >= 1_000_000:
        return f"{sign}{number / 1_000_000:.1f} mln"
    if number >= 1_000:
        return f"{sign}{number / 1_000:.0f} ming"
    return f"{sign}{number}"


def log_activity(action, details="", conn=None, entity_type=None, entity_id=None):
    """Write a single audit row. Pass conn to keep the caller's transaction."""
    own_conn = conn is None
    db = conn or get_db()
    username = session.get("username") or "tizim"
    user_id = session.get("user_id")
    db.execute(
        """INSERT INTO activity_log(user_id, username, action, details, entity_type, entity_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            user_id,
            str(username)[:80],
            str(action)[:120],
            str(details or "")[:2000],
            str(entity_type)[:40] if entity_type else None,
            int(entity_id) if entity_id else None,
        ),
    )
    if own_conn:
        db.commit()
        db.close()


def user_info():
    role = session.get("role")
    return {
        "is_admin": role == "admin",
        "is_manager": role in ("admin", "manager"),
        "current_user_name": session.get("display_name") or session.get("username"),
        "current_user_phone": session.get("phone") or "",
        "cities": CITIES,
    }


def login_required(roles=None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("admin_login", next=request.path))
            if roles and session.get("role") not in roles:
                return redirect(url_for("homepage"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def generate_code(length=5):
    return "".join(secrets.choice(string.digits) for _ in range(length))


def normalized_phone(phone):
    return "".join(ch for ch in str(phone).strip() if ch.isdigit() or ch == "+")


def set_user_session(user_id, username, role, display_name, phone=""):
    session.clear()
    session.permanent = True
    session["user_id"] = user_id
    session["username"] = username
    session["role"] = role
    session["display_name"] = display_name or username
    session["phone"] = phone or ""


def find_user_by_identifier(conn, identifier):
    raw = str(identifier or "").strip()
    norm = normalized_phone(raw)
    candidates = [c for c in {raw, norm, norm.lstrip("+")} if c]
    if norm and not norm.startswith("+") and len(norm) == 9:
        candidates.append("+998" + norm)
    if norm and norm.startswith("+998") and len(norm) == 13:
        candidates.append(norm[4:])
    placeholders = ",".join("?" for _ in candidates)
    return conn.execute(
        f"SELECT * FROM users WHERE username IN ({placeholders}) OR phone IN ({placeholders}) LIMIT 1",
        (*candidates, *candidates),
    ).fetchone()


def enrich_products(rows):
    today = date.today().isoformat()
    products = []
    for row in rows:
        item = dict(row)
        active = bool(item.get("discount") and item.get("discount_start") and item.get("discount_end")
                      and item["discount_start"] <= today <= item["discount_end"])
        item["discount_active"] = active
        item["final_price"] = int(item["price"] * (100 - item["discount"]) / 100) if active else item["price"]
        raw_monthly = item["final_price"] // 12
        item["monthly_price"] = max(1000, ((raw_monthly + 99) // 100) * 100)
        products.append(item)
    return products


@app.context_processor
def template_context():
    return user_info()


@app.route("/")
def homepage():
    if not session.get("user_id"):
        return redirect(url_for("welcome_page"))
    conn = get_db()
    products = enrich_products(conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall())
    conn.close()
    category_counts = {cat: 0 for cat in CATEGORIES}
    category_counts["Barchasi"] = len(products)
    for item in products:
        cat = item.get("category")
        if cat in category_counts and cat != "Barchasi":
            category_counts[cat] += 1
    return render_template("home.html", products=products, categories=CATEGORIES, category_counts=category_counts)


@app.route("/welcome", methods=["GET"])
def welcome_page():
    if session.get("user_id"):
        return redirect(url_for("homepage"))
    return render_template("welcome.html")


@app.route("/api/welcome/enter", methods=["POST"])
def welcome_enter():
    data = request.get_json(silent=True) or {}
    first_name = str(data.get("first_name", "")).strip()
    last_name = str(data.get("last_name", "")).strip()
    phone = normalized_phone(data.get("phone", ""))

    if len(first_name) < 2 or len(last_name) < 2:
        return jsonify(ok=False, message="Ism va familiyangizni to'liq kiriting"), 400
    if len(phone) < 9:
        return jsonify(ok=False, message="Telefon raqamini to'g'ri kiriting"), 400

    conn = get_db()
    existing = find_user_by_identifier(conn, phone)

    if existing:
        if existing["role"] in ("admin", "manager"):
            db_first = str(existing["first_name"] or "").strip().casefold()
            db_last = str(existing["last_name"] or "").strip().casefold()
            db_phone = normalized_phone(existing["phone"] or existing["username"] or "")
            identity_matches = (
                db_first == first_name.casefold()
                and db_last == last_name.casefold()
                and db_phone == phone
            )
            if not identity_matches:
                conn.close()
                return jsonify(ok=False, message="Ism, familiya yoki telefon admin/manager akkaunti bilan mos kelmadi"), 403

            full_name = f"{existing['first_name']} {existing['last_name']}".strip()
            set_user_session(existing["id"], existing["username"], existing["role"], full_name, existing["phone"] or phone)
            conn.close()
            return jsonify(ok=True, role=existing["role"], redirect=url_for("homepage"))

        full_name = f"{first_name[:50]} {last_name[:50]}".strip()
        conn.execute(
            "UPDATE users SET first_name=?, last_name=?, phone=COALESCE(NULLIF(phone, ''), ?) WHERE id=?",
            (first_name[:50], last_name[:50], phone, existing["id"]),
        )
        conn.commit()
        set_user_session(existing["id"], existing["username"], existing["role"], full_name, existing["phone"] or phone)
        conn.close()
        return jsonify(ok=True, role=existing["role"], redirect=url_for("homepage"))

    manager_code = str(data.get("manager_code", "")).strip().upper()
    role = "customer"
    invite = None
    if manager_code:
        invite = conn.execute(
            "SELECT * FROM manager_invites WHERE code=? AND used=0 AND expires_at>?",
            (manager_code, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        ).fetchone()
        if not invite:
            conn.close()
            return jsonify(ok=False, message="Menejer taklif kodi noto'g'ri yoki muddati tugagan"), 400
        role = "manager"

    username_candidate = phone
    if conn.execute("SELECT id FROM users WHERE username=?", (username_candidate,)).fetchone():
        username_candidate = f"user_{secrets.token_hex(4)}"

    random_hash = generate_password_hash(secrets.token_hex(16))
    cursor = conn.execute(
        """INSERT INTO users(username, password_hash, role, first_name, last_name, phone)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (username_candidate, random_hash, role, first_name[:50], last_name[:50], phone),
    )
    user_id = cursor.lastrowid
    if invite:
        conn.execute("UPDATE manager_invites SET used=1, used_by=? WHERE id=?", (user_id, invite["id"]))
    conn.commit()
    conn.close()

    full_name = f"{first_name[:50]} {last_name[:50]}".strip()
    set_user_session(user_id, username_candidate, role, full_name, phone)
    return jsonify(ok=True, role=role, redirect=url_for("homepage"))


@app.route("/api/welcome/staff-login", methods=["POST"])
def welcome_staff_login():
    data = request.get_json(silent=True) or {}
    identifier = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not identifier or not password:
        return jsonify(ok=False, message="Login (yoki telefon) va parolni kiriting"), 400

    conn = get_db()
    user = find_user_by_identifier(conn, identifier)
    conn.close()
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify(ok=False, message="Login yoki parol noto'g'ri"), 401

    full_name = f"{user['first_name'] or ''} {user['last_name'] or ''}".strip() or user["username"]
    set_user_session(user["id"], user["username"], user["role"], full_name, user["phone"] or "")
    return jsonify(ok=True, role=user["role"], display_name=full_name, redirect=url_for("homepage"))


@app.route("/register", methods=["GET"])
def register_page():
    return render_template("register.html", error=None)


@app.route("/api/register/send-otp", methods=["POST"])
def send_register_otp():
    data = request.get_json(silent=True) or {}
    first_name = str(data.get("first_name", "")).strip()
    last_name = str(data.get("last_name", "")).strip()
    phone = normalized_phone(data.get("phone", ""))
    password = str(data.get("password", ""))

    if len(first_name) < 2 or len(last_name) < 2:
        return jsonify(ok=False, message="Ism va familiya to'liq kiriting"), 400
    if len(phone) < 9:
        return jsonify(ok=False, message="Telefon raqam noto'g'ri"), 400
    if len(password) < 6:
        return jsonify(ok=False, message="Parol kamida 6 belgidan iborat bo'lishi kerak"), 400

    conn = get_db()
    if conn.execute("SELECT id FROM users WHERE phone=?", (phone,)).fetchone():
        conn.close()
        return jsonify(ok=False, message="Bu telefon raqam bilan akkaunt mavjud"), 409

    code = generate_code(5)
    expires_at = datetime.now() + timedelta(minutes=5)
    conn.execute("UPDATE otp_codes SET consumed=1 WHERE phone=? AND purpose='register'", (phone,))
    conn.execute("INSERT INTO otp_codes(phone, code, purpose, expires_at) VALUES (?, ?, 'register', ?)",
                 (phone, code, expires_at.strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

    session["register_pending"] = {
        "first_name": first_name[:50], "last_name": last_name[:50],
        "phone": phone, "password_hash": generate_password_hash(password),
        "manager_code": str(data.get("manager_code", "")).strip().upper()
    }
    return jsonify(ok=True, code=code, message="Tasdiqlash kodi yuborildi")


@app.route("/api/register/verify", methods=["POST"])
def verify_register_otp():
    data = request.get_json(silent=True) or {}
    code = str(data.get("code", "")).strip()
    pending = session.get("register_pending")
    if not pending:
        return jsonify(ok=False, message="Avval ro'yxatdan o'tish ma'lumotlarini yuboring"), 400

    conn = get_db()
    row = conn.execute("""SELECT * FROM otp_codes WHERE phone=? AND purpose='register' AND consumed=0
                           AND expires_at>? ORDER BY id DESC LIMIT 1""",
                       (pending["phone"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"))).fetchone()
    if not row or not secrets.compare_digest(str(row["code"]), code):
        conn.close()
        return jsonify(ok=False, message="Kod noto'g'ri yoki muddati tugagan"), 400

    role = "customer"
    invite = None
    if pending.get("manager_code"):
        invite = conn.execute("""SELECT * FROM manager_invites WHERE code=? AND used=0
                                  AND expires_at>?""",
                              (pending["manager_code"], datetime.now().strftime("%Y-%m-%d %H:%M:%S"))).fetchone()
        if invite:
            role = "manager"

    try:
        cursor = conn.execute("""INSERT INTO users(username, password_hash, role, first_name, last_name, phone)
                                 VALUES (?, ?, ?, ?, ?, ?)""",
                              (pending["phone"], pending["password_hash"], role,
                               pending["first_name"], pending["last_name"], pending["phone"]))
        user_id = cursor.lastrowid
        if invite:
            conn.execute("UPDATE manager_invites SET used=1, used_by=? WHERE id=?", (user_id, invite["id"]))
        conn.execute("UPDATE otp_codes SET consumed=1 WHERE id=?", (row["id"],))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify(ok=False, message="Bu akkaunt allaqachon mavjud"), 409

    conn.close()
    set_user_session(user_id, pending["phone"], role, f"{pending['first_name']} {pending['last_name']}".strip(), pending["phone"])
    return jsonify(ok=True, role=role, message="Akkaunt muvaffaqiyatli yaratildi")


@app.route("/login", methods=["GET", "POST"])
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        user = find_user_by_identifier(conn, username)
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            full_name = f"{user['first_name'] or ''} {user['last_name'] or ''}".strip() or user["username"]
            set_user_session(user["id"], user["username"], user["role"], full_name, user["phone"] or "")
            next_url = request.args.get("next")
            if not is_safe_next_url(next_url):
                next_url = None
            return redirect(next_url or url_for("homepage"))
        error = "Login yoki parol noto'g'ri"
    return render_template("admin_login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("welcome_page"))


def parse_product_discount(form):
    discount = safe_int(form.get("discount", 0), default=0, minimum=0, maximum=90)
    if discount <= 0:
        return 0, None, None
    start = str(form.get("discount_start", "")).strip() or date.today().isoformat()
    end = str(form.get("discount_end", "")).strip() or (date.today() + timedelta(days=30)).isoformat()
    if end < start:
        end = start
    return discount, start, end


@app.route("/admin/add", methods=["GET", "POST"])
@login_required(["admin", "manager"])
def add_product():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        price = safe_int(request.form.get("price", 0), minimum=0)
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "Barchasi")
        status = request.form.get("status", "Yangi")
        stock = safe_int(request.form.get("stock", 0), minimum=0)
        low_stock = safe_int(request.form.get("low_stock", 5), minimum=0)
        discount, discount_start, discount_end = parse_product_discount(request.form)

        if len(title) < 2 or len(description) < 5:
            return render_template("add.html", edit_product=None, categories=CATEGORIES,
                                   error="Mahsulot nomi va tavsifi to'liq kiritilishi kerak"), 400
        if category not in CATEGORIES:
            category = "Barchasi"

        image = request.form.get("image", "").strip()
        uploaded = save_uploaded_image(request.files.get("image_file"))
        if uploaded:
            image = uploaded
        if not image:
            image = "/static/demo/phone_s24.svg"

        conn = get_db()
        cursor = conn.execute("""INSERT INTO products(title, price, description, image, category, status, stock, low_stock, discount, discount_start, discount_end)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                     (title[:200], price, description[:5000], image[:1000], category, status, stock, low_stock,
                      discount, discount_start, discount_end))
        product_id = cursor.lastrowid
        log_activity("Mahsulot qo'shildi", f"#{product_id} {title[:200]} — {price} so'm", conn,
                     entity_type="product", entity_id=product_id)
        if discount > 0:
            log_activity("Chegirma qo'llandi",
                         f"#{product_id} {title[:120]} · {discount}% · {discount_start} — {discount_end}",
                         conn, entity_type="product", entity_id=product_id)
        conn.commit()
        conn.close()
        return redirect(url_for("homepage"))
    return render_template("add.html", edit_product=None, categories=CATEGORIES, error=None)


@app.route("/admin/edit/<int:product_id>", methods=["GET", "POST"])
@login_required(["admin", "manager"])
def edit_product(product_id):
    conn = get_db()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not product:
        conn.close()
        return redirect(url_for("homepage"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        price = safe_int(request.form.get("price", 0), minimum=0)
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "Barchasi")
        status = request.form.get("status", "Yangi")
        stock = safe_int(request.form.get("stock", 0), minimum=0)
        low_stock = safe_int(request.form.get("low_stock", 5), minimum=0)
        old_discount = int(product["discount"] or 0)
        old_start = product["discount_start"]
        old_end = product["discount_end"]
        discount, discount_start, discount_end = parse_product_discount(request.form)

        if len(title) < 2 or len(description) < 5:
            conn.close()
            return render_template("add.html", edit_product=dict(product), categories=CATEGORIES,
                                   error="Mahsulot nomi va tavsifi to'liq kiritilishi kerak"), 400
        if category not in CATEGORIES:
            category = "Barchasi"

        image = request.form.get("image", "").strip()
        uploaded = save_uploaded_image(request.files.get("image_file"))
        if uploaded:
            image = uploaded
        if not image:
            image = product["image"]

        conn.execute("""UPDATE products SET title=?, price=?, description=?, image=?, category=?, status=?, stock=?, low_stock=?,
                        discount=?, discount_start=?, discount_end=?
                        WHERE id=?""",
                     (title[:200], price, description[:5000], image[:1000], category, status, stock, low_stock,
                      discount, discount_start, discount_end, product_id))
        log_activity("Mahsulot tahrirlandi", f"#{product_id} {title[:200]} — {price} so'm", conn,
                     entity_type="product", entity_id=product_id)
        if discount != old_discount or discount_start != old_start or discount_end != old_end:
            if discount > 0:
                log_activity("Chegirma qo'llandi",
                             f"#{product_id} {title[:120]} · {discount}% · {discount_start} — {discount_end}",
                             conn, entity_type="product", entity_id=product_id)
            elif old_discount > 0:
                log_activity("Chegirma olib tashlandi", f"#{product_id} {title[:120]}", conn,
                             entity_type="product", entity_id=product_id)
        conn.commit()
        conn.close()
        return redirect(url_for("homepage"))

    product = dict(product)
    conn.close()
    return render_template("add.html", edit_product=product, categories=CATEGORIES, error=None)


@app.route("/admin/delete/<int:product_id>", methods=["POST"])
@login_required(["admin", "manager"])
def delete_product(product_id):
    conn = get_db()
    product = conn.execute("SELECT id, title FROM products WHERE id = ?", (product_id,)).fetchone()
    if product:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        log_activity("Mahsulot o'chirildi", f"#{product_id} {product['title']}", conn,
                     entity_type="product", entity_id=product_id)
        conn.commit()
    conn.close()
    return redirect(url_for("homepage"))


@app.route("/api/products/<int:product_id>/reviews", methods=["GET", "POST"])
def product_reviews(product_id):
    conn = get_db()
    product = conn.execute("SELECT id, rating, reviews FROM products WHERE id=?", (product_id,)).fetchone()
    if not product:
        conn.close()
        return jsonify(ok=False, message="Mahsulot topilmadi"), 404

    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        default_name = session.get("display_name") or session.get("username") or ""
        customer_name = str(data.get("customer_name") or default_name).strip()
        rating = safe_int(data.get("rating"), default=5, minimum=1, maximum=5)
        comment = str(data.get("comment", "")).strip()

        if len(customer_name) < 2:
            conn.close()
            return jsonify(ok=False, message="Ismingizni kiriting"), 400
        if len(comment) < 3:
            conn.close()
            return jsonify(ok=False, message="Sharh kamida 3 ta belgidan iborat bo'lsin"), 400

        conn.execute(
            "INSERT INTO reviews(product_id, customer_name, rating, comment) VALUES (?, ?, ?, ?)",
            (product_id, customer_name[:60], rating, comment[:1000]),
        )
        stats = conn.execute(
            "SELECT COUNT(*) AS cnt, AVG(rating) AS avg_rating FROM reviews WHERE product_id=?",
            (product_id,),
        ).fetchone()
        new_count = stats["cnt"] or 1
        new_rating = round(float(stats["avg_rating"] or rating), 1)
        conn.execute("UPDATE products SET rating=?, reviews=? WHERE id=?", (new_rating, new_count, product_id))
        conn.commit()

    rows = conn.execute(
        "SELECT id, customer_name, rating, comment, created_at FROM reviews WHERE product_id=? ORDER BY id DESC LIMIT 30",
        (product_id,),
    ).fetchall()
    updated = conn.execute("SELECT rating, reviews FROM products WHERE id=?", (product_id,)).fetchone()
    conn.close()
    return jsonify(
        ok=True,
        rating=updated["rating"],
        reviews_count=updated["reviews"],
        reviews=[dict(row) for row in rows],
    )


@app.route("/api/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    customer_name = str(data.get("customer_name", "")).strip()
    phone = normalized_phone(data.get("phone", ""))
    address = str(data.get("address", "")).strip()
    payment = str(data.get("payment", "Naqd")).strip()
    delivery_type = str(data.get("delivery_type", "Topshirish punkti")).strip()
    city = str(data.get("city", "Toshkent")).strip()
    items = data.get("items", [])

    if len(customer_name) < 2 or len(phone) < 7 or len(address) < 4:
        return jsonify(ok=False, message="Buyurtma ma'lumotlari to'liq emas"), 400
    if not isinstance(items, list) or not items:
        return jsonify(ok=False, message="Savat bo'sh"), 400

    conn = get_db()
    try:
        verified_items = []
        requested_quantities = {}
        total = 0
        for cart_item in items:
            if not isinstance(cart_item, dict):
                return jsonify(ok=False, message="Savat ma'lumotlari noto'g'ri"), 400
            product_id = safe_int(cart_item.get("id"), default=0, minimum=0)
            quantity = safe_int(cart_item.get("quantity"), default=0, minimum=0, maximum=99)
            if product_id < 1 or quantity < 1:
                return jsonify(ok=False, message="Mahsulot yoki miqdor noto'g'ri"), 400
            requested_quantities[product_id] = requested_quantities.get(product_id, 0) + quantity

        for product_id, quantity in requested_quantities.items():
            product = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
            if not product:
                return jsonify(ok=False, message="Mahsulot topilmadi"), 404
            if product["status"] == "Tugadi" or product["stock"] < quantity:
                return jsonify(ok=False, message=f"{product['title']} uchun zaxira yetarli emas"), 409

            enriched = enrich_products([product])[0]
            line_total = enriched["final_price"] * quantity
            total += line_total
            verified_items.append({"id": product_id, "title": product["title"],
                                   "price": enriched["final_price"], "quantity": quantity})

        customer = conn.execute("SELECT id FROM customers WHERE phone=?", (phone,)).fetchone()
        customer_id = customer["id"] if customer else None
        if not customer:
            cursor = conn.execute("INSERT INTO customers(name, phone, address) VALUES (?, ?, ?)",
                                  (customer_name[:100], phone[:30], address[:500]))
            customer_id = cursor.lastrowid

        user_id = session.get("user_id")
        cursor = conn.execute(
            """INSERT INTO orders(customer_name, phone, address, payment, items, total, customer_id, delivery_type, city, user_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (customer_name[:100], phone[:30], address[:500], payment[:50],
             json.dumps(verified_items, ensure_ascii=False), total, customer_id,
             delivery_type[:40], city[:40], user_id),
        )
        order_id = cursor.lastrowid

        for item in verified_items:
            conn.execute(
                """UPDATE products
                   SET stock = MAX(0, stock - ?),
                       status = CASE WHEN MAX(0, stock - ?) = 0 THEN 'Tugadi' ELSE status END
                   WHERE id = ?""",
                (item["quantity"], item["quantity"], item["id"]),
            )
        conn.commit()
    finally:
        conn.close()

    return jsonify(ok=True, order_id=order_id, total=total)


@app.route("/api/my-orders", methods=["GET"])
def my_orders():
    phone_query = normalized_phone(request.args.get("phone", ""))
    user_id = session.get("user_id")
    session_phone = normalized_phone(session.get("phone", ""))

    conn = get_db()
    rows = []
    if user_id:
        rows = conn.execute(
            """SELECT id, customer_name, phone, address, payment, items, total, status, delivery_type, city, created_at
               FROM orders WHERE user_id=? OR (? != '' AND phone=?) ORDER BY id DESC LIMIT 30""",
            (user_id, session_phone, session_phone),
        ).fetchall()
    elif len(phone_query) >= 7:
        rows = conn.execute(
            """SELECT id, customer_name, phone, address, payment, items, total, status, delivery_type, city, created_at
               FROM orders WHERE phone=? ORDER BY id DESC LIMIT 30""",
            (phone_query,),
        ).fetchall()
    conn.close()

    orders = []
    for row in rows:
        order = dict(row)
        try:
            order["parsed_items"] = json.loads(order.get("items") or "[]")
        except json.JSONDecodeError:
            order["parsed_items"] = []
        orders.append(order)
    return jsonify(ok=True, orders=orders)


@app.route("/admin/orders")
@login_required(["admin", "manager"])
def admin_orders():
    conn = get_db()
    orders = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("admin_orders.html", orders=orders)


@app.route("/admin/orders/<int:order_id>/status", methods=["POST"])
@login_required(["admin", "manager"])
def update_order_status(order_id):
    status = request.form.get("status", "Yangi").strip()
    if status not in ORDER_STATUSES:
        status = "Yangi"
    conn = get_db()
    row = conn.execute("SELECT status, customer_name FROM orders WHERE id=?", (order_id,)).fetchone()
    if row and row["status"] != status:
        old_status = row["status"]
        conn.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
        log_activity(
            "Buyurtma holati o'zgartirildi",
            f"#{order_id} {row['customer_name']}: {old_status} → {status}",
            conn,
            entity_type="order",
            entity_id=order_id,
        )
        conn.commit()
    conn.close()
    return redirect(url_for("admin_orders"))


@app.route("/admin/inventory")
@login_required(["admin", "manager"])
def admin_inventory():
    conn = get_db()
    products = enrich_products(conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall())
    conn.close()
    return render_template("admin_inventory.html", products=products)


@app.route("/admin/dashboard")
@login_required(["admin", "manager"])
def admin_dashboard():
    conn = get_db()
    product_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    order_count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    revenue = conn.execute("SELECT COALESCE(SUM(total), 0) FROM orders").fetchone()[0]
    low_stock = conn.execute("SELECT COUNT(*) FROM products WHERE stock <= low_stock").fetchone()[0]
    conn.close()
    return render_template("admin_dashboard.html", product_count=product_count, order_count=order_count,
                           revenue=revenue, low_stock=low_stock)


def parse_order_items(raw):
    try:
        items = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    if not isinstance(items, list):
        return []
    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            continue
        cleaned.append({
            "title": str(item.get("title") or "Mahsulot")[:200],
            "quantity": safe_int(item.get("quantity"), default=1, minimum=1, maximum=999),
            "price": safe_int(item.get("price"), default=0, minimum=0),
        })
    return cleaned


def report_period_start(period):
    now = datetime.now().replace(microsecond=0)
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0)
    elif period == "week":
        start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0)
    elif period == "month":
        start = now.replace(day=1, hour=0, minute=0, second=0)
    else:
        return None
    return start.strftime("%Y-%m-%d %H:%M:%S")


def read_report_filters():
    period = request.args.get("period", "month")
    if period not in REPORT_PERIODS:
        period = "month"
    status = request.args.get("status", "").strip()
    if status not in ORDER_STATUSES:
        status = ""
    manager = request.args.get("manager", "").strip()[:80]
    if session.get("role") != "admin":
        manager = ""
    return period, status, manager


# Stat cards double as exclusive report filters: key -> order status they focus on.
FOCUS_STATUS = {
    "revenue": None,
    "orders": None,
    "done": "Bajarilgan",
    "cancelled": "Bekor qilingan",
    "shipping": "Yetkazilmoqda",
    "customers": None,
}


def read_report_focus(status=""):
    """Return the active stat-card focus, defaulting from the status select."""
    raw = request.args.get("focus")
    if raw is None:
        for key, value in FOCUS_STATUS.items():
            if value and value == status:
                return key
        return "orders"
    raw = raw.strip()
    return raw if raw in FOCUS_STATUS else "orders"


def resolve_report_focus(focus, status):
    """Return the order status actually applied for the given focus card."""
    if focus in ("revenue", "orders", "customers"):
        return ""
    return FOCUS_STATUS.get(focus) or status


def _local_period_clause(column, start):
    if not start:
        return "", []
    return f"datetime({column}, 'localtime') >= ?", [start]


def collect_report(conn, period, status, manager, focus="orders"):
    start = report_period_start(period)
    period_clause, period_params = _local_period_clause("created_at", start)
    period_sql = f" WHERE {period_clause}" if period_clause else ""

    if focus == "revenue":
        status_filters = ["status != 'Bekor qilingan'"]
        status_params = []
    elif status:
        status_filters = ["status = ?"]
        status_params = [status]
    else:
        status_filters = []
        status_params = []

    stats = conn.execute(
        f"""SELECT
              COUNT(*) AS orders_total,
              COALESCE(SUM(CASE WHEN status != 'Bekor qilingan' THEN total ELSE 0 END), 0) AS revenue,
              COALESCE(SUM(CASE WHEN status = 'Bajarilgan' THEN 1 ELSE 0 END), 0) AS done_count,
              COALESCE(SUM(CASE WHEN status = 'Bekor qilingan' THEN 1 ELSE 0 END), 0) AS cancelled_count,
              COALESCE(SUM(CASE WHEN status = 'Yetkazilmoqda' THEN 1 ELSE 0 END), 0) AS shipping_count,
              COUNT(DISTINCT CASE WHEN phone != '' THEN phone END) AS customers
            FROM orders{period_sql}""",
        period_params,
    ).fetchone()

    list_filters = []
    list_params = []
    if period_clause:
        list_filters.append(period_clause)
        list_params.extend(period_params)
    list_filters.extend(status_filters)
    list_params.extend(status_params)
    if manager:
        list_filters.append(
            """id IN (
                SELECT entity_id FROM activity_log
                WHERE entity_type = 'order' AND entity_id IS NOT NULL AND username = ?
            )"""
        )
        list_params.append(manager)
    list_sql = (" WHERE " + " AND ".join(list_filters)) if list_filters else ""
    order_rows = conn.execute(
        f"""SELECT id, customer_name, phone, address, city, payment, items, total,
                   status, delivery_type, created_at
            FROM orders{list_sql}
            ORDER BY id DESC
            LIMIT 300""",
        list_params,
    ).fetchall()
    orders = []
    for row in order_rows:
        item = dict(row)
        item["parsed_items"] = parse_order_items(item.get("items"))
        orders.append(item)

    if focus == "customers":
        # One row per customer so the card really reads as a customer list.
        seen = set()
        unique_orders = []
        for item in orders:
            key = (item.get("phone") or "").strip() or (item.get("customer_name") or "").strip() or str(item["id"])
            if key in seen:
                continue
            seen.add(key)
            unique_orders.append(item)
        orders = unique_orders

    sale_filters = []
    sale_params = []
    if period_clause:
        sale_filters.append(period_clause)
        sale_params.extend(period_params)
    if status_filters:
        sale_filters.extend(status_filters)
        sale_params.extend(status_params)
    else:
        sale_filters.append("status != 'Bekor qilingan'")
    sale_rows = conn.execute(
        "SELECT items FROM orders WHERE " + " AND ".join(sale_filters),
        sale_params,
    ).fetchall()
    quantities = Counter()
    revenues = Counter()
    for row in sale_rows:
        for product in parse_order_items(row["items"]):
            quantities[product["title"]] += product["quantity"]
            revenues[product["title"]] += product["price"] * product["quantity"]
    top_products = [
        {"title": title, "quantity": quantities[title], "revenue": revenues[title]}
        for title, _count in quantities.most_common(8)
    ]

    def grouped(fmt, limit):
        chart_filters = []
        chart_params = []
        if period_clause:
            chart_filters.append(period_clause)
            chart_params.extend(period_params)
        chart_filters.extend(status_filters)
        chart_params.extend(status_params)
        chart_where = (" WHERE " + " AND ".join(chart_filters)) if chart_filters else ""
        rows = conn.execute(
            f"""SELECT strftime(?, datetime(created_at, 'localtime')) AS period,
                       COUNT(*) AS orders,
                       COALESCE(SUM(CASE WHEN status != 'Bekor qilingan' THEN total ELSE 0 END), 0) AS revenue
                FROM orders{chart_where}
                GROUP BY period
                ORDER BY period DESC
                LIMIT ?""",
            (fmt, *chart_params, limit),
        ).fetchall()
        descending = [dict(row) for row in rows if row["period"]]
        return list(reversed(descending)), descending

    daily_chart, daily = grouped("%Y-%m-%d", 31)
    monthly_chart, monthly = grouped("%Y-%m", 12)

    activity_filters = []
    activity_params = []
    activity_period, activity_period_params = _local_period_clause("a.created_at", start)
    if activity_period:
        activity_filters.append(activity_period)
        activity_params.extend(activity_period_params)
    if session.get("role") == "admin":
        if manager:
            activity_filters.append("a.username = ?")
            activity_params.append(manager)
    else:
        activity_filters.append("a.user_id = ?")
        activity_params.append(session.get("user_id"))
    activity_sql = (" WHERE " + " AND ".join(activity_filters)) if activity_filters else ""
    activity_rows = conn.execute(
        f"""SELECT a.id, a.user_id, a.username, a.action, a.details, a.entity_type, a.entity_id, a.created_at,
                   COALESCE(NULLIF(TRIM(COALESCE(u.first_name, '') || ' ' || COALESCE(u.last_name, '')), ''), a.username) AS actor_name
            FROM activity_log a
            LEFT JOIN users u ON u.id = a.user_id
            {activity_sql}
            ORDER BY a.id DESC
            LIMIT 200""",
        activity_params,
    ).fetchall()

    staff = []
    if session.get("role") == "admin":
        for person in conn.execute(
            """SELECT username, first_name, last_name, role
               FROM users
               WHERE role IN ('admin', 'manager')
               ORDER BY role DESC, username"""
        ).fetchall():
            full_name = f"{person['first_name'] or ''} {person['last_name'] or ''}".strip()
            staff.append({
                "username": person["username"],
                "label": f"{full_name} · {person['username']}" if full_name else person["username"],
            })

    return {
        "revenue": stats["revenue"] or 0,
        "orders_total": stats["orders_total"] or 0,
        "done_count": stats["done_count"] or 0,
        "cancelled_count": stats["cancelled_count"] or 0,
        "shipping_count": stats["shipping_count"] or 0,
        "customers": stats["customers"] or 0,
        "orders": orders,
        "top_products": top_products,
        "daily": daily,
        "daily_chart": daily_chart,
        "monthly": monthly,
        "monthly_chart": monthly_chart,
        "activity": [dict(row) for row in activity_rows],
        "staff": staff,
    }


@app.route("/admin/reports")
@login_required(["admin", "manager"])
def admin_reports():
    period, status, manager = read_report_filters()
    focus = read_report_focus(status)
    status = resolve_report_focus(focus, status)
    conn = get_db()
    report = collect_report(conn, period, status, manager, focus=focus)
    conn.close()
    return render_template(
        "admin_reports.html",
        period=period,
        status=status,
        manager=manager,
        statuses=ORDER_STATUSES,
        focus=focus,
        **report,
    )


@app.route("/admin/reports/export")
@login_required(["admin", "manager"])
def export_admin_report():
    period, status, manager = read_report_filters()
    focus = read_report_focus(status)
    status = resolve_report_focus(focus, status)
    kind = request.args.get("kind", "orders")
    conn = get_db()
    report = collect_report(conn, period, status, manager, focus=focus)
    conn.close()
    stamp = datetime.now().strftime("%Y%m%d")
    if kind == "activity":
        rows = [
            (row["created_at"], row["actor_name"], row["username"], row["action"], row["details"] or "")
            for row in report["activity"]
        ]
        return csv_response(
            f"audit-{stamp}.csv",
            ["Sana", "Xodim", "Login", "Amal", "Tafsilot"],
            rows,
        )
    rows = []
    for order in report["orders"]:
        products = "; ".join(f"{item['title']} x{item['quantity']}" for item in order["parsed_items"])
        rows.append((
            order["id"],
            order["customer_name"],
            order["phone"],
            order.get("city") or "",
            order.get("address") or "",
            products,
            order["total"],
            order["payment"],
            order.get("delivery_type") or "",
            order["status"],
            order["created_at"],
        ))
    return csv_response(
        f"hisobot-buyurtmalar-{stamp}.csv",
        ["Buyurtma", "Mijoz", "Telefon", "Shahar", "Manzil", "Mahsulotlar", "Jami", "To'lov", "Yetkazish", "Holat", "Sana"],
        rows,
    )


def parse_product_ids(data):
    """Extract unique positive product IDs from a JSON payload."""
    raw_ids = data.get("product_ids") if isinstance(data, dict) else None
    if not isinstance(raw_ids, list):
        return []
    ids = []
    for item in raw_ids:
        pid = safe_int(item, default=0, minimum=0)
        if pid > 0 and pid not in ids:
            ids.append(pid)
    return ids


def parse_iso_date(value):
    """Return a validated YYYY-MM-DD date string or None."""
    try:
        return date.fromisoformat(str(value or "").strip()).isoformat()
    except ValueError:
        return None


@app.route("/api/discounts/update", methods=["POST"])
@login_required(["admin", "manager"])
def update_discounts():
    data = request.get_json(silent=True) or {}
    ids = parse_product_ids(data)
    discount = safe_int(data.get("discount", 0), default=0, minimum=0, maximum=100)
    start = parse_iso_date(data.get("discount_start"))
    end = parse_iso_date(data.get("discount_end"))
    if not ids or discount < 1 or discount > 90 or not start or not end or end < start:
        return jsonify(ok=False, message="Chegirma ma'lumotlari noto'g'ri"), 400
    conn = get_db()
    placeholders = ",".join("?" for _ in ids)
    cur = conn.execute(
        f"UPDATE products SET discount=?, discount_start=?, discount_end=? WHERE id IN ({placeholders})",
        (discount, start, end, *ids),
    )
    updated = cur.rowcount
    log_activity(
        "Chegirma qo'llandi",
        f"{discount}% · {start} — {end} · mahsulot ID: {', '.join(str(item) for item in ids)} · yangilandi: {updated}",
        conn,
        entity_type="discount",
    )
    conn.commit()
    conn.close()
    return jsonify(ok=True, updated=updated)


@app.route("/api/discounts/remove", methods=["POST"])
@login_required(["admin", "manager"])
def remove_discounts():
    data = request.get_json(silent=True) or {}
    ids = parse_product_ids(data)
    if not ids:
        return jsonify(ok=False, message="Mahsulot tanlanmagan"), 400
    conn = get_db()
    placeholders = ",".join("?" for _ in ids)
    cur = conn.execute(
        f"UPDATE products SET discount=0, discount_start=NULL, discount_end=NULL WHERE id IN ({placeholders})",
        tuple(ids),
    )
    removed = cur.rowcount
    log_activity(
        "Chegirma olib tashlandi",
        f"Mahsulot ID: {', '.join(str(item) for item in ids)} · olib tashlandi: {removed}",
        conn,
        entity_type="discount",
    )
    conn.commit()
    conn.close()
    return jsonify(ok=True, removed=removed)


@app.route("/admin/password")
@login_required(["admin", "manager"])
def change_password_page():
    return render_template("change_password.html")


@app.route("/api/password/change", methods=["POST"])
@login_required(["admin", "manager"])
def change_admin_password():
    data = request.get_json(silent=True) or {}
    current = data.get("current_password", "")
    new = data.get("new_password", "")
    confirm = data.get("confirm_password", "")
    reason = str(data.get("reason", "")).strip()
    if len(new) < 6:
        return jsonify(ok=False, message="Yangi parol kamida 6 belgidan iborat bo'lishi kerak")
    if new != confirm:
        return jsonify(ok=False, message="Yangi parollar bir xil emas")
    if len(reason) < 5:
        return jsonify(ok=False, message="Parolni o'zgartirish sababini kiriting")
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if not user or not check_password_hash(user["password_hash"], current):
        conn.close()
        return jsonify(ok=False, message="Joriy parol noto'g'ri")
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new), user["id"]))
    conn.execute("INSERT INTO password_changes(user_id, username, reason, ip_address) VALUES (?, ?, ?, ?)",
                 (user["id"], user["username"], reason, request.remote_addr))
    log_activity("Parol o'zgartirildi", f"O'z paroli yangilandi. Sabab: {reason[:300]}", conn,
                 entity_type="user", entity_id=user["id"])
    conn.commit()
    conn.close()
    return jsonify(ok=True, message="Parol muvaffaqiyatli o'zgartirildi")


def get_active_invites(conn):
    return conn.execute(
        """SELECT * FROM manager_invites WHERE used=0 AND expires_at>? ORDER BY id DESC""",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),),
    ).fetchall()


@app.route("/admin/users")
@login_required(["admin"])
def admin_users():
    conn = get_db()
    users = conn.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    staff_users = conn.execute("SELECT * FROM users WHERE role IN ('admin','manager') ORDER BY role DESC, id DESC").fetchall()
    customer_users = conn.execute("SELECT * FROM users WHERE role='customer' ORDER BY id DESC").fetchall()
    invites = get_active_invites(conn)
    conn.close()
    return render_template("admin_users.html", users=users, staff_users=staff_users,
                           customer_users=customer_users, staff_count=len(staff_users),
                           customer_count=len(customer_users), invites=invites, message=None)


@app.route("/admin/users/create", methods=["POST"])
@login_required(["admin"])
def create_user():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    phone = normalized_phone(request.form.get("phone", ""))
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    role = request.form.get("role", "customer")
    role = role if role in ("customer", "manager", "admin") else "customer"
    conn = get_db()
    if len(username) < 3 or len(password) < 6:
        users = conn.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
        staff_users = conn.execute("SELECT * FROM users WHERE role IN ('admin','manager') ORDER BY role DESC, id DESC").fetchall()
        customer_users = conn.execute("SELECT * FROM users WHERE role='customer' ORDER BY id DESC").fetchall()
        invites = get_active_invites(conn)
        conn.close()
        return render_template("admin_users.html", users=users, staff_users=staff_users,
                               customer_users=customer_users, staff_count=len(staff_users),
                               customer_count=len(customer_users), invites=invites,
                               message="Login va parol talablariga javob bermaydi")
    try:
        conn.execute("INSERT INTO users(username, password_hash, role, first_name, last_name, phone) VALUES (?, ?, ?, ?, ?, ?)",
                     (username, generate_password_hash(password), role,
                      first_name[:50] or None, last_name[:50] or None, phone or None))
        log_activity("Akkaunt yaratildi", f"{username} · rol: {role}", conn, entity_type="user")
        conn.commit()
        message = "Akkaunt yaratildi"
    except sqlite3.IntegrityError:
        message = "Bunday login mavjud"
    users = conn.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    staff_users = conn.execute("SELECT * FROM users WHERE role IN ('admin','manager') ORDER BY role DESC, id DESC").fetchall()
    customer_users = conn.execute("SELECT * FROM users WHERE role='customer' ORDER BY id DESC").fetchall()
    invites = get_active_invites(conn)
    conn.close()
    return render_template("admin_users.html", users=users, staff_users=staff_users,
                           customer_users=customer_users, staff_count=len(staff_users),
                           customer_count=len(customer_users), invites=invites, message=message)


@app.route("/admin/users/manager/create", methods=["POST"])
@login_required(["admin"])
def create_manager_account():
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    phone = normalized_phone(request.form.get("phone", ""))
    password = request.form.get("password", "")

    if len(first_name) < 2 or len(last_name) < 2:
        flash("Ism va familiya to'liq kiritilishi kerak", "error")
        return redirect(url_for("admin_users"))
    if len(phone) < 9:
        flash("Telefon raqam noto'g'ri", "error")
        return redirect(url_for("admin_users"))
    if len(password) < 6:
        flash("Parol kamida 6 belgidan iborat bo'lishi kerak", "error")
        return redirect(url_for("admin_users"))

    conn = get_db()
    existing = conn.execute("SELECT id FROM users WHERE phone=? OR username=?", (phone, phone)).fetchone()
    if existing:
        conn.close()
        flash("Bu telefon raqam bilan akkaunt mavjud", "error")
        return redirect(url_for("admin_users"))

    password_hash = generate_password_hash(password)
    try:
        conn.execute("""INSERT INTO users(username, password_hash, role, first_name, last_name, phone)
                        VALUES (?, ?, 'manager', ?, ?, ?)""",
                     (phone, password_hash, first_name[:50], last_name[:50], phone))
        log_activity("Menejer yaratildi", f"{first_name[:50]} {last_name[:50]} · {phone}", conn, entity_type="user")
        conn.commit()
        flash("Menejer akkaunti muvaffaqiyatli yaratildi", "success")
    except sqlite3.IntegrityError:
        flash("Menejer akkauntini yaratib bo'lmadi", "error")
    finally:
        conn.close()

    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:user_id>/phone", methods=["POST"])
@login_required(["admin"])
def update_user_phone(user_id):
    phone = normalized_phone(request.form.get("phone", ""))
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    conn = get_db()
    conn.execute("UPDATE users SET first_name=?, last_name=?, phone=? WHERE id=?",
                 (first_name[:50] or None, last_name[:50] or None, phone or None, user_id))
    conn.commit()
    conn.close()
    return redirect(url_for("admin_users"))


@app.route("/admin/users/delete/<int:user_id>", methods=["POST"])
@login_required(["admin"])
def delete_user(user_id):
    if user_id == session.get("user_id"):
        return redirect(url_for("admin_users"))
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:user_id>/password", methods=["POST"])
@login_required(["admin"])
def admin_set_user_password(user_id):
    new_password = request.form.get("new_password", "")
    if len(new_password) < 6:
        flash("Yangi parol kamida 6 belgidan iborat bo'lishi kerak", "error")
        return redirect(url_for("admin_users"))

    conn = get_db()
    user = conn.execute("SELECT id, role FROM users WHERE id=?", (user_id,)).fetchone()
    if not user or user["role"] not in ("admin", "manager"):
        conn.close()
        flash("Faqat admin yoki menejer parolini o'zgartirish mumkin", "error")
        return redirect(url_for("admin_users"))

    conn.execute("UPDATE users SET password_hash=? WHERE id=?",
                 (generate_password_hash(new_password), user_id))
    target_name = conn.execute("SELECT username FROM users WHERE id=?", (user_id,)).fetchone()
    log_activity(
        "Parol o'zgartirildi",
        f"{target_name['username'] if target_name else user_id} paroli admin tomonidan yangilandi",
        conn,
        entity_type="user",
        entity_id=user_id,
    )
    conn.commit()
    conn.close()
    flash("Akkaunt paroli muvaffaqiyatli o'zgartirildi", "success")
    return redirect(url_for("admin_users"))


def csv_response(filename, headers, rows):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    data = output.getvalue().encode("utf-8-sig")
    return send_file(
        BytesIO(data),
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name=filename,
    )


@app.route("/admin/export/products")
@login_required(["admin", "manager"])
def export_products():
    conn = get_db()
    rows = conn.execute("SELECT id,title,category,price,stock,status FROM products").fetchall()
    conn.close()
    return csv_response("products.csv", ["ID", "Nom", "Kategoriya", "Narx", "Qoldiq", "Status"],
                        [tuple(row) for row in rows])


@app.route("/admin/export/orders")
@login_required(["admin", "manager"])
def export_orders():
    conn = get_db()
    rows = conn.execute("SELECT id,customer_name,phone,address,payment,total,status,created_at FROM orders").fetchall()
    conn.close()
    return csv_response("orders.csv", ["ID", "Mijoz", "Telefon", "Manzil", "To'lov", "Jami", "Status", "Sana"],
                        [tuple(row) for row in rows])


def safe_int(value, default=0, minimum=None, maximum=None):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    if minimum is not None:
        number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def is_safe_next_url(target):
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.netloc and target.startswith("/")


def save_uploaded_image(file):
    if not file or not file.filename or not allowed_file(file.filename):
        return None
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    extension = secure_filename(file.filename).rsplit(".", 1)[1].lower()
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:10]}.{extension}"
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
    return f"/static/uploads/{filename}"


@app.route("/static/uploads/<path:filename>")
def uploaded_file(filename):
    bundled_uploads = os.path.join(BASE_DIR, "static", "uploads")
    if os.path.isfile(os.path.join(bundled_uploads, filename)):
        return send_from_directory(bundled_uploads, filename)
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@app.route("/health")
def health_check():
    conn = get_db()
    conn.execute("SELECT 1").fetchone()
    conn.close()
    return jsonify(status="ok"), 200


init_db()

if __name__ == "__main__":
    port = safe_int(os.environ.get("PORT", 5000), default=5000, minimum=1, maximum=65535)
    host = os.environ.get("HOST", "0.0.0.0")
    app.run(host=host, port=port, debug=False)



