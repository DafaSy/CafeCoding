from flask import Flask, render_template, jsonify, request, redirect, url_for, flash
from pymongo import MongoClient
import jwt
from jwt.exceptions import ExpiredSignatureError
import datetime
import hashlib
import json
from flask import Flask, render_template, jsonify, request, redirect, url_for
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
from functools import wraps
from bson import ObjectId
import os
import pytz
from urllib.parse import parse_qs, urlparse
from os.path import join, dirname
from dotenv import load_dotenv


app = Flask(__name__)
dotenv_path = join(dirname(__file__), ".env")
load_dotenv(dotenv_path)

SECRET_KEY = os.getenv("SECRET_KEY")
ADMIN_KEY = os.environ.get("ADMIN_KEY")
MONGODB_URI = os.environ.get("MONGODB_URI")
DB_NAME = os.environ.get("DB_NAME")
missing_settings = [
    name
    for name, value in {
        "SECRET_KEY": SECRET_KEY,
        "ADMIN_KEY": ADMIN_KEY,
        "MONGODB_URI": MONGODB_URI,
        "DB_NAME": DB_NAME,
    }.items()
    if not value
]
if missing_settings:
    raise RuntimeError(
        "Konfigurasi belum lengkap. Salin .env.example menjadi .env lalu isi: "
        + ", ".join(missing_settings)
    )
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.config["UPLOAD_FOLDER"] = os.path.join(BASE_DIR, "static", "images")
app.secret_key = SECRET_KEY

client = MongoClient(MONGODB_URI)
db = client[DB_NAME]
TOKEN_KEY = "mytoken"


def ensure_legacy_course_outline(course):
    """Migrate legacy class lessons into the module-based curriculum once."""
    course_id = str(course.get("_id", ""))
    if not ObjectId.is_valid(course_id) or course.get("outline_initialized"):
        return

    if db.modules.count_documents({"class_id": course_id}):
        db.materi.update_one(
            {"_id": ObjectId(course_id)}, {"$set": {"outline_initialized": True}}
        )
        return

    lessons = []
    for index in range(1, 4):
        title = str(course.get(f"judul_kelas{index}") or "").strip()
        content = str(course.get(f"isi_kelas{index}") or "").strip()
        resource_url = str(course.get(f"url_kelas{index}") or "").strip()
        if not resource_url and index == 1:
            resource_url = str(course.get("referensi_url") or "").strip()
        if resource_url and not resource_url.startswith(("https://", "http://")):
            resource_url = ""
        if title:
            lessons.append(
                {
                    "title": title,
                    "content": content,
                    "resource_url": resource_url,
                    "is_preview": index == 1,
                    "order": index,
                }
            )

    if lessons:
        module = db.modules.insert_one(
            {
                "class_id": course_id,
                "title": "Mulai belajar",
                "description": "Fondasi utama sebelum melanjutkan ke materi dan praktik berikutnya.",
                "order": 1,
                "timestamp": datetime.now().timestamp(),
            }
        )
        module_id = str(module.inserted_id)
        for lesson in lessons:
            lesson.update(
                {
                    "class_id": course_id,
                    "module_id": module_id,
                    "timestamp": datetime.now().timestamp(),
                }
            )
        db.lessons.insert_many(lessons)

    db.materi.update_one(
        {"_id": ObjectId(course_id)}, {"$set": {"outline_initialized": True}}
    )


def normalize_cover_image_url(value):
    """Accept a public image URL, including common Google Drive share links."""
    value = str(value or "").strip()
    if not value or len(value) > 2048:
        return ""

    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""

    host = parsed.netloc.lower().split(":")[0]
    if host.endswith("drive.google.com"):
        path_parts = [part for part in parsed.path.split("/") if part]
        file_id = ""
        if len(path_parts) >= 3 and path_parts[0] == "file" and path_parts[1] == "d":
            file_id = path_parts[2]
        else:
            file_id = parse_qs(parsed.query).get("id", [""])[0]
        if file_id:
            return f"https://drive.google.com/uc?export=view&id={file_id}"
        return ""

    if host.endswith("google.com") and parsed.path == "/imgres":
        image_url = parse_qs(parsed.query).get("imgurl", [""])[0]
        return normalize_cover_image_url(image_url) if image_url and image_url != value else ""

    return value


def normalize_video_source(value):
    value = str(value or "").strip()
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None

    host = parsed.netloc.lower().split(":")[0]
    if host.endswith("drive.google.com"):
        path_parts = [part for part in parsed.path.split("/") if part]
        file_id = ""
        if len(path_parts) >= 3 and path_parts[0] == "file" and path_parts[1] == "d":
            file_id = path_parts[2]
        else:
            file_id = parse_qs(parsed.query).get("id", [""])[0]
        if file_id:
            return {
                "media_type": "embed",
                "url": value,
                "embed_url": f"https://drive.google.com/file/d/{file_id}/preview",
            }

    video_id = ""
    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif host.endswith("youtube.com"):
        if parsed.path.startswith("/embed/"):
            video_id = parsed.path.split("/")[2] if len(parsed.path.split("/")) > 2 else ""
        else:
            video_id = parse_qs(parsed.query).get("v", [""])[0]
    if video_id and all(char.isalnum() or char in "_-" for char in video_id):
        return {"media_type": "youtube", "url": value, "embed_url": f"https://www.youtube-nocookie.com/embed/{video_id}"}

    extension = parsed.path.rsplit(".", 1)[-1].lower() if "." in parsed.path else ""
    if extension in {"mp4", "webm", "ogg"}:
        return {"media_type": "video", "url": value}
    return {"media_type": "link", "url": value}


def parse_lesson_blocks(raw_blocks):
    """Validate JSON content blocks submitted by the curriculum builder."""
    if not raw_blocks:
        return []
    try:
        blocks = json.loads(raw_blocks)
    except (TypeError, ValueError) as error:
        raise ValueError("Struktur section materi tidak valid.") from error
    if not isinstance(blocks, list) or len(blocks) > 24:
        raise ValueError("Materi maksimal memiliki 24 section.")

    normalized_blocks = []
    text_types = {"heading", "subheading", "text"}
    allowed_languages = {"html", "css", "javascript", "json", "python", "other"}
    for block in blocks:
        if not isinstance(block, dict):
            continue
        block_type = str(block.get("type", "")).strip().lower()
        if block_type in text_types:
            content = str(block.get("content", "")).strip()
            if content:
                normalized_blocks.append({"type": block_type, "content": content[:6000]})
        elif block_type == "image":
            url = normalize_cover_image_url(block.get("url", ""))
            if not url:
                raise ValueError("Link gambar pada section harus berupa URL publik yang valid.")
            normalized_blocks.append(
                {
                    "type": "image",
                    "url": url,
                    "caption": str(block.get("caption", "")).strip()[:500],
                }
            )
        elif block_type == "video":
            source = normalize_video_source(block.get("url", ""))
            if not source:
                raise ValueError("Link video pada section harus diawali http:// atau https://.")
            normalized_blocks.append(
                {
                    "type": "video",
                    **source,
                    "caption": str(block.get("caption", "")).strip()[:500],
                }
            )
        elif block_type == "code":
            code = str(block.get("code", ""))
            if code.strip():
                language = str(block.get("language", "other")).lower()
                normalized_blocks.append(
                    {
                        "type": "code",
                        "language": language if language in allowed_languages else "other",
                        "title": str(block.get("title", "")).strip()[:160],
                        "code": code[:16000],
                    }
                )
    return normalized_blocks


def is_transaction_approved(value):
    return value is True or str(value or "").lower() in {"true", "approved", "success"}


def transaction_status(value):
    """Normalize legacy transaction values for presentation and access checks."""
    if is_transaction_approved(value):
        return "approved"
    if str(value or "").lower() in {"declined", "rejected", "cancelled", "canceled"}:
        return "declined"
    return "pending"


def user_can_access_course(user_info, username, course_id):
    if user_info.get("role") == "admin":
        return True
    return any(
        str(transaction.get("class_id")) == str(course_id)
        and is_transaction_approved(transaction.get("status"))
        for transaction in db.transactions.find({"user_id": username})
    )


# untuk menentukan laman admin
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token_receive = request.cookies.get("mytoken")
        if token_receive is not None:
            try:
                payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
                if payload["role"] == "admin":
                    return f(*args, **kwargs)
                else:
                    return redirect(
                        url_for("home", msg="Only admin can access this page")
                    )
            except (jwt.ExpiredSignatureError, jwt.DecodeError):
                return redirect(
                    url_for("login", msg="Your token is invalid or has expired")
                )
        else:
            return redirect(url_for("login", msg="Please login to view this page"))

    return decorated_function


@app.route("/")
def home():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
        else:
            user_info = None

        articles = db.articles.find().sort("tanggal", -1).limit(3)

        return render_template("Myhome.html", user_info=user_info)

    except jwt.ExpiredSignatureError:
        return render_template("Myhome.html")


@app.route("/about")
def about():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
        else:
            user_info = None

        articles = db.articles.find().sort("tanggal", -1).limit(3)

        return render_template("AboutNew.html", user_info=user_info)

    except jwt.ExpiredSignatureError:
        return render_template("Myhome.html")


