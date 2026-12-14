import hashlib
import hmac
import os
import secrets
import smtplib
import sqlite3
import time
import resend
from docx import Document
import io
import pymupdf
from gigachat import GigaChat
from dotenv import load_dotenv
from contextlib import contextmanager
from email.message import EmailMessage
from pathlib import Path
from werkzeug.middleware.proxy_fix import ProxyFix

from flask import Flask, jsonify, request, session, send_from_directory
from flask_cors import CORS
load_dotenv()

# Путь к базе данных рядом с app.py.
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "registry.db"

# В production обязательно задайте собственный секрет через переменную окружения.
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-secret")
CODE_LIFETIME_SECONDS = 10 * 60
MAX_CODE_ATTEMPTS = 5

app = Flask(__name__)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Для production на HTTPS установите SESSION_COOKIE_SECURE=1.
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "0") == "1",
    
)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)
# Важно для работы сессий на Render (HTTPS)
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Разрешаем запросы с локального XAMPP. При необходимости добавьте адрес
# вашего фронтенда в FRONTEND_ORIGINS, разделяя адреса запятыми.
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost,http://127.0.0.1,"
        "http://localhost:8080,http://127.0.0.1:8080",
    ).split(",")
    if origin.strip()
]

CORS(
    app,
    supports_credentials=True,
    origins=[
        "http://localhost",
        "http://127.0.0.1",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:8080",
        "http://127.0.0.1:8080"
    ]
)


@contextmanager
def get_db():
    """Открывает соединение с SQLite и гарантированно закрывает его."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    #Создаёт таблицы и добавляет тестовые адреса, если их ещё нет.
    test_emails = [
        "samirastas06@gmail.com",
        "alexsandra2014svz@yandex.ru",
        "liliiadukreeva@yandex.ru",
        "arinia1965@gmail.com",
        "alina.saveleva.29.28@gmail.com",
        "vika25k9m@gmail.com"
    ]

    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                email TEXT PRIMARY KEY
            )
            """
        )

        # Коды хранятся в виде хеша, а не открытым текстом.
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS login_codes (
                email TEXT PRIMARY KEY,
                code_hash TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL
            )
            """
        )

        conn.executemany(
            "INSERT OR IGNORE INTO students (email) VALUES (?)",
            [(email.strip().lower(),) for email in test_emails],
        )


def hash_code(email, code):
    """Создаёт хеш кода, привязанный к почте."""
    message = f"{email}:{code}".encode("utf-8")
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()


def send_login_code(email, code):
    """Отправляет код через HTTP API Resend (работает на Render Free)."""
    
    # Режим разработки для вывода в консоль
    if os.getenv("OTP_DEV_PRINT", "0") == "1":
        print(f"🔐 Код входа для {email}: {code}")
        return

    api_key = os.getenv("RESEND_API_KEY")
    if not api_key:
        raise RuntimeError("Не задан RESEND_API_KEY. Добавьте его в .env или на Render.")

    resend.api_key = api_key

    try:
        resend.Emails.send({
            "from": "onboarding@resend.dev",  # Тестовый отправитель Resend
            "to": email,
            "subject": "Код входа — Упроститель документов",
            "html": f"""