@app.route("/mentor")
def mentor():
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return redirect(url_for("login"))

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info:
            return redirect(url_for("login"))

        mentors = db.mentor.find().sort("timestamp", -1)
        return render_template("MyMentor.html", mentors=mentors, user_info=user_info)
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/mentor_kami", methods=["GET", "POST"])
@admin_required
def mentor_kami():
    try:
        if request.method != "POST":
            return redirect(url_for("mentor"))

        mentor_name = request.form.get("name", "").strip()
        mentor_description = request.form.get("description", "").strip()
        mentor_file = request.files.get("file")
        photo_url_input = request.form.get("photo_url", "").strip()
        photo_url = normalize_cover_image_url(photo_url_input)
        if not mentor_name or not mentor_description or not (
            (mentor_file and mentor_file.filename) or photo_url
        ):
            flash("Nama, deskripsi, dan salah satu foto mentor wajib diisi.", "error")
            return redirect(url_for("mentor"))
        if photo_url_input and not photo_url:
            flash("Link foto mentor harus berupa URL publik yang valid.", "error")
            return redirect(url_for("mentor"))

        filename = ""
        if mentor_file and mentor_file.filename:
            filename = secure_filename(mentor_file.filename)
            allowed_extensions = {"png", "jpg", "jpeg", "webp", "gif"}
            if not filename or "." not in filename or filename.rsplit(".", 1)[1].lower() not in allowed_extensions:
                flash("Gunakan foto PNG, JPG, JPEG, WEBP, atau GIF.", "error")
                return redirect(url_for("mentor"))
            filename = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{filename}"

        timezone = pytz.timezone("Asia/Jakarta")
        current_datetime = datetime.now(timezone)
        if mentor_file and mentor_file.filename:
            mentor_file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
        db.mentor.insert_one(
            {
                "name": mentor_name,
                "file": filename,
                "photo_url": photo_url,
                "description": mentor_description,
                "tanggal_kirim": current_datetime.strftime("%d/%m/%y - %H:%M"),
                "timestamp": current_datetime.timestamp(),
            }
        )
        return redirect(url_for("mentor"))

    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/mentor/<mentor_id>/edit", methods=["POST"])
@admin_required
def edit_mentor(mentor_id):
    try:
        mentor_data = db.mentor.find_one({"_id": ObjectId(mentor_id)})
    except Exception:
        mentor_data = None
    if not mentor_data:
        flash("Mentor tidak ditemukan.", "error")
        return redirect(url_for("mentor"))

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    photo_url_input = request.form.get("photo_url", "").strip()
    photo_url = normalize_cover_image_url(photo_url_input)
    mentor_file = request.files.get("file")
    if not name or not description:
        flash("Nama dan deskripsi mentor wajib diisi.", "error")
        return redirect(url_for("mentor"))
    if photo_url_input and not photo_url:
        flash("Link foto mentor harus berupa URL publik yang valid.", "error")
        return redirect(url_for("mentor"))

    updates = {"name": name, "description": description, "updated_at": datetime.now()}
    if photo_url:
        updates["photo_url"] = photo_url
    elif request.form.get("remove_photo_url") == "on":
        updates["photo_url"] = ""

    if mentor_file and mentor_file.filename:
        filename = secure_filename(mentor_file.filename)
        allowed_extensions = {"png", "jpg", "jpeg", "webp", "gif"}
        if not filename or "." not in filename or filename.rsplit(".", 1)[1].lower() not in allowed_extensions:
            flash("Gunakan foto PNG, JPG, JPEG, WEBP, atau GIF.", "error")
            return redirect(url_for("mentor"))
        filename = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{filename}"
        mentor_file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
        updates["file"] = filename
        updates["photo_url"] = ""

    db.mentor.update_one({"_id": mentor_data["_id"]}, {"$set": updates})
    flash("Data mentor berhasil diperbarui.", "success")
    return redirect(url_for("mentor"))


@app.route("/administrator/forum")
@admin_required
def admin_forum():
    forums = db.forums.find()
    return render_template("administrator/forum.html", forums=forums)


@app.route("/administrator/dashboard/<username>")
@admin_required
def admin_home(username):
    token_receive = request.cookies.get("mytoken")
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        if username != payload["id"]:
            return redirect(url_for("admin_home", username=payload["id"]))

        user_info = db.user.find_one({"username": payload["id"]})
        if user_info is None:
            return redirect(url_for("login", msg="User not found"))

        def format_price(value):
            digits = "".join(char for char in str(value or "0") if char.isdigit())
            return f"{int(digits or 0):,}".replace(",", ".")

        all_transactions = list(db.transactions.find())
        pending_transaction_count = sum(
            1
            for transaction in all_transactions
            if transaction_status(transaction.get("status")) == "pending"
        )
        recent_transactions = list(db.transactions.find().sort("transaction_date", -1).limit(6))
        for transaction in recent_transactions:
            transaction["price_display"] = format_price(transaction.get("price"))
            transaction["date_display"] = (
                transaction["transaction_date"].strftime("%d %b %Y")
                if hasattr(transaction.get("transaction_date"), "strftime")
                else "-"
            )
            transaction["status_key"] = transaction_status(transaction.get("status"))
            transaction["customer"] = db.user.find_one({"username": transaction.get("user_id")}) or {}

        recent_contacts = list(db.hubungi.find().sort("timestamp", -1).limit(5))
        total_members = db.user.count_documents({"role": "member"})
        total_classes = db.materi.count_documents({})
        total_modules = db.modules.count_documents({})
        total_contacts = db.hubungi.count_documents({})
        total_posts = db.forum.count_documents({})
        dashboard_metrics = [
            {"label": "Anggota", "value": total_members, "color": "#5b9dff"},
            {"label": "Kelas", "value": total_classes, "color": "#8c63e7"},
            {"label": "Modul", "value": total_modules, "color": "#2ab7c7"},
            {"label": "Menunggu", "value": pending_transaction_count, "color": "#e7a13d"},
            {"label": "Komunitas", "value": total_posts, "color": "#35aa78"},
            {"label": "Pesan", "value": total_contacts, "color": "#df6c85"},
        ]
        return render_template(
            "administrator/dashboardAdmin.html",
            user_info=user_info,
            total_members=total_members,
            total_classes=total_classes,
            total_modules=total_modules,
            pending_transaction_count=pending_transaction_count,
            total_contacts=total_contacts,
            total_posts=total_posts,
            recent_transactions=recent_transactions,
            recent_contacts=recent_contacts,
            dashboard_metrics=dashboard_metrics,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/administrator/hubungi/<username>")
@admin_required
def admin_hubungi(username):
    token_receive = request.cookies.get("mytoken")
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        if username != payload["id"]:
            return redirect(url_for("admin_hubungi", username=payload["id"]))

        user_info = db.user.find_one({"username": payload["id"]})
        if user_info is None:
            return redirect(url_for("login"))

        contacts_per_page = 10
        total_contacts = db.hubungi.count_documents({})
        total_pages = max(1, (total_contacts + contacts_per_page - 1) // contacts_per_page)
        page = max(1, min(request.args.get("page", 1, type=int), total_pages))
        contacts = list(
            db.hubungi.find()
            .sort("timestamp", -1)
            .skip((page - 1) * contacts_per_page)
            .limit(contacts_per_page)
        )

        jakarta = pytz.timezone("Asia/Jakarta")
        for contact in contacts:
            contact["message_preview"] = " ".join(str(contact.get("pesan", "")).split())
            contact["initial"] = str(contact.get("nama_lengkap") or "?")[0].upper()
            try:
                sent_at = datetime.fromtimestamp(float(contact.get("timestamp", 0)), jakarta)
                contact["date_display"] = sent_at.strftime("%d %b %Y, %H:%M")
                contact["is_today"] = sent_at.date() == datetime.now(jakarta).date()
            except (TypeError, ValueError, OSError, OverflowError):
                contact["date_display"] = contact.get("tanggal_kirim", "Waktu tidak tersedia")
                contact["is_today"] = False

        week_ago = (datetime.now(jakarta) - timedelta(days=7)).timestamp()
        recent_contact_count = db.hubungi.count_documents({"timestamp": {"$gte": week_ago}})
        return render_template(
            "administrator/hubungi.html",
            user_info=user_info,
            contacts=contacts,
            page=page,
            total_pages=total_pages,
            total_contacts=total_contacts,
            recent_contact_count=recent_contact_count,
            contacts_per_page=contacts_per_page,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


# regis admin
@app.route("/admin_reg")
def admin_register():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
            if user_info:
                # Jika pengguna sudah login, arahkan ke halaman lain
                return redirect(url_for("home"))

        # Jika pengguna belum login, tampilkan halaman registrasi admin
        return render_template("admin_register.html")

    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return render_template("admin_register.html")


# admin login
@app.route("/admin_signup", methods=["POST"])
def admin_signup():
    username_receive = request.form["username"]
    nama_receive = request.form["nama_lengkap"]
    pw_receive = request.form["password"]
    pw_hash = hashlib.sha256(pw_receive.encode("utf-8")).hexdigest()
    adminkey_receive = request.form["admin_key"]
    user_exists = bool(db.user.find_one({"username": username_receive}))
    if user_exists:
        return jsonify(
            {
                "result": "error_uname",
                "msg": f"An account with username {username_receive} is already exists. Please Login!",
            }
        )
    elif adminkey_receive != ADMIN_KEY:
        return jsonify(
            {"result": "error_akey", "msg": f"Admin key yang anda masukkan salah!"}
        )
    else:
        doc = {
            "username": username_receive,
            "name": nama_receive,
            "password": pw_hash,
            "profile_pic_real": "profile_pics/profile_placeholder.png",
            "profile_info": "",
            "role": "admin",
        }
        db.user.insert_one(doc)
        return jsonify({"result": "success"})


# user regis
@app.route("/user_signup", methods=["POST"])
def user_signup():
    username_receive = request.form["username"]
    nama_receive = request.form["nama_lengkap"]
    pw_receive = request.form["password"]
    pw_hash = hashlib.sha256(pw_receive.encode("utf-8")).hexdigest()

    user_exists = bool(db.user.find_one({"username": username_receive}))
    if user_exists:
        return jsonify(
            {
                "result": "error_uname",
                "msg": f"An account with username {username_receive} is already exists. Please Login!",
            }
        )
    else:
        doc = {
            "username": username_receive,
            "name": nama_receive,
            "password": pw_hash,
            "profile_pic_real": "profile_pics/profile_placeholder.png",
            "profile_info": "",
            "role": "member",
        }
        db.user.insert_one(doc)
        return jsonify({"result": "success"})


# user login
@app.route("/sign_in", methods=["POST"])
def sign_in():
    # Sign in
    username_receive = request.form["username_give"]
    password_receive = request.form["password_give"]
    pw_hash = hashlib.sha256(password_receive.encode("utf-8")).hexdigest()
    result = db.user.find_one(
        {
            "username": username_receive,
            "password": pw_hash,
        }
    )
    print(result)
    if result:
        payload = {
            "id": username_receive,
            # the token will be valid for 24 hours
            "exp": datetime.utcnow() + timedelta(seconds=60 * 60 * 24),
            "role": result["role"],
        }
        print(payload)
        token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")

        return jsonify(
            {
                "result": "success",
                "token": token,
            }
        )
    # Let's also handle the case where the id and
    # password combination cannot be found
    else:
        return jsonify(
            {
                "result": "fail",
                "msg": "Kami tidak dapat menemukan pengguna dengan kombinasi username/password tersebut.",
            }
        )


@app.route("/login")
def login():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
            if user_info:
                return redirect(url_for("home"))

        return render_template("login.html")

    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return render_template("login.html")


@app.route("/user_count", methods=["GET"])
def user_count():
    user_count = db.user.count_documents({})
    return jsonify({"user_count": user_count})


@app.route("/user_transaksi", methods=["GET"])
def user_transaksi():
    user_transaksi = db.transactions.count_documents({})
    return jsonify({"user_transaksi": user_transaksi})


@app.route("/administrator/materi")
@admin_required
def admin_kelas():
    return redirect(url_for("materi", manage="1"))


@app.route("/hubungi_kami", methods=["GET", "POST"])
def hubungi():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
        else:
            user_info = None

        if request.method == "POST":
            nama_lengkap = request.form["nama_lengkap"]
            email = request.form["email"]
            pesan = request.form["message"]
            topic = request.form.get("topic", "").strip()
            timezone = pytz.timezone("Asia/Jakarta")
            current_datetime = datetime.now(timezone)
            tanggal_kirim = current_datetime.strftime("%d/%m/%y - %H:%M")
            timestamp = current_datetime.timestamp()
            doc = {
                "nama_lengkap": nama_lengkap,
                "email": email,
                "pesan": pesan,
                "topic": topic,
                "tanggal_kirim": tanggal_kirim,
                "timestamp": timestamp,
            }
            db.hubungi.insert_one(doc)
            return jsonify({"msg": "Pesan Anda Berhasil Dikirim"})
        else:
            return render_template("hubungiNEW.html", user_info=user_info)
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("home"))


def build_profile_update(username):
    """Validate the editable profile fields shared by member and admin settings."""
    name = request.form.get("name_give", "").strip()
    email = request.form.get("email_give", "").strip().lower()
    profile_info = request.form.get("profile_info_give", "").strip()
    if len(name) < 2 or len(name) > 80:
        raise ValueError("Nama profil harus terdiri dari 2 sampai 80 karakter.")
    if email and ("@" not in email or len(email) > 160):
        raise ValueError("Masukkan alamat email yang valid.")
    if len(profile_info) > 500:
        raise ValueError("Bio profil maksimal 500 karakter.")

    document = {"name": name, "email": email, "profile_info": profile_info}
    uploaded_file = request.files.get("file_give")
    if uploaded_file and uploaded_file.filename:
        filename = secure_filename(uploaded_file.filename)
        extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if extension not in {"jpg", "jpeg", "png", "webp", "gif"}:
            raise ValueError("Foto profil harus berformat JPG, PNG, WEBP, atau GIF.")
        safe_username = secure_filename(username) or "user"
        file_path = f"profile_pics/profile-{safe_username}.{extension}"
        uploaded_file.save(os.path.join(BASE_DIR, "static", file_path))
        document.update({"profile_pic": filename, "profile_pic_real": file_path})
    return document


@app.route("/profil/<username>")
def user(username):
    token_receive = request.cookies.get(TOKEN_KEY)
    if not token_receive:
        return redirect(url_for("login"))
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        if username != payload["id"]:
            return redirect(url_for("user", username=payload["id"]))
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info:
            return redirect(url_for("login"))
        profile_stats = {
            "purchases": db.transactions.count_documents({"user_id": payload["id"]}),
            "forum_posts": db.forum.count_documents({"username": payload["id"]}),
        }
        return render_template(
            "profile_mem.html",
            user_info=user_info,
            user_data=user_info,
            status=True,
            profile_stats=profile_stats,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/update_user", methods=["POST"])
def save_user():
    token_receive = request.cookies.get(TOKEN_KEY)
    if not token_receive:
        return jsonify({"result": "error", "msg": "Silakan masuk kembali."}), 401
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        document = build_profile_update(payload["id"])
        db.user.update_one({"username": payload["id"]}, {"$set": document})
        return jsonify({"result": "success", "msg": "Pengaturan profil berhasil disimpan."})
    except ValueError as error:
        return jsonify({"result": "error", "msg": str(error)}), 400
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return jsonify({"result": "error", "msg": "Sesi telah berakhir."}), 401


@app.route("/forum/<username>", methods=["GET", "POST"])
def forum(username):
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return redirect(url_for("login"))

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info:
            return redirect(url_for("login"))
        if username != payload["id"]:
            return redirect(url_for("forum", username=payload["id"]))

        if request.method == "POST":
            konten = request.form.get("konten", "").strip()
            if not konten:
                return jsonify({"success": False, "msg": "Isi postingan tidak boleh kosong."}), 400
            if len(konten) > 2000:
                return jsonify({"success": False, "msg": "Postingan maksimal 2.000 karakter."}), 400

            timezone = pytz.timezone("Asia/Jakarta")
            current_datetime = datetime.now(timezone)
            post_date = current_datetime.strftime("%d/%m/%y - %H:%M")
            timestamp = current_datetime.timestamp()

            doc = {
                "username": user_info["username"],
                "nama_lengkap": user_info.get("name", user_info["username"]),
                "foto_profil": user_info.get("profile_pic_real") or "profile_pics/profile_placeholder.png",
                "role": user_info["role"],
                "konten": konten,
                "post_data": post_date,
                "isCompleted": "false",
                "timestamp": timestamp,
                "likes": 0,
                "liked_by": [],
                "comments": [],
            }
            result = db.forum.insert_one(doc)
            return jsonify({"success": True, "msg": "Postingan berhasil dibagikan.", "post_id": str(result.inserted_id)})

        forums = list(db.forum.find().sort("timestamp", -1))
        total_comments = 0
        for post in forums:
            post["_id"] = str(post["_id"])
            post["comments"] = post.get("comments", [])
            post["likes"] = max(int(post.get("likes", 0)), 0)
            post["is_liked"] = payload["id"] in post.get("liked_by", [])
            total_comments += len(post["comments"])

        return render_template(
            "forum.html",
            user_info=user_info,
            forums=forums,
            total_comments=total_comments,
        )

    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/forum/<username>/comment", methods=["GET", "POST"])
def forum_comment(username):
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return jsonify({"success": False, "msg": "Silakan login terlebih dahulu."}), 401

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info:
            return jsonify({"success": False, "msg": "Pengguna tidak ditemukan."}), 401
        if username != payload["id"]:
            return jsonify({"success": False, "msg": "URL forum tidak sesuai akun aktif."}), 403

        if request.method == "POST":
            konten = request.form.get("konten", "").strip()
            post_id = request.form.get("post_id", "")
            if not konten:
                return jsonify({"success": False, "msg": "Komentar tidak boleh kosong."}), 400
            if len(konten) > 1000:
                return jsonify({"success": False, "msg": "Komentar maksimal 1.000 karakter."}), 400

            try:
                post_object_id = ObjectId(post_id)
            except Exception:
                return jsonify({"success": False, "msg": "Postingan tidak valid."}), 400

            if not db.forum.find_one({"_id": post_object_id}):
                return jsonify({"success": False, "msg": "Postingan tidak ditemukan."}), 404

            timezone = pytz.timezone("Asia/Jakarta")
            current_datetime = datetime.now(timezone)
            post_date = current_datetime.strftime("%d/%m/%y - %H:%M")
            timestamp = current_datetime.timestamp()
            comment = {
                "username": user_info["username"],
                "konten": konten,
                "timestamp": timestamp,
                "foto_profil": user_info.get("profile_pic_real") or "profile_pics/profile_placeholder.png",
                "role": user_info["role"],
                "post_data": post_date,
            }
            db.forum.update_one(
                {"_id": post_object_id},
                {"$push": {"comments": comment}},
            )

            return jsonify({"success": True, "msg": "Komentar berhasil ditambahkan.", "comment": comment})

        return redirect(url_for("forum", username=payload["id"]))

    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/administrator/profile/<username>")
@admin_required
def admin(username):
    token_receive = request.cookies.get(TOKEN_KEY)
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        if username != payload["id"]:
            return redirect(url_for("admin", username=payload["id"]))
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info:
            return redirect(url_for("login"))
        profile_stats = {
            "purchases": db.transactions.count_documents({}),
            "forum_posts": db.forum.count_documents({"username": payload["id"]}),
        }
        return render_template(
            "profile_mem.html",
            is_admin=True,
            user_info=user_info,
            user_data=user_info,
            status=True,
            profile_stats=profile_stats,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/update_admin", methods=["POST"])
@admin_required
def save_img():
    token_receive = request.cookies.get(TOKEN_KEY)
    if not token_receive:
        return jsonify({"result": "error", "msg": "Silakan masuk kembali."}), 401
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        document = build_profile_update(payload["id"])
        db.user.update_one({"username": payload["id"]}, {"$set": document})
        return jsonify({"result": "success", "msg": "Pengaturan profil berhasil disimpan."})
    except ValueError as error:
        return jsonify({"result": "error", "msg": str(error)}), 400
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return jsonify({"result": "error", "msg": "Sesi telah berakhir."}), 401


@app.route("/fetch_notifications", methods=["GET"])
def fetch_notifications():
    try:
        # Implement your logic to fetch notification counts
        contact_count = db.hubungi.count_documents({})
        new_user_count = db.user.count_documents({"role": "member"})

        return jsonify(
            {"contact_count": contact_count, "new_user_count": new_user_count}
        )

    except Exception as e:
        # Handle exceptions as needed
        return jsonify({"error": str(e)})


# Logic to fetch detailed notifications
@app.route("/get_notifications", methods=["GET"])
def get_notifications():
    try:
        # Implement your logic to fetch detailed notifications
        # For example, fetch the latest contact messages or new user registrations
        contact_messages = list(db.hubungi.find().sort("timestamp", -1).limit(5))
        new_users = list(
            db.user.find({"role": "member"}).sort("timestamp", -1).limit(5)
        )

        # Create a list of notification messages
        notifications = []
        for message in contact_messages:
            notifications.append(f"New contact message from {message['nama_lengkap']}")
        for user in new_users:
            notifications.append(f"New user registered: {user['name']}")

        return jsonify(notifications)
    except Exception as e:
        # Handle exceptions as needed
        return jsonify({"error": str(e)})


@app.route("/temp")
def temp():
    return render_template("template.html")


@app.route("/materi")
def materi():
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return redirect(url_for("login"))

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info:
            return redirect(url_for("login"))

        # Kelas contoh pertama untuk katalog baru. Penanda ini membuat seed
        # hanya berjalan sekali, sehingga admin tetap dapat menghapusnya nanti.
        seed_result = db.app_settings.update_one(
            {"key": "materi_catalog_seeded"},
            {"$setOnInsert": {"key": "materi_catalog_seeded", "created_at": datetime.now()}},
            upsert=True,
        )
        if seed_result.upserted_id:
            db.materi.update_one(
                {"slug": "belajar-dasar-javascript"},
                {
                    "$setOnInsert": {
                        "slug": "belajar-dasar-javascript",
                        "nama_kelas": "Belajar Dasar JavaScript",
                        "category": "Front-end",
                        "gambar_kelas": "Belajar_JavaScript.png",
                        "deskripsi_kelas": "Pelajari fondasi JavaScript untuk membuat halaman web lebih interaktif, dari sintaks dasar sampai logika program dan proyek kecil.",
                        "harga_kelas": "0",
                        "tags": ["JavaScript", "Pemula", "Web development"],
                        "referensi_url": "https://www.dicoding.com/blog/apa-itu-javascript-fungsi-dan-contohnya/",
                        "judul_kelas1": "Pengenalan JavaScript",
                        "judul_kelas2": "Dasar sintaks dan logika",
                        "judul_kelas3": "Proyek web interaktif",
                        "isi_kelas1": "Memahami peran JavaScript pada web modern.",
                        "isi_kelas2": "Berlatih variabel, kondisi, fungsi, dan DOM.",
                        "isi_kelas3": "Menyatukan konsep dalam proyek kecil.",
                        "url_kelas1": "",
                        "url_kelas2": "",
                        "url_kelas3": "",
                    }
                },
                upsert=True,
            )

        transactions = list(db.transactions.find({"user_id": payload["id"]}))
        owned_class_ids = {
            str(transaction.get("class_id"))
            for transaction in transactions
            if is_transaction_approved(transaction.get("status"))
        }
        pending_class_ids = {
            str(transaction.get("class_id"))
            for transaction in transactions
            if transaction_status(transaction.get("status")) == "pending"
        }
        classes = list(db.materi.find().sort("nama_kelas", 1))
        categories = []

        for course in classes:
            course["_id"] = str(course["_id"])
            course["is_owned"] = course["_id"] in owned_class_ids
            course["is_pending"] = course["_id"] in pending_class_ids
            tags = course.get("tags", [])
            if isinstance(tags, str):
                tags = [tag.strip() for tag in tags.split(",") if tag.strip()]
            course["tags"] = tags or [course.get("category", "Kelas"), "Cafe Coding"]

            price_digits = "".join(char for char in str(course.get("harga_kelas", "0")) if char.isdigit())
            course["harga_display"] = f"{int(price_digits or 0):,}".replace(",", ".")

            category = course.get("category", "Lainnya")
            if category not in categories:
                categories.append(category)

        owned_courses = [course for course in classes if course["is_owned"]]

        return render_template(
            "CLASSBARU.html",
            classes=classes,
            owned_courses=owned_courses,
            categories=categories,
            owned_class_ids=owned_class_ids,
            pending_class_ids=pending_class_ids,
            user_info=user_info,
            show_manager=request.args.get("manage") == "1",
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/tambah_kelas", methods=["POST"])
@admin_required
def tambah_kelas():
    try:
        nama_kelas = request.form.get("nama_kelas", "").strip()
        category = request.form.get("category", "").strip()
        deskripsi_kelas = request.form.get("deskripsi_kelas", "").strip()
        harga_kelas = request.form.get("harga_kelas", "0").strip()
        tags = [tag.strip() for tag in request.form.get("tags", "").split(",") if tag.strip()]
        referensi_url = request.form.get("referensi_url", "").strip()
        gambar_kelas = request.files.get("gambar_kelas")
        cover_image_input = request.form.get("cover_image_url", "").strip()
        cover_image_url = normalize_cover_image_url(cover_image_input)

        if cover_image_input and not cover_image_url:
            flash("Link cover harus berupa URL publik yang diawali http:// atau https://.", "error")
            return redirect(url_for("materi", manage="1"))

        if not nama_kelas or not category or not deskripsi_kelas or not (
            (gambar_kelas and gambar_kelas.filename) or cover_image_url
        ):
            flash("Nama, kategori, deskripsi, dan salah satu gambar cover wajib diisi.", "error")
            return redirect(url_for("materi", manage="1"))

        if referensi_url and not referensi_url.startswith(("https://", "http://")):
            flash("Link referensi harus diawali http:// atau https://.", "error")
            return redirect(url_for("materi", manage="1"))

        unique_filename = ""
        if gambar_kelas and gambar_kelas.filename:
            filename = secure_filename(gambar_kelas.filename)
            allowed_extensions = {"png", "jpg", "jpeg", "webp", "gif"}
            if not filename or "." not in filename or filename.rsplit(".", 1)[1].lower() not in allowed_extensions:
                flash("Gunakan gambar PNG, JPG, JPEG, WEBP, atau GIF.", "error")
                return redirect(url_for("materi", manage="1"))

            unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{filename}"
            gambar_kelas.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_filename))

        course_data = {
            "nama_kelas": nama_kelas,
            "category": category,
            "gambar_kelas": unique_filename,
            "cover_image_url": cover_image_url,
            "deskripsi_kelas": deskripsi_kelas,
            "harga_kelas": harga_kelas,
            "tags": tags or [category, "Cafe Coding"],
            "referensi_url": referensi_url,
            "judul_kelas1": request.form.get("judul_kelas1", "Pengenalan kelas").strip(),
            "judul_kelas2": request.form.get("judul_kelas2", "Latihan inti").strip(),
            "judul_kelas3": request.form.get("judul_kelas3", "Proyek praktik").strip(),
            "isi_kelas1": request.form.get("isi_kelas1", "").strip(),
            "isi_kelas2": request.form.get("isi_kelas2", "").strip(),
            "isi_kelas3": request.form.get("isi_kelas3", "").strip(),
            "url_kelas1": request.form.get("url_kelas1", "").strip(),
            "url_kelas2": request.form.get("url_kelas2", "").strip(),
            "url_kelas3": request.form.get("url_kelas3", "").strip(),
        }
        created_course = db.materi.insert_one(course_data)
        course_data["_id"] = created_course.inserted_id
        ensure_legacy_course_outline(course_data)
        flash("Kelas baru berhasil ditambahkan ke katalog.", "success")
        return redirect(url_for("materi", manage="1"))
    except Exception:
        app.logger.exception("Gagal menambahkan kelas")
        flash("Kelas belum dapat ditambahkan. Periksa kembali data dan gambar.", "error")
        return redirect(url_for("materi", manage="1"))


@app.route("/kelas/<class_id>/edit", methods=["POST"])
@admin_required
def edit_class(class_id):
    try:
        course = db.materi.find_one({"_id": ObjectId(class_id)})
    except Exception:
        course = None
    if not course:
        flash("Kelas tidak ditemukan.", "error")
        return redirect(url_for("materi", manage="1"))

    nama_kelas = request.form.get("nama_kelas", "").strip()
    category = request.form.get("category", "").strip()
    deskripsi_kelas = request.form.get("deskripsi_kelas", "").strip()
    harga_kelas = request.form.get("harga_kelas", "0").strip()
    tags = [tag.strip() for tag in request.form.get("tags", "").split(",") if tag.strip()]
    referensi_url = request.form.get("referensi_url", "").strip()
    cover_image_input = request.form.get("cover_image_url", "").strip()
    cover_image_url = normalize_cover_image_url(cover_image_input)
    gambar_kelas = request.files.get("gambar_kelas")

    if not nama_kelas or not category or not deskripsi_kelas:
        flash("Nama, kategori, dan deskripsi kelas wajib diisi.", "error")
        return redirect(url_for("materi", manage="1"))
    if referensi_url and not referensi_url.startswith(("https://", "http://")):
        flash("Link referensi harus diawali http:// atau https://.", "error")
        return redirect(url_for("materi", manage="1"))
    if cover_image_input and not cover_image_url:
        flash("Link cover harus berupa URL publik yang valid.", "error")
        return redirect(url_for("materi", manage="1"))

    updates = {
        "nama_kelas": nama_kelas,
        "category": category,
        "deskripsi_kelas": deskripsi_kelas,
        "harga_kelas": harga_kelas,
        "tags": tags or [category, "Cafe Coding"],
        "referensi_url": referensi_url,
        "updated_at": datetime.now(),
    }
    if cover_image_url:
        updates["cover_image_url"] = cover_image_url
    elif request.form.get("remove_cover_image") == "on":
        updates["cover_image_url"] = ""

    if gambar_kelas and gambar_kelas.filename:
        filename = secure_filename(gambar_kelas.filename)
        allowed_extensions = {"png", "jpg", "jpeg", "webp", "gif"}
        if not filename or "." not in filename or filename.rsplit(".", 1)[1].lower() not in allowed_extensions:
            flash("Gunakan gambar PNG, JPG, JPEG, WEBP, atau GIF.", "error")
            return redirect(url_for("materi", manage="1"))
        unique_filename = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{filename}"
        gambar_kelas.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_filename))
        updates["gambar_kelas"] = unique_filename
        updates["cover_image_url"] = ""

    db.materi.update_one({"_id": course["_id"]}, {"$set": updates})
    flash("Informasi kelas berhasil diperbarui.", "success")
    return redirect(url_for("materi", manage="1"))


@app.route("/administrator/kurikulum")
@admin_required
def admin_curriculum():
    token_receive = request.cookies.get("mytoken")
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        courses = list(db.materi.find().sort("nama_kelas", 1))
        for course in courses:
            course["_id"] = str(course["_id"])

        selected_class_id = request.args.get("class_id") or (courses[0]["_id"] if courses else "")
        selected_course = next((course for course in courses if course["_id"] == selected_class_id), None)
        modules = []
        total_lessons = 0
        if selected_course:
            ensure_legacy_course_outline(selected_course)
            modules = list(
                db.modules.find({"class_id": selected_class_id}).sort(
                    [("order", 1), ("timestamp", 1)]
                )
            )
            for module in modules:
                module["_id"] = str(module["_id"])
                module["lessons"] = list(
                    db.lessons.find({"module_id": module["_id"]}).sort(
                        [("order", 1), ("timestamp", 1)]
                    )
                )
                for lesson in module["lessons"]:
                    lesson["_id"] = str(lesson["_id"])
                total_lessons += len(module["lessons"])

        return render_template(
            "administrator/curriculum.html",
            user_info=user_info,
            courses=courses,
            selected_course=selected_course,
            modules=modules,
            total_lessons=total_lessons,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/administrator/modul/tambah", methods=["POST"])
@admin_required
def add_module():
    class_id = request.form.get("class_id", "")
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    try:
        order = int(request.form.get("order") or 0)
    except ValueError:
        order = 0

    try:
        course = db.materi.find_one({"_id": ObjectId(class_id)})
    except Exception:
        course = None

    if not course or not title:
        flash("Pilih kelas yang valid dan isi judul modul.", "error")
        return redirect(url_for("admin_curriculum", class_id=class_id))

    if order < 1:
        order = db.modules.count_documents({"class_id": class_id}) + 1

    db.modules.insert_one(
        {
            "class_id": class_id,
            "title": title,
            "description": description,
            "order": order,
            "timestamp": datetime.now().timestamp(),
        }
    )
    flash("Modul berhasil ditambahkan ke kelas.", "success")
    return redirect(url_for("admin_curriculum", class_id=class_id))


@app.route("/administrator/modul/<module_id>/edit", methods=["POST"])
@admin_required
def edit_module(module_id):
    try:
        module = db.modules.find_one({"_id": ObjectId(module_id)})
    except Exception:
        module = None
    if not module:
        flash("Modul tidak ditemukan.", "error")
        return redirect(url_for("admin_curriculum"))

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    try:
        order = max(int(request.form.get("order") or module.get("order", 1)), 1)
    except ValueError:
        order = module.get("order", 1) or 1
    if not title:
        flash("Judul modul wajib diisi.", "error")
        return redirect(url_for("admin_curriculum", class_id=module["class_id"]))

    db.modules.update_one(
        {"_id": module["_id"]},
        {
            "$set": {
                "title": title,
                "description": description,
                "order": order,
                "updated_at": datetime.now(),
            }
        },
    )
    flash("Modul berhasil diperbarui.", "success")
    return redirect(url_for("admin_curriculum", class_id=module["class_id"]))


@app.route("/administrator/materi/tambah", methods=["POST"])
@admin_required
def add_lesson():
    module_id = request.form.get("module_id", "")
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    resource_url = request.form.get("resource_url", "").strip()
    try:
        order = int(request.form.get("order") or 0)
    except ValueError:
        order = 0

    try:
        module = db.modules.find_one({"_id": ObjectId(module_id)})
    except Exception:
        module = None

    if not module or not title:
        flash("Pilih modul yang valid dan isi judul materi.", "error")
        return redirect(url_for("admin_curriculum"))
    if resource_url and not resource_url.startswith(("https://", "http://")):
        flash("Link materi harus diawali http:// atau https://.", "error")
        return redirect(url_for("admin_curriculum", class_id=module["class_id"]))
    try:
        blocks = parse_lesson_blocks(request.form.get("content_blocks", ""))
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("admin_curriculum", class_id=module["class_id"]))
    if order < 1:
        order = db.lessons.count_documents({"module_id": module_id}) + 1

    db.lessons.insert_one(
        {
            "class_id": module["class_id"],
            "module_id": module_id,
            "title": title,
            "content": content,
            "blocks": blocks,
            "resource_url": resource_url,
            "is_preview": request.form.get("is_preview") == "on",
            "order": order,
            "timestamp": datetime.now().timestamp(),
        }
    )
    flash("Materi berhasil ditambahkan ke modul.", "success")
    return redirect(url_for("admin_curriculum", class_id=module["class_id"]))


@app.route("/administrator/materi/<lesson_id>/edit", methods=["POST"])
@admin_required
def edit_lesson(lesson_id):
    try:
        lesson = db.lessons.find_one({"_id": ObjectId(lesson_id)})
    except Exception:
        lesson = None
    if not lesson:
        flash("Materi tidak ditemukan.", "error")
        return redirect(url_for("admin_curriculum"))

    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    resource_url = request.form.get("resource_url", "").strip()
    target_module_id = request.form.get("module_id", lesson.get("module_id", ""))
    try:
        order = max(int(request.form.get("order") or lesson.get("order", 1)), 1)
    except ValueError:
        order = lesson.get("order", 1) or 1
    try:
        target_module = db.modules.find_one({"_id": ObjectId(target_module_id)})
    except Exception:
        target_module = None

    if not title:
        flash("Judul materi wajib diisi.", "error")
        return redirect(url_for("admin_curriculum", class_id=lesson["class_id"]))
    if not target_module or target_module.get("class_id") != lesson.get("class_id"):
        flash("Pilih modul yang masih berada di kelas ini.", "error")
        return redirect(url_for("admin_curriculum", class_id=lesson["class_id"]))
    if resource_url and not resource_url.startswith(("https://", "http://")):
        flash("Link materi harus diawali http:// atau https://.", "error")
        return redirect(url_for("admin_curriculum", class_id=lesson["class_id"]))
    try:
        blocks = parse_lesson_blocks(request.form.get("content_blocks", ""))
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("admin_curriculum", class_id=lesson["class_id"]))

    db.lessons.update_one(
        {"_id": lesson["_id"]},
        {
            "$set": {
                "module_id": target_module_id,
                "title": title,
                "content": content,
                "blocks": blocks,
                "resource_url": resource_url,
                "is_preview": request.form.get("is_preview") == "on",
                "order": order,
                "updated_at": datetime.now(),
            }
        },
    )
    flash("Materi berhasil diperbarui.", "success")
    return redirect(url_for("admin_curriculum", class_id=lesson["class_id"]))