<div style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto; border: 1px solid #e5e6ef; border-radius: 10px; overflow: hidden;">
    <div style="background-color: #838BCC; color: white; padding: 20px; text-align: center;">
        <h2 style="margin: 0; font-size: 20px;">Упроститель документов</h2>
    </div>
    <div style="padding: 30px; background-color: #ffffff; color: #292B46;">
        <p style="font-size: 16px; margin-top: 0;">Здравствуйте!</p>
        <p style="font-size: 15px; color: #696B83;">Вы запросили код для входа в сервис «Упроститель». Ваш одноразовый код:</p>
        <div style="text-align: center; margin: 25px 0;">
            <span style="display: inline-block; background-color: #F8F9FA; border: 1px dashed #838BCC; border-radius: 8px; padding: 15px 30px; font-size: 28px; font-weight: bold; letter-spacing: 5px; color: #292B46;">
                {code}
            </span>
        </div>
        <p style="font-size: 14px; color: #696B83;">Код действует {CODE_LIFETIME_SECONDS // 60} минут. Никому его не сообщайте.</p>
        <p style="font-size: 14px; color: #696B83; margin-bottom: 0;">Если вы не запрашивали код, просто проигнорируйте это письмо.</p>
    </div>
    <div style="background-color: #F8F9FA; padding: 15px; text-align: center; font-size: 12px; color: #9294A5;">
        Это автоматическое письмо от сервиса «Упроститель». Отвечать на него не нужно.
    </div>
</div>
"""
        })
        print(f"✅ Письмо отправлено через Resend на {email}")
    except Exception as e:
        print(f"❌ Ошибка Resend: {e}")
        raise e

#чтение пдф файла 

def extract_text_from_pdf(file_bytes):
    """Извлекает весь текст из загруженного .pdf файла."""
    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        full_text = ""
        for page in doc:
            full_text += page.get_text(sort=True) + "\n"
        doc.close()
        return full_text
    except Exception as e:
        print(f"Ошибка чтения PDF: {e}")
        return None
def extract_text_from_docx(file_bytes):
    """Извлекает весь текст из загруженного .docx файла."""
    try:
        doc = Document(io.BytesIO(file_bytes))
        full_text = "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
        return full_text
    except Exception as e:
        print(f"Ошибка чтения DOCX: {e}")
        return None
    
def simplify_text_with_ai(original_text):
    """Отправляет текст в GigaChat и возвращает упрощенный вариант."""
    credentials = os.getenv("GIGACHAT_CREDENTIALS")
    
    if not credentials:
        return "Ошибка: не найден ключ GIGACHAT_CREDENTIALS в файле .env"

    try:
        with GigaChat(
            credentials=credentials,
            scope=os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
            model="GigaChat-3-Pro",
            ca_bundle_file="russian_trusted_root_ca.pem",
            base_url="https://api.giga.chat/v1"
        ) as client:
            #промт длы ии на упрощение текста
                        prompt = f"""Ты — экспертный помощник по адаптации любых текстов и документов. Твоя задача — сделать сложный текст понятным, сохранив 100% важной информации.

ПЕРЕД ОБРАБОТКОЙ ОПРЕДЕЛИ ТИП ДОКУМЕНТА:
- Если это ОФИЦИАЛЬНЫЙ ДОКУМЕНТ (приказ, распоряжение, положение): Выдай пошаговые инструкции, все сроки, требования и фамилии ответственных.
- Если это МАССОВОЕ СООБЩЕНИЕ (рассылка от деканата, новость, анонс): Выдели суть, расписание, дедлайны и ссылки, убери «воду».
- Если это УЧЕБНЫЙ МАТЕРИАЛ: Выдели главные тезисы и определения.

СТРОГИЕ ПРАВИЛА:
1. НЕ пиши фразы «в документе говорится...». Пиши сразу по делу (например: «Студентам необходимо сдать...»).
2. Сохрани ВСЕ ссылки (URL), email, номера телефонов, даты и время.
3. Разбивай информацию на короткие маркированные списки. Никаких сплошных абзацев.
4. Если в тексте есть важные предупреждения или правила поведения, обязательно вынеси их в «Важные замечания».

Выдай ответ СТРОГО в таком формате (Markdown):

### 📝 Краткая суть
(1-2 предложения: о чем этот текст и для кого он).

### 🎯 Что нужно сделать (План действий)
- (Перечисли все действия, которые должен совершить читатель: куда пойти, что заполнить, что сдать).
- (Если это просто новость, напиши, что нужно просто принять к сведению).

### 📋 Требования и условия (только если есть)
- (Если это конкурс/положение: кто может участвовать, какие документы нужны).
- (Если это приказ: конкретные обязанности).
- (Если ничего этого нет — напиши «Дополнительных требований нет»).

### ⚠️ Важные замечания и сроки
- (Все дедлайны, ссылки для подачи, контакты организаторов, предупреждения, призывы к активности).
                        {original_text}
"""
                        response = client.chat.create(prompt)
                        return response.messages[0].content[0].text
            
    except Exception as e:
        print(f"Ошибка GigaChat: {e}")
        return "Произошла ошибка при обработке текста нейросетью. Попробуйте позже."
    
@app.post("/check-student")
def check_student():
    """Проверяет адрес в реестре и отправляет одноразовый код."""
    init_db()
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()

    if not email:
        return jsonify(success=False, error="Введите почту."), 200
# для почты
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                email TEXT PRIMARY KEY
            )
        """)
        conn.execute("INSERT OR IGNORE INTO students (email) VALUES (?)", ("samirastas06@gmail.com",))
        
        student = conn.execute(
            "SELECT email FROM students WHERE email = ?",
            (email,),
        ).fetchone()

    if student is None:
        print(f"❌ Отказ: {email} нет в базе")
        return jsonify(
            success=False,
            error="Эта почта не найдена в реестре студентов или сотрудников АГУ.",
        ), 200

    # Генерируем ровно шесть цифр, включая возможные нули в начале.
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = int(time.time())

    # Сохраняем новый хеш и срок действия кода.
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO login_codes (email, code_hash, expires_at, attempts, created_at)
            VALUES (?, ?, ?, 0, ?)
            ON CONFLICT(email) DO UPDATE SET
                code_hash = excluded.code_hash,
                expires_at = excluded.expires_at,
                attempts = 0,
                created_at = excluded.created_at
            """,
            (
                email,
                hash_code(email, code),
                now + CODE_LIFETIME_SECONDS,
                now,
            ),
        )

    try:
        send_login_code(email, code)
    except Exception:
        # Не оставляем активный код, если письмо не удалось отправить.
        with get_db() as conn:
            conn.execute("DELETE FROM login_codes WHERE email = ?", (email,))

        app.logger.exception("Не удалось отправить код на %s", email)
        return jsonify(
            success=False,
            error="Не удалось отправить код. Попробуйте позже.",
        ), 503

    return jsonify(success=True), 200


@app.post("/verify-code")
def verify_code():
    """Проверяет одноразовый код и создаёт сессию пользователя."""
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    code = str(data.get("code", "")).strip()

    if not email or not code:
        return jsonify(success=False, error="Введите почту и код."), 400

    if len(code) != 6 or not code.isdigit():
        return jsonify(success=False, error="Код должен состоять из 6 цифр."), 400

    with get_db() as conn:
        saved_code = conn.execute(
            """
            SELECT code_hash, expires_at, attempts
            FROM login_codes
            WHERE email = ?
            """,
            (email,),
        ).fetchone()

        if saved_code is None:
            return jsonify(
                success=False,
                error="Код не найден. Запросите новый код.",
            ), 400

        if saved_code["expires_at"] < int(time.time()):
            conn.execute("DELETE FROM login_codes WHERE email = ?", (email,))
            return jsonify(
                success=False,
                error="Срок действия кода истёк. Запросите новый код.",
            ), 400

        if saved_code["attempts"] >= MAX_CODE_ATTEMPTS:
            conn.execute("DELETE FROM login_codes WHERE email = ?", (email,))
            return jsonify(
                success=False,
                error="Превышено число попыток. Запросите новый код.",
            ), 429

        submitted_hash = hash_code(email, code)

        if not hmac.compare_digest(saved_code["code_hash"], submitted_hash):
            conn.execute(
                "UPDATE login_codes SET attempts = attempts + 1 WHERE email = ?",
                (email,),
            )
            return jsonify(success=False, error="Неверный код."), 400

        # Одноразовый код удаляется после успешной проверки.
        conn.execute("DELETE FROM login_codes WHERE email = ?", (email,))

    # Сессия нужна, чтобы сервер мог распознавать вошедшего пользователя.
    session.clear()
    session["student_email"] = email

    return jsonify(success=True, email=email), 200

@app.route("/")
def index():
    """Отдает главную страницу (вход)."""
    return send_from_directory(BASE_DIR, "in_glavny_str.html")

@app.route("/<path:filename>")
def serve_static(filename):
    """Отдает все остальные файлы (стили, скрипты, страницы)."""
    return send_from_directory(BASE_DIR, filename)

#маршрут для вывода текста в окно ввода 
@app.post("/extract-text")
def extract_text():
    """Извлекает текст из загруженного файла для отображения в поле ввода."""
    if 'file' not in request.files:
        return jsonify(success=False, error="Файл не передан"), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify(success=False, error="Файл не выбран"), 400

    file_bytes = file.read()
    filename_lower = file.filename.lower()
    text = ""

    if filename_lower.endswith('.docx'):
        text = extract_text_from_docx(file_bytes) or ""
    elif filename_lower.endswith('.pdf'):
        text = extract_text_from_pdf(file_bytes) or ""
    elif filename_lower.endswith('.txt'):
        text = file_bytes.decode('utf-8', errors='ignore')
    else:
        return jsonify(success=False, error="Неподдерживаемый формат"), 400

    return jsonify(success=True, text=text), 200
#маршрут
@app.post("/simplify")
def simplify():
    """Упрощает текст (из поля ввода или из загруженного .docx файла)."""
    if "student_email" not in session:
        return jsonify(success=False, error="Сначала войдите в систему."), 401

    text = ""

    if 'file' in request.files:
        file = request.files['file']
        if file.filename == '':
            return jsonify(success=False, error="Файл не выбран."), 400
        
        file_bytes = file.read()
        filename_lower = file.filename.lower()
        
        # Обработка DOCX
        if filename_lower.endswith('.docx'):
            extracted = extract_text_from_docx(file_bytes)
            if extracted:
                text = extracted
            else:
                return jsonify(success=False, error="Не удалось прочитать текст из DOCX."), 400
                
        # Обработка PDF (НОВОЕ)
        elif filename_lower.endswith('.pdf'):
            extracted = extract_text_from_pdf(file_bytes)
            if extracted:
                text = extracted
            else:
                return jsonify(success=False, error="Не удалось прочитать текст из PDF. Возможно, файл состоит из картинок (сканов)."), 400
                
        else:
            return jsonify(success=False, error="Пока поддерживаются только файлы .docx и .pdf"), 400
    else:
        # Если файла нет, берем текст из JSON (как раньше)
        data = request.get_json(silent=True) or {}
        text = str(data.get("text", "")).strip()

    if not text:
        return jsonify(success=False, error="Передайте текст или загрузите файл."), 400

    # Вызываем нейросеть
    simplified_result = simplify_text_with_ai(text)
    
    return jsonify(
        result=simplified_result,
        source="gigachat",
    ), 200


@app.get("/me")
def me():
    email = session.get("student_email")

    if not email:
        return jsonify(
            success=False,
            error="Вы не авторизованы"
        ), 401

    return jsonify(
        success=True,
        email=email
    ), 200

@app.post("/logout")
def logout():
    session.clear()
    return jsonify(success=True), 200

init_db
if __name__ == "__main__":
    app.run(host="localhost", port=5000, debug=True)