@app.route("/administrator/modul/<module_id>/hapus", methods=["POST"])
@admin_required
def delete_module(module_id):
    try:
        module = db.modules.find_one({"_id": ObjectId(module_id)})
    except Exception:
        module = None
    if not module:
        flash("Modul tidak ditemukan.", "error")
        return redirect(url_for("admin_curriculum"))

    lesson_ids = [
        str(lesson["_id"])
        for lesson in db.lessons.find({"module_id": module_id}, {"_id": 1})
    ]
    if lesson_ids:
        db.lesson_progress.delete_many({"lesson_id": {"$in": lesson_ids}})
    db.lessons.delete_many({"module_id": module_id})
    db.modules.delete_one({"_id": ObjectId(module_id)})
    flash("Modul dan materi di dalamnya telah dihapus.", "success")
    return redirect(url_for("admin_curriculum", class_id=module["class_id"]))


@app.route("/administrator/materi/<lesson_id>/hapus", methods=["POST"])
@admin_required
def delete_lesson(lesson_id):
    try:
        lesson = db.lessons.find_one({"_id": ObjectId(lesson_id)})
    except Exception:
        lesson = None
    if not lesson:
        flash("Materi tidak ditemukan.", "error")
        return redirect(url_for("admin_curriculum"))

    db.lessons.delete_one({"_id": ObjectId(lesson_id)})
    db.lesson_progress.delete_many({"lesson_id": lesson_id})
    flash("Materi berhasil dihapus.", "success")
    return redirect(url_for("admin_curriculum", class_id=lesson["class_id"]))


@app.route("/kelas/<materi_id>")
def course_content(materi_id):
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return redirect(url_for("login"))

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        course = db.materi.find_one({"_id": ObjectId(materi_id)})
        if not user_info or not course:
            return redirect(url_for("materi"))

        if not user_can_access_course(user_info, payload["id"], materi_id):
            flash("Kelas ini belum siap diakses. Tunggu verifikasi transaksi atau pilih kelas lain.", "error")
            return redirect(url_for("pembelian"))

        course["_id"] = str(course["_id"])
        tags = course.get("tags", [])
        course["tags"] = (
            [tag.strip() for tag in tags.split(",") if tag.strip()]
            if isinstance(tags, str)
            else tags
        ) or [course.get("category", "Kelas"), "Cafe Coding"]
        ensure_legacy_course_outline(course)
        modules = list(
            db.modules.find({"class_id": materi_id}).sort([("order", 1), ("timestamp", 1)])
        )
        total_lessons = 0
        for module in modules:
            module["_id"] = str(module["_id"])
            module["lessons"] = list(
                db.lessons.find({"module_id": module["_id"]}).sort([("order", 1), ("timestamp", 1)])
            )
            for lesson in module["lessons"]:
                lesson["_id"] = str(lesson["_id"])
            total_lessons += len(module["lessons"])

        completed_lesson_ids = {
            str(progress.get("lesson_id"))
            for progress in db.lesson_progress.find(
                {"user_id": payload["id"], "class_id": materi_id, "completed": True}
            )
        }
        for module in modules:
            for lesson in module["lessons"]:
                lesson["is_completed"] = lesson["_id"] in completed_lesson_ids
        completed_lessons = len(completed_lesson_ids)
        progress_percent = round((completed_lessons / total_lessons) * 100) if total_lessons else 0

        return render_template(
            "course_content.html",
            user_info=user_info,
            course=course,
            modules=modules,
            total_lessons=total_lessons,
            completed_lessons=completed_lessons,
            progress_percent=progress_percent,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))
    except Exception:
        app.logger.exception("Gagal membuka materi kelas")
        return redirect(url_for("materi"))


@app.route("/kelas/<materi_id>/materi/<lesson_id>")
def lesson_reader(materi_id, lesson_id):
    """Render one lesson as a focused, article-like learning experience."""
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return redirect(url_for("login"))

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        course = db.materi.find_one({"_id": ObjectId(materi_id)})
        if not user_info or not course:
            return redirect(url_for("materi"))
        if not user_can_access_course(user_info, payload["id"], materi_id):
            flash("Kelas ini belum siap diakses. Tunggu verifikasi transaksi atau pilih kelas lain.", "error")
            return redirect(url_for("pembelian"))

        ensure_legacy_course_outline(course)
        lesson = db.lessons.find_one({"_id": ObjectId(lesson_id), "class_id": materi_id})
        if not lesson:
            flash("Materi tidak ditemukan.", "error")
            return redirect(url_for("course_content", materi_id=materi_id))
        module = db.modules.find_one({"_id": ObjectId(lesson.get("module_id", "")), "class_id": materi_id})
        if not module:
            flash("Modul materi tidak ditemukan.", "error")
            return redirect(url_for("course_content", materi_id=materi_id))

        course["_id"] = str(course["_id"])
        tags = course.get("tags", [])
        course["tags"] = (
            [tag.strip() for tag in tags.split(",") if tag.strip()]
            if isinstance(tags, str)
            else tags
        ) or [course.get("category", "Kelas"), "Cafe Coding"]
        module["_id"] = str(module["_id"])
        lesson["_id"] = str(lesson["_id"])

        completed_lesson_ids = {
            str(progress.get("lesson_id"))
            for progress in db.lesson_progress.find(
                {"user_id": payload["id"], "class_id": materi_id, "completed": True}
            )
        }
        lesson["is_completed"] = lesson["_id"] in completed_lesson_ids

        modules = list(
            db.modules.find({"class_id": materi_id}).sort([("order", 1), ("timestamp", 1)])
        )
        lesson_sequence = []
        for outline_module in modules:
            outline_module_id = str(outline_module["_id"])
            for outline_lesson in db.lessons.find({"module_id": outline_module_id}).sort(
                [("order", 1), ("timestamp", 1)]
            ):
                lesson_sequence.append(
                    {
                        "_id": str(outline_lesson["_id"]),
                        "title": outline_lesson.get("title", "Materi tanpa judul"),
                        "module_title": outline_module.get("title", "Modul"),
                    }
                )
        current_index = next(
            (index for index, item in enumerate(lesson_sequence) if item["_id"] == lesson["_id"]),
            0,
        )
        previous_lesson = lesson_sequence[current_index - 1] if current_index > 0 else None
        next_lesson = (
            lesson_sequence[current_index + 1]
            if current_index + 1 < len(lesson_sequence)
            else None
        )

        return render_template(
            "lesson_reader.html",
            user_info=user_info,
            course=course,
            module=module,
            lesson=lesson,
            lesson_number=current_index + 1,
            total_lessons=len(lesson_sequence),
            completed_lessons=len(completed_lesson_ids),
            previous_lesson=previous_lesson,
            next_lesson=next_lesson,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))
    except Exception:
        app.logger.exception("Gagal membuka pembaca materi")
        return redirect(url_for("course_content", materi_id=materi_id))


@app.route("/kelas/<materi_id>/materi/<lesson_id>/progress", methods=["POST"])
def update_lesson_progress(materi_id, lesson_id):
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return jsonify({"result": "error", "message": "Silakan masuk kembali."}), 401

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info or not user_can_access_course(user_info, payload["id"], materi_id):
            return jsonify({"result": "error", "message": "Kelas tidak dapat diakses."}), 403

        lesson = db.lessons.find_one({"_id": ObjectId(lesson_id), "class_id": materi_id})
        if not lesson:
            return jsonify({"result": "error", "message": "Materi tidak ditemukan."}), 404

        data = request.get_json(silent=True) or {}
        completed = data.get("completed") is True
        db.lesson_progress.update_one(
            {
                "user_id": payload["id"],
                "class_id": materi_id,
                "lesson_id": lesson_id,
            },
            {
                "$set": {"completed": completed, "updated_at": datetime.now()},
                "$setOnInsert": {"created_at": datetime.now()},
            },
            upsert=True,
        )
        completed_count = db.lesson_progress.count_documents(
            {"user_id": payload["id"], "class_id": materi_id, "completed": True}
        )
        total_lessons = db.lessons.count_documents({"class_id": materi_id})
        percent = round((completed_count / total_lessons) * 100) if total_lessons else 0
        return jsonify(
            {
                "result": "success",
                "completed_count": completed_count,
                "total_lessons": total_lessons,
                "progress_percent": percent,
            }
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return jsonify({"result": "error", "message": "Sesi telah berakhir."}), 401
    except Exception:
        app.logger.exception("Gagal memperbarui progres materi")
        return jsonify({"result": "error", "message": "Progres belum dapat disimpan."}), 500


@app.route("/transaksi/<materi_id>")
def transaksi(materi_id):
    token_receive = request.cookies.get("mytoken")
    try:
        if not token_receive:
            return redirect(url_for("login"))
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        try:
            materi = db.materi.find_one({"_id": ObjectId(materi_id)})
        except Exception:
            materi = None
        if not user_info or not materi:
            return redirect(url_for("materi"))

        materi["_id"] = str(materi["_id"])
        tags = materi.get("tags", [])
        materi["tags"] = (
            [tag.strip() for tag in tags.split(",") if tag.strip()]
            if isinstance(tags, str)
            else tags
        ) or [materi.get("category", "Kelas"), "Cafe Coding"]
        price_digits = "".join(
            char for char in str(materi.get("harga_kelas", "0")) if char.isdigit()
        )
        materi["harga_display"] = f"{int(price_digits or 0):,}".replace(",", ".")
        existing_transaction = db.transactions.find_one(
            {"user_id": payload["id"], "class_id": materi_id},
            sort=[("transaction_date", -1)],
        )
        if existing_transaction:
            existing_transaction["is_approved"] = is_transaction_approved(
                existing_transaction.get("status")
            )
            existing_transaction["status_key"] = transaction_status(
                existing_transaction.get("status")
            )

        review_transactions = []
        if user_info.get("role") == "admin":
            review_transactions = list(
                db.transactions.find({"class_id": materi_id})
                .sort("transaction_date", -1)
                .limit(20)
            )
            for transaction in review_transactions:
                transaction["_id"] = str(transaction["_id"])
                transaction["status_key"] = transaction_status(transaction.get("status"))
                transaction_date = transaction.get("transaction_date")
                transaction["date_display"] = (
                    transaction_date.strftime("%d %b %Y, %H:%M")
                    if hasattr(transaction_date, "strftime")
                    else str(transaction_date or "-")
                )

        return render_template(
            "Transaction.html",
            user_info=user_info,
            materi=materi,
            existing_transaction=existing_transaction,
            review_transactions=review_transactions,
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/create_transaction", methods=["POST"])
def create_transaction():
    token_receive = request.cookies.get("mytoken")
    try:
        if not token_receive:
            return redirect(url_for("login"))
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        class_id = request.form.get("class_id", "")
        try:
            materi = db.materi.find_one({"_id": ObjectId(class_id)})
        except Exception:
            materi = None
        if not user_info or not materi:
            return redirect(url_for("materi"))

        email = request.form.get("email", "").strip()
        payer_name = request.form.get("payer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        payment_method = request.form.get("payment_method", "").strip()
        payment_reference = request.form.get("payment_reference", "").strip()
        valid_methods = {"bank_transfer", "e_wallet", "other"}
        if not email or "@" not in email or not payer_name or payment_method not in valid_methods:
            flash("Lengkapi email, nama pembayar, dan metode konfirmasi transaksi.", "error")
            return redirect(url_for("transaksi", materi_id=class_id))
        if len(phone) > 30 or len(payment_reference) > 150:
            flash("Data konfirmasi transaksi terlalu panjang.", "error")
            return redirect(url_for("transaksi", materi_id=class_id))

        existing_transaction = db.transactions.find_one(
            {"user_id": payload["id"], "class_id": class_id},
            sort=[("transaction_date", -1)],
        )
        if existing_transaction:
            if is_transaction_approved(existing_transaction.get("status")):
                return redirect(url_for("course_content", materi_id=class_id))
            return redirect(url_for("pembelian"))

        new_transaction = {
            "user_id": payload["id"],
            "class_id": class_id,
            "transaction_date": datetime.now(),
            "status": "pending",
            "email": email,
            "payer_name": payer_name,
            "penerima": payer_name,
            "phone": phone,
            "payment_method": payment_method,
            "payment_reference": payment_reference,
            "price": materi.get("harga_kelas", "0"),
            "category": materi.get("category", "Kelas"),
            "class_name": materi.get("nama_kelas", "Kelas Cafe Coding"),
            "username": payload["id"],
        }
        db.transactions.insert_one(new_transaction)
        return redirect(url_for("pembelian"))
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))
    except Exception:
        app.logger.exception("Gagal membuat transaksi")
        return redirect(url_for("materi"))


@app.route("/transaksi/review/<transaction_id>", methods=["POST"])
@admin_required
def review_transaction(transaction_id):
    """Allow an admin to grant or decline class access from the transaction page."""
    token_receive = request.cookies.get(TOKEN_KEY)
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        redirect_to_admin = request.form.get("return_to") == "admin"
        admin_redirect = redirect(url_for("admin_transaksi", username=payload["id"]))
        decision = request.form.get("decision", "").strip().lower()
        if decision not in {"approve", "decline"}:
            flash("Keputusan transaksi tidak valid.", "error")
            return admin_redirect if redirect_to_admin else redirect(url_for("materi"))
        if not ObjectId.is_valid(transaction_id):
            flash("Transaksi tidak valid.", "error")
            return admin_redirect if redirect_to_admin else redirect(url_for("materi"))

        transaction = db.transactions.find_one({"_id": ObjectId(transaction_id)})
        if not transaction:
            flash("Transaksi tidak ditemukan.", "error")
            return admin_redirect if redirect_to_admin else redirect(url_for("materi"))
        if transaction_status(transaction.get("status")) != "pending":
            flash("Transaksi ini sudah memiliki keputusan.", "error")
            return admin_redirect if redirect_to_admin else redirect(
                url_for("transaksi", materi_id=str(transaction.get("class_id", "")))
            )

        status = "approved" if decision == "approve" else "declined"
        db.transactions.update_one(
            {"_id": transaction["_id"]},
            {
                "$set": {
                    "status": status,
                    "reviewed_by": payload["id"],
                    "reviewed_at": datetime.now(),
                    "review_note": "Disetujui secara manual oleh admin" if status == "approved" else "Pendaftaran ditolak oleh admin",
                }
            },
        )
        flash(
            "Akses kelas berhasil disetujui." if status == "approved" else "Pendaftaran telah ditolak.",
            "success",
        )
        return admin_redirect if redirect_to_admin else redirect(
            url_for("transaksi", materi_id=str(transaction.get("class_id", "")))
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))
    except Exception:
        app.logger.exception("Gagal memproses keputusan transaksi")
        flash("Keputusan transaksi belum dapat disimpan.", "error")
        return redirect(url_for("materi"))


@app.route("/accept_transaction/<transaction_id>", methods=["POST"])
@admin_required
def accept_transaction(transaction_id):
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
            if user_info is None:
                return redirect(url_for("login"))
            username = user_info["username"]
            db.transactions.update_one(
                {"_id": ObjectId(transaction_id)},
                {
                    "$set": {
                        "status": "approved",
                        "reviewed_by": username,
                        "reviewed_at": datetime.now(),
                        "review_note": "Disetujui secara manual oleh admin",
                    }
                },
            )
            return redirect(url_for("admin_transaksi", username=username))
        else:
            return redirect(url_for("login"))

    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/administrator/transaksi/<username>")
@admin_required
def admin_transaksi(username):
    token_receive = request.cookies.get("mytoken")
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        if username != payload["id"]:
            return redirect(url_for("admin_transaksi", username=payload["id"]))
        user_info = db.user.find_one({"username": payload["id"]})
        transactions = list(db.transactions.find().sort("transaction_date", -1).limit(100))
        total_transaksi = db.transactions.count_documents({})
        if user_info is not None:
            transaction_counts = {"pending": 0, "approved": 0, "declined": 0}
            for transaction in transactions:
                transaction["_id"] = str(transaction["_id"])
                transaction["status_key"] = transaction_status(transaction.get("status"))
                transaction_counts[transaction["status_key"]] += 1
                transaction_date = transaction.get("transaction_date")
                transaction["date_display"] = (
                    transaction_date.strftime("%d %b %Y, %H:%M")
                    if hasattr(transaction_date, "strftime")
                    else str(transaction_date or "-")
                )
            return render_template(
                "administrator/AdminTransaction.html",
                user_info=user_info,
                transactions=transactions,
                total_transactions=total_transaksi,
                transaction_counts=transaction_counts,
            )
        else:
            return redirect(url_for("login", msg="User not found"))
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login", msg="Token is invalid"))


@app.route("/pembelianku")
def pembelian():
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return redirect(url_for("login"))

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        if not user_info:
            return redirect(url_for("login"))

        transactions = list(
            db.transactions.find({"user_id": payload["id"]}).sort("transaction_date", -1)
        )
        classes = list(db.materi.find())
        classes_by_id = {}
        for course in classes:
            course["_id"] = str(course["_id"])
            tags = course.get("tags", [])
            course["tags"] = (
                [tag.strip() for tag in tags.split(",") if tag.strip()]
                if isinstance(tags, str)
                else tags
            ) or [course.get("category", "Kelas"), "Cafe Coding"]
            classes_by_id[course["_id"]] = course

        def format_price(value):
            digits = "".join(char for char in str(value or "0") if char.isdigit())
            return f"{int(digits or 0):,}".replace(",", ".")

        purchases = []
        owned_course_ids = set()
        ready_courses = []
        pending_count = 0
        for transaction in transactions:
            course_id = str(transaction.get("class_id", ""))
            course = classes_by_id.get(course_id)
            status_key = transaction_status(transaction.get("status"))
            is_approved = status_key == "approved"
            transaction_date = transaction.get("transaction_date")
            transaction_date_display = (
                transaction_date.strftime("%d %b %Y")
                if hasattr(transaction_date, "strftime")
                else str(transaction_date or "-" )
            )
            purchase = {
                "id": str(transaction.get("_id", "")),
                "course_id": course_id,
                "course": course,
                "class_name": (course or {}).get("nama_kelas") or transaction.get("class_name", "Kelas Cafe Coding"),
                "category": (course or {}).get("category") or transaction.get("category", "Kelas"),
                "price_display": format_price(transaction.get("price") or (course or {}).get("harga_kelas")),
                "is_approved": is_approved,
                "status_label": (
                    "Siap dipelajari"
                    if is_approved
                    else "Pendaftaran ditolak" if status_key == "declined" else "Menunggu verifikasi"
                ),
                "status_key": status_key,
                "transaction_date_display": transaction_date_display,
            }
            purchases.append(purchase)
            if is_approved and course and course_id not in owned_course_ids:
                ready_courses.append(purchase)
                owned_course_ids.add(course_id)
            elif status_key == "pending":
                pending_count += 1

        recommended_courses = [course for course in classes if course["_id"] not in owned_course_ids][:3]
        return render_template(
            "pembelianku.html",
            user_info=user_info,
            purchases=purchases,
            ready_courses=ready_courses,
            pending_count=pending_count,
            recommended_courses=recommended_courses,
            total_purchase_count=len(purchases),
        )
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/mykonten")
def isikonten():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
            transactions = list(db.transactions.find({"user_id": payload["id"]}))
            materi = list(db.materi.find())
            frontend_classes = list(db.materi.find({"category": "Front-end"}))
            backend_classes = list(db.materi.find({"category": "Back-end"}))
            fullstack_classes = list(db.materi.find({"category": "Fullstack"}))
            all_classes = frontend_classes + backend_classes + fullstack_classes

            for transaction in transactions:
                transaction["class_id"] = str(transaction["class_id"])

            for materi in frontend_classes:
                materi["_id"] = str(materi["_id"])
            for materi in backend_classes:
                materi["_id"] = str(materi["_id"])
            for materi in fullstack_classes:
                materi["_id"] = str(materi["_id"])
            return render_template(
                "MyContent.html",
                user_info=user_info,
                all_classes=all_classes,
                transactions=transactions,
                materi=materi,
                frontend_classes=frontend_classes,
                backend_classes=backend_classes,
                fullstack_classes=fullstack_classes,
            )
        else:
            return redirect(url_for("login"))
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))
@app.route("/mykonten2")
def isikonten2():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
            transactions = list(db.transactions.find({"user_id": payload["id"]}))
            materi = list(db.materi.find())
            frontend_classes = list(db.materi.find({"category": "Front-end"}))
            backend_classes = list(db.materi.find({"category": "Back-end"}))
            fullstack_classes = list(db.materi.find({"category": "Fullstack"}))
            all_classes = frontend_classes + backend_classes + fullstack_classes

            for transaction in transactions:
                transaction["class_id"] = str(transaction["class_id"])

            for materi in frontend_classes:
                materi["_id"] = str(materi["_id"])
            for materi in backend_classes:
                materi["_id"] = str(materi["_id"])
            for materi in fullstack_classes:
                materi["_id"] = str(materi["_id"])
            return render_template(
                "MyContent1.html",
                user_info=user_info,
                all_classes=all_classes,
                transactions=transactions,
                materi=materi,
                frontend_classes=frontend_classes,
                backend_classes=backend_classes,
                fullstack_classes=fullstack_classes,
            )
        else:
            return redirect(url_for("login"))
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))
@app.route("/mykonten3")
def isikonten3():
    token_receive = request.cookies.get("mytoken")
    try:
        if token_receive:
            payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
            user_info = db.user.find_one({"username": payload["id"]})
            transactions = list(db.transactions.find({"user_id": payload["id"]}))
            materi = list(db.materi.find())
            frontend_classes = list(db.materi.find({"category": "Front-end"}))
            backend_classes = list(db.materi.find({"category": "Back-end"}))
            fullstack_classes = list(db.materi.find({"category": "Fullstack"}))
            all_classes = frontend_classes + backend_classes + fullstack_classes

            for transaction in transactions:
                transaction["class_id"] = str(transaction["class_id"])

            for materi in frontend_classes:
                materi["_id"] = str(materi["_id"])
            for materi in backend_classes:
                materi["_id"] = str(materi["_id"])
            for materi in fullstack_classes:
                materi["_id"] = str(materi["_id"])
            return render_template(
                "MyContent2.html",
                user_info=user_info,
                all_classes=all_classes,
                transactions=transactions,
                materi=materi,
                frontend_classes=frontend_classes,
                backend_classes=backend_classes,
                fullstack_classes=fullstack_classes,
            )
        else:
            return redirect(url_for("login"))
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/delete_class", methods=["POST"])
@admin_required
def delete_class():
    try:
        token_receive = request.cookies.get("mytoken")
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        class_id = request.form.get("id")
        db.materi.delete_one({"_id": ObjectId(class_id)})
        return redirect(url_for("materi"))
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return redirect(url_for("login"))


@app.route("/delete_mentor", methods=["POST"])
@admin_required
def delete_mentor():
    try:
        token_receive = request.cookies.get("mytoken")
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_info = db.user.find_one({"username": payload["id"]})
        mentor_id = request.form.get("id")
        db.mentor.delete_one({"_id": ObjectId(mentor_id)})
        return jsonify({"status": "success"})

    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return jsonify({"status": "error", "message": "Invalid token"})

    except Exception as e:
        app.logger.error(f"Error deleting mentor: {str(e)}")
        return jsonify({"status": "error", "message": str(e)})


@app.route("/like", methods=["POST"])
def like_post():
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return jsonify({"success": False, "msg": "Silakan login terlebih dahulu."}), 401

    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        user_id = payload["id"]
        post_id = request.form.get("post_id", "")
        try:
            post_object_id = ObjectId(post_id)
        except Exception:
            return jsonify({"success": False, "msg": "Postingan tidak valid."}), 400

        post = db.forum.find_one({"_id": post_object_id})
        if not post:
            return jsonify({"success": False, "msg": "Postingan tidak ditemukan."}), 404

        liked_by = post.get("liked_by", [])
        likes = max(int(post.get("likes", 0)), 0)
        if user_id in liked_by:
            new_likes_count = max(likes - 1, 0)
            db.forum.update_one(
                {"_id": post_object_id},
                {"$set": {"likes": new_likes_count}, "$pull": {"liked_by": user_id}},
            )
            is_liked = False
        else:
            new_likes_count = likes + 1
            db.forum.update_one(
                {"_id": post_object_id},
                {"$set": {"likes": new_likes_count}, "$addToSet": {"liked_by": user_id}},
            )
            is_liked = True

        return jsonify({"success": True, "likes": new_likes_count, "is_liked": is_liked})
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return jsonify({"success": False, "msg": "Sesi Anda telah berakhir."}), 401


@app.route("/get_like_status", methods=["GET"])
def get_like_status():
    post_id = request.args.get("post_id")
    token_receive = request.cookies.get("mytoken")
    if not token_receive:
        return jsonify({"success": False, "msg": "Silakan login terlebih dahulu."}), 401
    try:
        payload = jwt.decode(token_receive, SECRET_KEY, algorithms=["HS256"])
        post = db.forum.find_one({"_id": ObjectId(post_id)})
        if not post:
            return jsonify({"success": False, "msg": "Postingan tidak ditemukan."}), 404
        return jsonify({"is_liked": payload["id"] in post.get("liked_by", [])})
    except (jwt.ExpiredSignatureError, jwt.exceptions.DecodeError):
        return jsonify({"success": False, "msg": "Sesi Anda telah berakhir."}), 401
    except Exception:
        return jsonify({"success": False, "msg": "Postingan tidak valid."}), 400


if __name__ == "__main__":
    app.run("0.0.0.0", port=5000, debug=True)
