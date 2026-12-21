"""VoltEdge Electronics - Flask Web Application."""

from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import wraps
import os
import re
import uuid

import pymysql

from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import db_cursor, db_transaction, format_db_error

VALID_PAYMENT_METHODS = {"CREDIT_CARD", "DEBIT_CARD", "WALLET", "CASH_ON_DELIVERY"}
MAX_DECIMAL_10_2 = Decimal("99999999.99")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_DIGITS_RE = re.compile(r"^[0-9]+$")
PROMO_CODE_RE = re.compile(r"^[A-Z0-9_-]{2,40}$")

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or "voltedge-dev-secret-key"
app.config["TEMPLATES_AUTO_RELOAD"] = True

PRODUCT_IMAGES = [
    ("/static/img/products/laptop.svg", "Laptop / Workstation"),
    ("/static/img/products/smartphone.svg", "Smartphone"),
    ("/static/img/products/tablet.svg", "Tablet"),
    ("/static/img/products/webcam.svg", "Webcam / Camera"),
    ("/static/img/products/audio.svg", "Soundbar / Speaker"),
    ("/static/img/products/headphones.svg", "Headphones"),
    ("/static/img/products/earbuds.svg", "TWS Earbuds"),
    ("/static/img/products/mouse.svg", "Gaming Mouse"),
    ("/static/img/products/keyboard.svg", "Mechanical Keyboard"),
    ("/static/img/products/monitor.svg", "Monitor / Display"),
    ("/static/img/products/charger.svg", "Charger / Hub"),
]
ALLOWED_PRODUCT_IMAGE_PATHS = {path for path, _ in PRODUCT_IMAGES}


# ---------------------------------------------------------------------------
# Input Validation & Sanitization Helpers
# ---------------------------------------------------------------------------


def safe_next(url, default):
    """Allow only local, same-site paths (blocks //evil.com and /\\evil.com)."""
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        cleaned = url.rstrip("?")
        return cleaned or "/"
    return default


def validate_full_name(raw):
    name = (raw or "").strip()
    if len(name) < 2:
        raise ValueError("Full name must be at least 2 characters.")
    if len(name) > 120:
        raise ValueError("Full name cannot exceed 120 characters.")
    return name


def validate_email(raw):
    email = (raw or "").strip().lower()
    if not email:
        raise ValueError("Email address is required.")
    if len(email) > 150 or not EMAIL_RE.fullmatch(email):
        raise ValueError("Please enter a valid email address (e.g. name@example.com).")
    return email


def validate_phone(raw, required=False):
    """Enforce digits-only (0-9) phone numbers."""
    phone = (raw or "").strip()
    if not phone:
        if required:
            raise ValueError("Phone number is required.")
        return None
    if not PHONE_DIGITS_RE.fullmatch(phone):
        raise ValueError("Phone number must contain digits only (0-9).")
    if len(phone) > 30:
        raise ValueError("Phone number cannot exceed 30 digits.")
    return phone


def validate_optional_text(raw, label, max_len):
    val = (raw or "").strip()
    if not val:
        return None
    if len(val) > max_len:
        raise ValueError(f"{label} cannot exceed {max_len} characters.")
    return val


def parse_int_field(raw, label, min_val=0, max_val=1_000_000):
    text = str(raw if raw is not None else "").strip()
    if not text:
        raise ValueError(f"{label} is required.")
    try:
        value = int(text)
    except ValueError:
        raise ValueError(f"{label} must be a whole number.")
    if value < min_val:
        raise ValueError(f"{label} must be at least {min_val}.")
    if value > max_val:
        raise ValueError(f"{label} cannot exceed {max_val:,}.")
    return value


def parse_decimal_field(raw, label, allow_zero=False, max_val=MAX_DECIMAL_10_2):
    text = str(raw if raw is not None else "").strip()
    if not text:
        raise ValueError(f"{label} is required.")
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} must be a valid number.")
    if not value.is_finite():
        raise ValueError(f"{label} must be a valid finite number.")
    quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if allow_zero:
        if quantized < Decimal("0.00"):
            raise ValueError(f"{label} cannot be negative.")
    else:
        if quantized <= Decimal("0.00"):
            raise ValueError(f"{label} must be greater than 0.")
    if quantized > max_val:
        raise ValueError(f"{label} cannot exceed {max_val:,.2f}.")
    return quantized


def parse_max_uses(raw, current_uses=0):
    """Blank -> None (unlimited); otherwise a whole number >= max(1, current_uses)."""
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        raise ValueError("Max uses must be a whole number.")
    if value < 1:
        raise ValueError("Max uses must be at least 1 (or leave blank for unlimited).")
    if value > 10_000_000:
        raise ValueError("Max uses cannot exceed 10,000,000.")
    if current_uses > 0 and value < current_uses:
        raise ValueError(
            f"Max uses ({value}) cannot be less than current recorded uses ({current_uses})."
        )
    return value


def parse_datetime_field(raw, label):
    text = (raw or "").strip().replace("T", " ")
    if not text:
        raise ValueError(f"{label} is required.")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%d %H:%M:%S"), dt
        except ValueError:
            continue
    raise ValueError(f"{label} must be a valid date and time.")


def parse_product_form(form):
    """Validate and normalize all product creation/edit fields."""
    sku = (form.get("sku") or "").strip().upper()
    name = (form.get("name") or "").strip()
    brand = (form.get("brand") or "").strip()

    if not sku:
        raise ValueError("SKU is required.")
    if len(sku) > 50:
        raise ValueError("SKU cannot exceed 50 characters.")
    if len(name) < 2:
        raise ValueError("Product name must be at least 2 characters.")
    if len(name) > 180:
        raise ValueError("Product name cannot exceed 180 characters.")
    if not brand:
        raise ValueError("Brand is required.")
    if len(brand) > 100:
        raise ValueError("Brand cannot exceed 100 characters.")

    category_id = parse_int_field(form.get("category_id"), "Category", min_val=1)
    supplier_id = parse_int_field(form.get("supplier_id"), "Supplier", min_val=1)
    unit_price = parse_decimal_field(form.get("unit_price"), "Unit price", allow_zero=False)
    cost_price = parse_decimal_field(form.get("cost_price"), "Supplier cost", allow_zero=False)
    stock_qty = parse_int_field(form.get("stock_qty"), "Current stock quantity", min_val=0)
    reorder_level = parse_int_field(form.get("reorder_level"), "Reorder level", min_val=0)

    image_url = (form.get("image_url") or "").strip()
    if image_url not in ALLOWED_PRODUCT_IMAGE_PATHS:
        image_url = "/static/img/products/laptop.svg"

    description = validate_optional_text(form.get("description"), "Description", 5000)
    is_active = 1 if form.get("is_active") == "1" else 0

    return {
        "sku": sku,
        "name": name,
        "brand": brand,
        "description": description,
        "category_id": category_id,
        "supplier_id": supplier_id,
        "unit_price": unit_price,
        "cost_price": cost_price,
        "stock_qty": stock_qty,
        "reorder_level": reorder_level,
        "image_url": image_url,
        "is_active": is_active,
    }


def parse_promo_form(form, current_uses=0):
    """Validate and normalize all promo code creation/edit fields."""
    code = (form.get("code") or "").strip().upper()
    if not code:
        raise ValueError("Promo code is required.")
    if not PROMO_CODE_RE.fullmatch(code):
        raise ValueError(
            "Promo code must be 2–40 characters using letters, numbers, hyphens, or underscores (no spaces)."
        )

    description = validate_optional_text(form.get("description"), "Description", 255)
    discount_type = (form.get("discount_type") or "PERCENT").strip().upper()
    if discount_type not in {"PERCENT", "FIXED"}:
        raise ValueError("Discount type must be Percent or Fixed.")

    discount_value = parse_decimal_field(
        form.get("discount_value"), "Discount value", allow_zero=False
    )
    if discount_type == "PERCENT" and discount_value > Decimal("100.00"):
        raise ValueError("Percentage discount cannot exceed 100%.")

    raw_min_order = (form.get("min_order_amount") or "").strip() or "0.00"
    min_order_amount = parse_decimal_field(
        raw_min_order, "Minimum order amount", allow_zero=True
    )

    max_uses = parse_max_uses(form.get("max_uses", ""), current_uses=current_uses)
    valid_from_str, valid_from_dt = parse_datetime_field(form.get("valid_from"), "Valid From")
    valid_until_str, valid_until_dt = parse_datetime_field(form.get("valid_until"), "Valid Until")

    if valid_until_dt < valid_from_dt:
        raise ValueError("'Valid Until' must be on or after 'Valid From'.")

    is_active = 1 if form.get("is_active") == "1" else 0

    return {
        "code": code,
        "description": description,
        "discount_type": discount_type,
        "discount_value": discount_value,
        "min_order_amount": min_order_amount,
        "max_uses": max_uses,
        "valid_from": valid_from_str,
        "valid_until": valid_until_str,
        "valid_from_dt": valid_from_dt,
        "valid_until_dt": valid_until_dt,
        "is_active": is_active,
    }


# ---------------------------------------------------------------------------
# Auth & Context Helpers
# ---------------------------------------------------------------------------


def current_user():
    """Return the logged-in user dict (cached per request) or clear stale session."""
    if hasattr(g, "_current_user_loaded"):
        return g._current_user

    user_id = session.get("user_id")
    if not user_id:
        g._current_user = None
        g._current_user_loaded = True
        return None

    with db_cursor() as cur:
        cur.execute(
            "SELECT user_id, full_name, email, role, phone, address, city "
            "FROM users WHERE user_id = %s",
            (user_id,),
        )
        user = cur.fetchone()

    if not user:
        session.clear()
        g._current_user = None
    else:
        session["role"] = user["role"]
        g._current_user = user

    g._current_user_loaded = True
    return g._current_user


def invalidate_current_user_cache():
    if hasattr(g, "_current_user_loaded"):
        delattr(g, "_current_user_loaded")
    if hasattr(g, "_current_user"):
        delattr(g, "_current_user")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def customer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            flash("Please log in as a customer to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        if user["role"] != "CUSTOMER":
            flash("This action is available for customer accounts.", "warning")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            flash("Please log in as an administrator.", "warning")
            return redirect(url_for("login", next=request.path))
        if user["role"] != "ADMIN":
            flash("Administrator access required.", "danger")
            return redirect(url_for("index"))
        return view(*args, **kwargs)

    return wrapped


@app.context_processor
def inject_globals():
    """Inject logged-in user and cart badge count into every template."""
    user = None
    cart_count = 0
    low_stock_alert_count = 0
    try:
        user = current_user()
        if user and user["role"] == "CUSTOMER":
            with db_cursor() as cur:
                cur.execute(
                    "SELECT COALESCE(SUM(quantity), 0) AS cnt FROM cart_items WHERE user_id = %s",
                    (user["user_id"],),
                )
                row = cur.fetchone()
                cart_count = int(row["cnt"] or 0)
        elif user and user["role"] == "ADMIN":
            with db_cursor() as cur:
                cur.execute("SELECT COUNT(*) AS cnt FROM vw_low_stock_products")
                low_stock_alert_count = int(cur.fetchone()["cnt"] or 0)
    except pymysql.MySQLError:
        user = None  # DB unreachable: let the error page render cleanly

    return {
        "nav_user": user,
        "cart_count": cart_count,
        "low_stock_alert_count": low_stock_alert_count,
        "current_dt": datetime.now(),
    }


def _compute_discount(subtotal: Decimal, promo: dict) -> Decimal:
    """Compute rounded promo discount capped at subtotal."""
    if not promo:
        return Decimal("0.00")
    dval = Decimal(str(promo["discount_value"]))
    if promo["discount_type"] == "PERCENT":
        disc = (subtotal * dval / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        disc = dval.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return min(disc, subtotal)


def _validate_promo_for_subtotal(promo: dict, subtotal: Decimal):
    """Validate promo eligibility and return (is_valid, error_message)."""
    if not promo:
        return False, "Promo code not found."
    now = datetime.now()
    if not promo["is_active"]:
        return False, f"Promo code '{promo['code']}' is currently inactive."
    if now < promo["valid_from"] or now > promo["valid_until"]:
        return False, f"Promo code '{promo['code']}' is expired or not yet valid."
    if promo["max_uses"] is not None and promo["current_uses"] >= promo["max_uses"]:
        return False, f"Promo code '{promo['code']}' has reached its maximum usage limit."
    min_amt = Decimal(str(promo["min_order_amount"]))
    if subtotal < min_amt:
        return (
            False,
            f"Promo code '{promo['code']}' requires a minimum order of ${min_amt:.2f}.",
        )
    return True, None


# ---------------------------------------------------------------------------
# Global Error Handling
# ---------------------------------------------------------------------------


@app.errorhandler(400)
def handle_400(_exc):
    return (
        render_template(
            "error.html",
            code=400,
            message="The request could not be understood. Please verify your form inputs.",
        ),
        400,
    )


@app.errorhandler(403)
def handle_403(_exc):
    return (
        render_template(
            "error.html",
            code=403,
            message="You do not have permission to access this resource.",
        ),
        403,
    )


@app.errorhandler(404)
def handle_404(_exc):
    return render_template("error.html", code=404, message="The page you requested was not found."), 404


@app.errorhandler(405)
def handle_405(_exc):
    return render_template("error.html", code=405, message="That action is not allowed here."), 405


@app.errorhandler(pymysql.MySQLError)
def handle_db_error(exc):
    app.logger.exception("Database error: %s", exc)
    return (
        render_template(
            "error.html",
            code=503,
            message="The database is temporarily unavailable. Please try again in a moment.",
        ),
        503,
    )


@app.errorhandler(500)
def handle_500(_exc):
    return render_template("error.html", code=500, message="Something went wrong on our side."), 500


# ---------------------------------------------------------------------------
# Public / Customer Storefront & Search (C2)
# ---------------------------------------------------------------------------


@app.route("/")
@app.route("/products")
def index():
    q = request.args.get("q", "").strip()
    category_id = request.args.get("category_id", "").strip()
    availability = request.args.get("availability", "all").strip()
    sort = request.args.get("sort", "featured").strip()

    sql = "SELECT * FROM vw_product_catalog WHERE is_active = 1"
    params = []

    if q:
        like = f"%{q}%"
        sql += " AND (name LIKE %s OR brand LIKE %s OR sku LIKE %s OR COALESCE(description, '') LIKE %s)"
        params.extend([like, like, like, like])

    if category_id.isdigit():
        sql += " AND category_id = %s"
        params.append(int(category_id))

    if availability == "in_stock":
        sql += " AND availability_status = 'IN_STOCK'"
    elif availability == "available":
        sql += " AND stock_qty > 0"
    elif availability == "low_stock":
        sql += " AND availability_status = 'LOW_STOCK'"
    elif availability == "out_of_stock":
        sql += " AND availability_status = 'OUT_OF_STOCK'"

    order_map = {
        "featured": "stock_qty DESC, product_id ASC",
        "price_asc": "unit_price ASC",
        "price_desc": "unit_price DESC",
        "name": "name ASC",
    }
    sql += f" ORDER BY {order_map.get(sort, 'stock_qty DESC, product_id ASC')}"

    with db_cursor() as cur:
        cur.execute("SELECT category_id, name FROM categories ORDER BY name")
        categories = cur.fetchall()
        cur.execute(sql, params)
        products = cur.fetchall()

    return render_template(
        "index.html",
        products=products,
        categories=categories,
        q=q,
        category_id=category_id,
        availability=availability,
        sort=sort,
    )


@app.route("/products/<int:product_id>")
def product_detail(product_id):
    user = current_user()
    with db_cursor() as cur:
        cur.execute("SELECT * FROM vw_product_catalog WHERE product_id = %s", (product_id,))
        product = cur.fetchone()
    if not product or (not product["is_active"] and (not user or user["role"] != "ADMIN")):
        flash("Product not found or currently unavailable.", "warning")
        return redirect(url_for("index"))
    return render_template("product_detail.html", product=product)


# ---------------------------------------------------------------------------
# Account Management (C1)
# ---------------------------------------------------------------------------


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("index"))

    form_data = {
        "full_name": "",
        "email": "",
        "phone": "",
        "address": "",
        "city": "",
    }

    if request.method == "POST":
        form_data = {
            "full_name": request.form.get("full_name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
            "city": request.form.get("city", "").strip(),
        }
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        try:
            full_name = validate_full_name(form_data["full_name"])
            email = validate_email(form_data["email"])
            phone = validate_phone(form_data["phone"], required=False)
            address = validate_optional_text(form_data["address"], "Shipping address", 255)
            city = validate_optional_text(form_data["city"], "City", 100)

            if len(password) < 6:
                raise ValueError("Password must be at least 6 characters.")
            if len(password) > 128:
                raise ValueError("Password cannot exceed 128 characters.")
            if password != confirm:
                raise ValueError("Passwords do not match.")

            pw_hash = generate_password_hash(password, method="pbkdf2:sha256")
            with db_transaction() as (_, cur):
                cur.execute(
                    """
                    INSERT INTO users (full_name, email, password_hash, role, phone, address, city)
                    VALUES (%s, %s, %s, 'CUSTOMER', %s, %s, %s)
                    """,
                    (full_name, email, pw_hash, phone, address, city),
                )
                user_id = cur.lastrowid

            session["user_id"] = user_id
            session["role"] = "CUSTOMER"
            invalidate_current_user_cache()
            flash(f"Welcome to VoltEdge Electronics, {full_name}!", "success")
            return redirect(url_for("index"))
        except Exception as exc:
            flash(format_db_error(exc), "danger")

    return render_template("auth_register.html", form_data=form_data)


@app.route("/login", methods=["GET", "POST"])
def login():
    user = current_user()
    if user:
        return redirect(url_for("admin_dashboard" if user["role"] == "ADMIN" else "index"))

    email_input = ""
    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        email_input = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email_input or not password:
            flash("Please enter both your email address and password.", "danger")
            return render_template("auth_login.html", email_input=email_input, next_url=next_url)

        with db_cursor() as cur:
            cur.execute("SELECT * FROM users WHERE email = %s", (email_input,))
            db_user = cur.fetchone()

        if not db_user or not check_password_hash(db_user["password_hash"], password):
            flash("Invalid email or password.", "danger")
            return render_template("auth_login.html", email_input=email_input, next_url=next_url)

        session["user_id"] = db_user["user_id"]
        session["role"] = db_user["role"]
        invalidate_current_user_cache()
        flash(f"Signed in as {db_user['full_name']}.", "success")

        default_url = url_for("admin_dashboard" if db_user["role"] == "ADMIN" else "index")
        return redirect(safe_next(next_url, default_url))

    return render_template("auth_login.html", email_input=email_input, next_url=next_url)


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    invalidate_current_user_cache()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/account", methods=["GET", "POST"])
@login_required
def account():
    user = dict(current_user())
    if request.method == "POST":
        raw_full_name = request.form.get("full_name", "").strip()
        raw_email = request.form.get("email", "").strip().lower()
        raw_phone = request.form.get("phone", "").strip()
        raw_address = request.form.get("address", "").strip()
        raw_city = request.form.get("city", "").strip()
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Keep typed values visible if validation fails
        form_user = dict(
            user,
            full_name=raw_full_name,
            email=raw_email,
            phone=raw_phone,
            address=raw_address,
            city=raw_city,
        )

        try:
            full_name = validate_full_name(raw_full_name)
            email = validate_email(raw_email)
            phone = validate_phone(raw_phone, required=False)
            address = validate_optional_text(raw_address, "Shipping address", 255)
            city = validate_optional_text(raw_city, "City", 100)

            if new_password or confirm_password:
                if len(new_password) < 6:
                    raise ValueError("New password must be at least 6 characters.")
                if len(new_password) > 128:
                    raise ValueError("New password cannot exceed 128 characters.")
                if new_password != confirm_password:
                    raise ValueError("New passwords do not match.")

            with db_transaction() as (_, cur):
                if new_password:
                    pw_hash = generate_password_hash(new_password, method="pbkdf2:sha256")
                    cur.execute(
                        """
                        UPDATE users
                        SET full_name = %s, email = %s, phone = %s, address = %s, city = %s, password_hash = %s
                        WHERE user_id = %s
                        """,
                        (full_name, email, phone, address, city, pw_hash, user["user_id"]),
                    )
                else:
                    cur.execute(
                        """
                        UPDATE users
                        SET full_name = %s, email = %s, phone = %s, address = %s, city = %s
                        WHERE user_id = %s
                        """,
                        (full_name, email, phone, address, city, user["user_id"]),
                    )
            invalidate_current_user_cache()
            flash("Account information updated.", "success")
            return redirect(url_for("account"))
        except Exception as exc:
            flash(format_db_error(exc), "danger")
            return render_template("account.html", user=form_user)

    return render_template("account.html", user=user)


# ---------------------------------------------------------------------------
# Shopping Cart (C3)
# ---------------------------------------------------------------------------


@app.route("/cart")
@customer_required
def view_cart():
    user_id = current_user()["user_id"]
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT ci.cart_item_id, ci.quantity, ci.added_at,
                   p.product_id, p.sku, p.name, p.brand, p.unit_price, p.stock_qty,
                   p.image_url, p.is_active, p.availability_status,
                   (ci.quantity * p.unit_price) AS line_total
            FROM cart_items ci
            JOIN vw_product_catalog p ON p.product_id = ci.product_id
            WHERE ci.user_id = %s
            ORDER BY ci.added_at DESC
            """,
            (user_id,),
        )
        items = cur.fetchall()
    subtotal = sum((Decimal(str(i["line_total"])) for i in items), Decimal("0.00"))
    has_stock_issue = any((not i["is_active"]) or (i["quantity"] > i["stock_qty"]) for i in items)
    return render_template(
        "cart.html",
        items=items,
        subtotal=subtotal,
        has_stock_issue=has_stock_issue,
    )


@app.route("/cart/add", methods=["POST"])
@customer_required
def add_to_cart():
    user_id = current_user()["user_id"]
    product_id = request.form.get("product_id", type=int)
    raw_qty = (request.form.get("quantity") or "1").strip()
    next_url = safe_next(request.form.get("next"), url_for("view_cart"))

    if not product_id or product_id < 1:
        flash("Please select a valid product.", "danger")
        return redirect(next_url)

    try:
        quantity = parse_int_field(raw_qty, "Quantity", min_val=1, max_val=10_000)
        with db_transaction() as (_, cur):
            cur.execute(
                "SELECT product_id, name, stock_qty, is_active FROM products WHERE product_id = %s FOR UPDATE",
                (product_id,),
            )
            prod = cur.fetchone()
            if not prod or not prod["is_active"]:
                raise ValueError("This product is currently unavailable.")

            cur.execute(
                "SELECT cart_item_id, quantity FROM cart_items WHERE user_id = %s AND product_id = %s FOR UPDATE",
                (user_id, product_id),
            )
            existing = cur.fetchone()
            new_qty = (existing["quantity"] + quantity) if existing else quantity

            if new_qty > prod["stock_qty"]:
                if existing:
                    raise ValueError(
                        f"Cannot add {quantity} more of '{prod['name']}': you already have "
                        f"{existing['quantity']} in your cart and only {prod['stock_qty']} in stock."
                    )
                raise ValueError(
                    f"Only {prod['stock_qty']} unit(s) of '{prod['name']}' available in stock."
                )

            if existing:
                cur.execute(
                    "UPDATE cart_items SET quantity = %s WHERE cart_item_id = %s",
                    (new_qty, existing["cart_item_id"]),
                )
            else:
                cur.execute(
                    "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (%s, %s, %s)",
                    (user_id, product_id, quantity),
                )
        flash(f"Added {quantity} × {prod['name']} to your cart.", "success")
    except Exception as exc:
        flash(format_db_error(exc), "danger")

    return redirect(next_url)


@app.route("/cart/update", methods=["POST"])
@customer_required
def update_cart():
    user_id = current_user()["user_id"]
    cart_item_id = request.form.get("cart_item_id", type=int)
    action = request.form.get("action", "update").strip()

    if not cart_item_id or cart_item_id < 1:
        flash("Invalid cart item.", "danger")
        return redirect(url_for("view_cart"))

    try:
        if action == "remove":
            with db_transaction() as (_, cur):
                cur.execute(
                    "DELETE FROM cart_items WHERE cart_item_id = %s AND user_id = %s",
                    (cart_item_id, user_id),
                )
            flash("Item removed from cart.", "info")
            return redirect(url_for("view_cart"))

        raw_qty = (request.form.get("quantity") or "").strip()
        if not raw_qty or not raw_qty.lstrip("-").isdigit():
            raise ValueError("Please enter a valid whole-number quantity.")
        quantity = int(raw_qty)
        if quantity > 10_000:
            raise ValueError("Quantity cannot exceed 10,000.")

        with db_transaction() as (_, cur):
            if quantity <= 0:
                cur.execute(
                    "DELETE FROM cart_items WHERE cart_item_id = %s AND user_id = %s",
                    (cart_item_id, user_id),
                )
                flash("Item removed from cart.", "info")
            else:
                cur.execute(
                    "UPDATE cart_items SET quantity = %s WHERE cart_item_id = %s AND user_id = %s",
                    (quantity, cart_item_id, user_id),
                )
                if cur.rowcount == 0:
                    flash("Cart item was not found.", "warning")
                else:
                    flash("Cart quantity updated.", "success")
    except Exception as exc:
        flash(format_db_error(exc), "danger")

    return redirect(url_for("view_cart"))


@app.route("/cart/clear", methods=["POST"])
@customer_required
def clear_cart():
    with db_transaction() as (_, cur):
        cur.execute("DELETE FROM cart_items WHERE user_id = %s", (current_user()["user_id"],))
    flash("Shopping cart cleared.", "info")
    return redirect(url_for("view_cart"))


# ---------------------------------------------------------------------------
# Transactional Checkout & Promo Validation (C4 + D3)
# ---------------------------------------------------------------------------


@app.route("/checkout", methods=["GET", "POST"])
@customer_required
def checkout():
    user = current_user()
    user_id = user["user_id"]

    def _load_cart_and_promo(promo_code_str):
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT ci.cart_item_id, ci.quantity, p.product_id, p.sku, p.name,
                       p.unit_price, p.stock_qty, p.is_active,
                       (ci.quantity * p.unit_price) AS line_total
                FROM cart_items ci
                JOIN products p ON p.product_id = ci.product_id
                WHERE ci.user_id = %s
                ORDER BY ci.added_at DESC
                """,
                (user_id,),
            )
            items = cur.fetchall()
            subtotal = sum((Decimal(str(i["line_total"])) for i in items), Decimal("0.00"))

            promo = None
            promo_error = None
            discount = Decimal("0.00")
            if promo_code_str:
                cur.execute(
                    "SELECT * FROM promo_codes WHERE UPPER(code) = UPPER(%s)",
                    (promo_code_str,),
                )
                promo = cur.fetchone()
                valid, err = _validate_promo_for_subtotal(promo, subtotal)
                if valid:
                    discount = _compute_discount(subtotal, promo)
                else:
                    promo_error = err
                    promo = None
        total = subtotal - discount
        return items, subtotal, promo, promo_error, discount, total

    promo_input = request.args.get("promo", "").strip().upper()
    shipping_address = user.get("address") or ""
    shipping_city = user.get("city") or ""
    payment_method = "CREDIT_CARD"
    already_flashed_error = False

    if request.method == "POST":
        action = request.form.get("action", "place_order")
        promo_input = request.form.get("promo_code", "").strip().upper()
        shipping_address = request.form.get("shipping_address", "").strip()
        shipping_city = request.form.get("shipping_city", "").strip()
        raw_payment_method = request.form.get("payment_method", "CREDIT_CARD").strip()
        payment_method = (
            raw_payment_method if raw_payment_method in VALID_PAYMENT_METHODS else "CREDIT_CARD"
        )

        if action == "apply_promo":
            items, subtotal, promo, promo_error, discount, total = _load_cart_and_promo(promo_input)
            if not items:
                flash("Your shopping cart is empty.", "warning")
                return redirect(url_for("view_cart"))
            if not promo_input:
                flash("Please enter a promo code to apply.", "warning")
            elif promo_error:
                flash(promo_error, "danger")
            elif promo:
                flash(f"Promo '{promo['code']}' applied (-${discount:.2f}).", "success")
            return render_template(
                "checkout.html",
                user=user,
                items=items,
                subtotal=subtotal,
                promo=promo,
                promo_input=promo_input,
                discount=discount,
                total=total,
                shipping_address=shipping_address or user.get("address") or "",
                shipping_city=shipping_city or user.get("city") or "",
                payment_method=payment_method,
            )

        # Finalize checkout inside an atomic MySQL transaction
        try:
            if raw_payment_method not in VALID_PAYMENT_METHODS:
                raise ValueError("Please choose a valid payment method.")
            if len(shipping_address) < 2:
                raise ValueError("Please provide a valid shipping address (at least 2 characters).")
            if len(shipping_address) > 255:
                raise ValueError("Shipping address cannot exceed 255 characters.")
            if len(shipping_city) < 2:
                raise ValueError("Please provide a valid shipping city (at least 2 characters).")
            if len(shipping_city) > 100:
                raise ValueError("Shipping city cannot exceed 100 characters.")

            with db_transaction() as (_, cur):
                # Lock cart items and product rows to prevent race conditions
                cur.execute(
                    """
                    SELECT ci.product_id, ci.quantity, p.name, p.unit_price, p.stock_qty, p.is_active
                    FROM cart_items ci
                    JOIN products p ON p.product_id = ci.product_id
                    WHERE ci.user_id = %s
                    FOR UPDATE
                    """,
                    (user_id,),
                )
                cart_rows = cur.fetchall()
                if not cart_rows:
                    raise ValueError("Your shopping cart is empty.")

                subtotal = Decimal("0.00")
                for row in cart_rows:
                    if not row["is_active"]:
                        raise ValueError(
                            f"'{row['name']}' is no longer available. Please remove it from your cart."
                        )
                    if row["quantity"] > row["stock_qty"]:
                        raise ValueError(
                            f"Insufficient stock for '{row['name']}' (available: {row['stock_qty']})."
                        )
                    subtotal += Decimal(str(row["unit_price"])) * int(row["quantity"])

                promo_id = None
                discount = Decimal("0.00")
                if promo_input:
                    cur.execute(
                        "SELECT * FROM promo_codes WHERE UPPER(code) = UPPER(%s) FOR UPDATE",
                        (promo_input,),
                    )
                    promo = cur.fetchone()
                    valid, err = _validate_promo_for_subtotal(promo, subtotal)
                    if not valid:
                        raise ValueError(err)
                    promo_id = promo["promo_code_id"]
                    discount = _compute_discount(subtotal, promo)

                total = subtotal - discount
                order_status = "PAID"
                payment_status = "PENDING" if payment_method == "CASH_ON_DELIVERY" else "COMPLETED"

                # Insert order header (triggers validate promo & increment current_uses)
                cur.execute(
                    """
                    INSERT INTO orders
                        (customer_id, promo_code_id, status, shipping_address, shipping_city,
                         subtotal_amount, discount_amount, total_amount)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        user_id,
                        promo_id,
                        order_status,
                        shipping_address,
                        shipping_city,
                        subtotal,
                        discount,
                        total,
                    ),
                )
                order_id = cur.lastrowid

                # Insert order items (triggers verify stock and deduct products.stock_qty)
                for row in cart_rows:
                    cur.execute(
                        """
                        INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (order_id, row["product_id"], row["quantity"], row["unit_price"]),
                    )

                # Record payment
                tx_ref = f"TXN-VE-{uuid.uuid4().hex[:10].upper()}"
                cur.execute(
                    """
                    INSERT INTO payments (order_id, payment_method, amount, payment_status, transaction_ref)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (order_id, payment_method, total, payment_status, tx_ref),
                )

                # Clear customer cart atomically within the same transaction
                cur.execute("DELETE FROM cart_items WHERE user_id = %s", (user_id,))

            flash(f"Order #{order_id} placed successfully! Transaction ref: {tx_ref}", "success")
            return redirect(url_for("order_detail", order_id=order_id))

        except ValueError as err:
            flash(str(err), "danger")
            already_flashed_error = True
        except Exception as exc:
            flash(f"Checkout failed and was rolled back: {format_db_error(exc)}", "danger")
            already_flashed_error = True

    items, subtotal, promo, promo_error, discount, total = _load_cart_and_promo(promo_input)
    if not items:
        if not already_flashed_error:
            flash("Your cart is empty. Add products before checking out.", "warning")
        return redirect(url_for("index"))
    if promo_error and not already_flashed_error:
        flash(promo_error, "danger")

    return render_template(
        "checkout.html",
        user=user,
        items=items,
        subtotal=subtotal,
        promo=promo,
        promo_input=promo_input,
        discount=discount,
        total=total,
        shipping_address=shipping_address,
        shipping_city=shipping_city,
        payment_method=payment_method,
    )


# ---------------------------------------------------------------------------
# Customer Past Orders (C5)
# ---------------------------------------------------------------------------


@app.route("/orders")
@customer_required
def my_orders():
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT o.*, pc.code AS promo_code,
                   pay.payment_method, pay.payment_status, pay.transaction_ref,
                   (SELECT COALESCE(SUM(oi.quantity), 0) FROM order_items oi WHERE oi.order_id = o.order_id) AS item_count
            FROM orders o
            LEFT JOIN promo_codes pc ON pc.promo_code_id = o.promo_code_id
            LEFT JOIN payments pay ON pay.order_id = o.order_id
            WHERE o.customer_id = %s
            ORDER BY o.order_date DESC, o.order_id DESC
            """,
            (current_user()["user_id"],),
        )
        orders = cur.fetchall()
    return render_template("orders.html", orders=orders)


@app.route("/orders/<int:order_id>")
@login_required
def order_detail(order_id):
    user = current_user()
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT o.*, u.full_name AS customer_name, u.email AS customer_email, u.phone AS customer_phone,
                   pc.code AS promo_code,
                   pay.payment_method, pay.payment_status, pay.transaction_ref, pay.paid_at
            FROM orders o
            JOIN users u ON u.user_id = o.customer_id
            LEFT JOIN promo_codes pc ON pc.promo_code_id = o.promo_code_id
            LEFT JOIN payments pay ON pay.order_id = o.order_id
            WHERE o.order_id = %s
            """,
            (order_id,),
        )
        order = cur.fetchone()
        if not order:
            flash("Order not found.", "warning")
            return redirect(url_for("admin_dashboard" if user["role"] == "ADMIN" else "my_orders"))

        if user["role"] != "ADMIN" and order["customer_id"] != user["user_id"]:
            flash("You do not have permission to view that order.", "danger")
            return redirect(url_for("my_orders"))

        cur.execute(
            """
            SELECT oi.*, p.sku, p.name AS product_name, p.brand,
                   (oi.quantity * oi.unit_price) AS line_total
            FROM order_items oi
            JOIN products p ON p.product_id = oi.product_id
            WHERE oi.order_id = %s
            ORDER BY oi.order_item_id ASC
            """,
            (order_id,),
        )
        items = cur.fetchall()

    return render_template("order_detail.html", order=order, items=items)


# ---------------------------------------------------------------------------
# Admin Dashboard & Features (A1 - A5)
# ---------------------------------------------------------------------------


@app.route("/admin")
@admin_required
def admin_dashboard():
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(total_amount), 0.00) AS total_revenue,
                COALESCE(SUM(discount_amount), 0.00) AS total_discounts
            FROM orders
            WHERE status <> 'CANCELLED'
            """
        )
        sales_kpi = cur.fetchone()

        cur.execute("SELECT COUNT(*) AS cnt FROM products WHERE is_active = 1")
        active_products = cur.fetchone()["cnt"]

        cur.execute("SELECT * FROM vw_low_stock_products")
        low_stock_items = cur.fetchall()

        cur.execute("SELECT * FROM vw_pending_supplier_orders")
        pending_pos = cur.fetchall()

        cur.execute(
            """
            SELECT o.order_id, o.order_date, o.total_amount, o.status, u.full_name AS customer_name
            FROM orders o
            JOIN users u ON u.user_id = o.customer_id
            ORDER BY o.order_date DESC, o.order_id DESC
            LIMIT 6
            """
        )
        recent_orders = cur.fetchall()

    return render_template(
        "admin/dashboard.html",
        sales_kpi=sales_kpi,
        active_products=active_products,
        low_stock_items=low_stock_items,
        pending_pos=pending_pos,
        recent_orders=recent_orders,
    )


# --- A1 Products + C2 Admin Search ---


@app.route("/admin/products")
@admin_required
def admin_products():
    q = request.args.get("q", "").strip()
    category_id = request.args.get("category_id", "").strip()
    status_filter = request.args.get("status", "all").strip()

    sql = "SELECT * FROM vw_product_catalog WHERE 1=1"
    params = []

    if q:
        like = f"%{q}%"
        sql += " AND (name LIKE %s OR brand LIKE %s OR sku LIKE %s OR supplier_name LIKE %s)"
        params.extend([like, like, like, like])
    if category_id.isdigit():
        sql += " AND category_id = %s"
        params.append(int(category_id))
    if status_filter == "low_stock":
        sql += " AND availability_status IN ('LOW_STOCK', 'OUT_OF_STOCK')"
    elif status_filter == "inactive":
        sql += " AND is_active = 0"
    elif status_filter == "active":
        sql += " AND is_active = 1"

    sql += " ORDER BY product_id ASC"

    with db_cursor() as cur:
        cur.execute("SELECT category_id, name FROM categories ORDER BY name")
        categories = cur.fetchall()
        cur.execute(sql, params)
        products = cur.fetchall()

    return render_template(
        "admin/products.html",
        products=products,
        categories=categories,
        q=q,
        category_id=category_id,
        status_filter=status_filter,
    )


def _product_form_draft(form, fallback=None):
    base = dict(fallback) if fallback else {}
    base.update(
        {
            "sku": (form.get("sku") or "").strip().upper(),
            "name": (form.get("name") or "").strip(),
            "brand": (form.get("brand") or "").strip(),
            "category_id": form.get("category_id", type=int) or base.get("category_id"),
            "supplier_id": form.get("supplier_id", type=int) or base.get("supplier_id"),
            "unit_price": (form.get("unit_price") or "").strip(),
            "cost_price": (form.get("cost_price") or "").strip(),
            "image_url": (form.get("image_url") or "/static/img/products/laptop.svg").strip(),
            "stock_qty": (form.get("stock_qty") or "0").strip(),
            "reorder_level": (form.get("reorder_level") or "0").strip(),
            "is_active": 1 if form.get("is_active") == "1" else 0,
            "description": (form.get("description") or "").strip(),
        }
    )
    return base


@app.route("/admin/products/new", methods=["GET", "POST"])
@admin_required
def admin_product_new():
    with db_cursor() as cur:
        cur.execute("SELECT category_id, name FROM categories ORDER BY name")
        categories = cur.fetchall()
        cur.execute("SELECT supplier_id, name FROM suppliers ORDER BY name")
        suppliers = cur.fetchall()

    draft = None
    if request.method == "POST":
        draft = _product_form_draft(request.form)
        try:
            data = parse_product_form(request.form)
            with db_transaction() as (_, cur):
                cur.execute(
                    """
                    INSERT INTO products
                        (sku, name, brand, description, category_id, supplier_id,
                         unit_price, cost_price, stock_qty, reorder_level, image_url, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        data["sku"],
                        data["name"],
                        data["brand"],
                        data["description"],
                        data["category_id"],
                        data["supplier_id"],
                        data["unit_price"],
                        data["cost_price"],
                        data["stock_qty"],
                        data["reorder_level"],
                        data["image_url"],
                        data["is_active"],
                    ),
                )
            flash(f"Product '{data['name']}' created successfully.", "success")
            return redirect(url_for("admin_products"))
        except Exception as exc:
            flash(format_db_error(exc), "danger")

    return render_template(
        "admin/product_form.html",
        product=draft,
        is_edit=False,
        categories=categories,
        suppliers=suppliers,
        product_images=PRODUCT_IMAGES,
    )


@app.route("/admin/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_product_edit(product_id):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM products WHERE product_id = %s", (product_id,))
        product = cur.fetchone()
        if not product:
            flash("Product not found.", "warning")
            return redirect(url_for("admin_products"))
        cur.execute("SELECT category_id, name FROM categories ORDER BY name")
        categories = cur.fetchall()
        cur.execute("SELECT supplier_id, name FROM suppliers ORDER BY name")
        suppliers = cur.fetchall()

    if request.method == "POST":
        product = _product_form_draft(request.form, fallback=product)
        try:
            data = parse_product_form(request.form)
            with db_transaction() as (_, cur):
                cur.execute(
                    """
                    UPDATE products
                    SET sku = %s, name = %s, brand = %s, description = %s,
                        category_id = %s, supplier_id = %s,
                        unit_price = %s, cost_price = %s,
                        stock_qty = %s, reorder_level = %s,
                        image_url = %s, is_active = %s
                    WHERE product_id = %s
                    """,
                    (
                        data["sku"],
                        data["name"],
                        data["brand"],
                        data["description"],
                        data["category_id"],
                        data["supplier_id"],
                        data["unit_price"],
                        data["cost_price"],
                        data["stock_qty"],
                        data["reorder_level"],
                        data["image_url"],
                        data["is_active"],
                        product_id,
                    ),
                )
            flash(f"Product '{data['name']}' updated successfully.", "success")
            return redirect(url_for("admin_products"))
        except Exception as exc:
            flash(format_db_error(exc), "danger")

    return render_template(
        "admin/product_form.html",
        product=product,
        is_edit=True,
        categories=categories,
        suppliers=suppliers,
        product_images=PRODUCT_IMAGES,
    )


# --- A2 Stock Tracking & Reordering ---


@app.route("/admin/stock")
@admin_required
def admin_stock():
    with db_cursor() as cur:
        cur.execute("SELECT * FROM vw_low_stock_products")
        low_stock = cur.fetchall()
        cur.execute("SELECT * FROM vw_product_catalog ORDER BY stock_qty ASC, name ASC")
        all_products = cur.fetchall()
        cur.execute("SELECT supplier_id, name FROM suppliers ORDER BY name")
        suppliers = cur.fetchall()
    return render_template(
        "admin/stock.html",
        low_stock=low_stock,
        all_products=all_products,
        suppliers=suppliers,
    )


@app.route("/admin/supplier-orders/create", methods=["POST"])
@admin_required
def admin_create_supplier_order():
    admin_id = current_user()["user_id"]
    product_id = request.form.get("product_id", type=int)
    raw_qty = (request.form.get("quantity") or "").strip()
    raw_expected_date = (request.form.get("expected_date") or "").strip()

    if not product_id or product_id < 1:
        flash("Please specify a valid product to reorder.", "danger")
        return redirect(url_for("admin_stock"))

    try:
        quantity = parse_int_field(raw_qty, "Reorder quantity", min_val=1, max_val=100_000)
        notes = validate_optional_text(request.form.get("notes"), "Notes", 255)
        expected_date = None
        if raw_expected_date:
            try:
                expected_date = datetime.strptime(raw_expected_date, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("Expected date must be in YYYY-MM-DD format.")

        with db_transaction() as (_, cur):
            cur.execute(
                "SELECT product_id, name, supplier_id, cost_price FROM products WHERE product_id = %s FOR UPDATE",
                (product_id,),
            )
            prod = cur.fetchone()
            if not prod:
                raise ValueError("Product not found.")

            cur.execute(
                """
                INSERT INTO supplier_orders (supplier_id, admin_id, expected_date, status, notes)
                VALUES (%s, %s, %s, 'PENDING', %s)
                """,
                (prod["supplier_id"], admin_id, expected_date, notes),
            )
            po_id = cur.lastrowid

            cur.execute(
                """
                INSERT INTO supplier_order_items (supplier_order_id, product_id, quantity, unit_cost)
                VALUES (%s, %s, %s, %s)
                """,
                (po_id, prod["product_id"], quantity, prod["cost_price"]),
            )
        flash(
            f"Created Supplier Order #{po_id} for {quantity} × {prod['name']}.",
            "success",
        )
        return redirect(url_for("admin_supplier_orders"))
    except Exception as exc:
        flash(format_db_error(exc), "danger")

    return redirect(url_for("admin_stock"))


# --- A3 Supplier Orders Confirmation ---


@app.route("/admin/supplier-orders")
@admin_required
def admin_supplier_orders():
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT so.*, s.name AS supplier_name, s.email AS supplier_email, s.phone AS supplier_phone,
                   u.full_name AS admin_name,
                   COALESCE(SUM(soi.quantity), 0) AS total_units,
                   COALESCE(SUM(soi.quantity * soi.unit_cost), 0.00) AS total_cost
            FROM supplier_orders so
            JOIN suppliers s ON s.supplier_id = so.supplier_id
            JOIN users u ON u.user_id = so.admin_id
            LEFT JOIN supplier_order_items soi ON soi.supplier_order_id = so.supplier_order_id
            GROUP BY so.supplier_order_id, so.supplier_id, so.admin_id, so.order_date,
                     so.expected_date, so.status, so.received_at, so.notes,
                     s.name, s.email, s.phone, u.full_name
            ORDER BY FIELD(so.status, 'PENDING', 'RECEIVED', 'CANCELLED'), so.order_date DESC
            """
        )
        orders = cur.fetchall()

        cur.execute(
            """
            SELECT soi.*, p.sku, p.name AS product_name, p.stock_qty
            FROM supplier_order_items soi
            JOIN products p ON p.product_id = soi.product_id
            ORDER BY soi.supplier_order_item_id ASC
            """
        )
        all_items = cur.fetchall()

    items_by_po = {}
    for item in all_items:
        items_by_po.setdefault(item["supplier_order_id"], []).append(item)

    return render_template(
        "admin/supplier_orders.html",
        orders=orders,
        items_by_po=items_by_po,
    )


@app.route("/admin/supplier-orders/<int:supplier_order_id>/confirm", methods=["POST"])
@admin_required
def admin_confirm_supplier_order(supplier_order_id):
    """Confirm arrival inside a transaction; DB trigger updates product stock."""
    try:
        with db_transaction() as (_, cur):
            cur.execute(
                "SELECT supplier_order_id, status FROM supplier_orders WHERE supplier_order_id = %s FOR UPDATE",
                (supplier_order_id,),
            )
            po = cur.fetchone()
            if not po:
                raise ValueError("Supplier order not found.")
            if po["status"] != "PENDING":
                raise ValueError(f"Supplier order #{supplier_order_id} is already {po['status']}.")

            cur.execute(
                "UPDATE supplier_orders SET status = 'RECEIVED' WHERE supplier_order_id = %s",
                (supplier_order_id,),
            )
        flash(
            f"Supplier Order #{supplier_order_id} confirmed as RECEIVED. Product stock has been updated.",
            "success",
        )
    except ValueError as err:
        flash(str(err), "warning")
    except Exception as exc:
        flash(format_db_error(exc), "danger")

    return redirect(url_for("admin_supplier_orders"))


@app.route("/admin/supplier-orders/<int:supplier_order_id>/cancel", methods=["POST"])
@admin_required
def admin_cancel_supplier_order(supplier_order_id):
    try:
        with db_transaction() as (_, cur):
            cur.execute(
                "SELECT status FROM supplier_orders WHERE supplier_order_id = %s FOR UPDATE",
                (supplier_order_id,),
            )
            po = cur.fetchone()
            if not po or po["status"] != "PENDING":
                raise ValueError("Only PENDING supplier orders can be cancelled.")
            cur.execute(
                "UPDATE supplier_orders SET status = 'CANCELLED' WHERE supplier_order_id = %s",
                (supplier_order_id,),
            )
        flash(f"Supplier Order #{supplier_order_id} cancelled.", "info")
    except Exception as exc:
        flash(format_db_error(exc), "danger")

    return redirect(url_for("admin_supplier_orders"))


# --- A4 Promo Codes ---


@app.route("/admin/promos", methods=["GET", "POST"])
@admin_required
def admin_promos():
    now_str = datetime.now().strftime("%Y-%m-%dT00:00")
    form_draft = {
        "code": "",
        "description": "",
        "is_active": "1",
        "discount_type": "PERCENT",
        "discount_value": "",
        "min_order_amount": "0.00",
        "max_uses": "",
        "valid_from": now_str,
        "valid_until": "",
    }

    if request.method == "POST":
        form_draft = {
            "code": request.form.get("code", "").strip().upper(),
            "description": request.form.get("description", "").strip(),
            "is_active": request.form.get("is_active", "1"),
            "discount_type": request.form.get("discount_type", "PERCENT"),
            "discount_value": request.form.get("discount_value", "").strip(),
            "min_order_amount": request.form.get("min_order_amount", "0.00").strip(),
            "max_uses": request.form.get("max_uses", "").strip(),
            "valid_from": request.form.get("valid_from", "").strip(),
            "valid_until": request.form.get("valid_until", "").strip(),
        }

        try:
            data = parse_promo_form(request.form)
            with db_transaction() as (_, cur):
                cur.execute(
                    """
                    INSERT INTO promo_codes
                        (code, description, discount_type, discount_value, min_order_amount,
                         max_uses, valid_from, valid_until, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        data["code"],
                        data["description"],
                        data["discount_type"],
                        data["discount_value"],
                        data["min_order_amount"],
                        data["max_uses"],
                        data["valid_from"],
                        data["valid_until"],
                        data["is_active"],
                    ),
                )
            flash(f"Promo code '{data['code']}' created.", "success")
            return redirect(url_for("admin_promos"))
        except Exception as exc:
            flash(format_db_error(exc), "danger")

    with db_cursor() as cur:
        cur.execute("SELECT * FROM vw_promo_code_usage ORDER BY promo_code_id DESC")
        promos = cur.fetchall()

    return render_template(
        "admin/promos.html",
        promos=promos,
        now_str=now_str,
        form_draft=form_draft,
    )


@app.route("/admin/promos/<int:promo_code_id>/toggle", methods=["POST"])
@admin_required
def admin_toggle_promo(promo_code_id):
    try:
        with db_transaction() as (_, cur):
            cur.execute(
                "UPDATE promo_codes SET is_active = 1 - is_active WHERE promo_code_id = %s",
                (promo_code_id,),
            )
            updated = cur.rowcount
        if updated:
            flash("Promo code status updated.", "success")
        else:
            flash("Promo code not found.", "warning")
    except Exception as exc:
        flash(format_db_error(exc), "danger")
    return redirect(url_for("admin_promos"))


@app.route("/admin/promos/<int:promo_code_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit_promo(promo_code_id):
    with db_cursor() as cur:
        cur.execute("SELECT * FROM promo_codes WHERE promo_code_id = %s", (promo_code_id,))
        promo = cur.fetchone()
    if not promo:
        flash("Promo code not found.", "warning")
        return redirect(url_for("admin_promos"))

    form_values = {
        "code": promo["code"],
        "is_active": str(promo["is_active"]),
        "description": promo["description"] or "",
        "discount_type": promo["discount_type"],
        "discount_value": str(promo["discount_value"]),
        "min_order_amount": str(promo["min_order_amount"]),
        "max_uses": "" if promo["max_uses"] is None else str(promo["max_uses"]),
        "valid_from": promo["valid_from"].strftime("%Y-%m-%dT%H:%M"),
        "valid_until": promo["valid_until"].strftime("%Y-%m-%dT%H:%M"),
    }

    if request.method == "POST":
        form_values = {
            "code": request.form.get("code", "").strip().upper(),
            "is_active": request.form.get("is_active", "1"),
            "description": request.form.get("description", "").strip(),
            "discount_type": request.form.get("discount_type", "PERCENT"),
            "discount_value": request.form.get("discount_value", "").strip(),
            "min_order_amount": request.form.get("min_order_amount", "0.00").strip(),
            "max_uses": request.form.get("max_uses", "").strip(),
            "valid_from": request.form.get("valid_from", "").strip(),
            "valid_until": request.form.get("valid_until", "").strip(),
        }
        try:
            data = parse_promo_form(request.form, current_uses=promo["current_uses"])
            with db_transaction() as (_, cur):
                cur.execute(
                    """
                    UPDATE promo_codes
                    SET code = %s, description = %s, discount_type = %s,
                        discount_value = %s, min_order_amount = %s,
                        max_uses = %s, valid_from = %s, valid_until = %s, is_active = %s
                    WHERE promo_code_id = %s
                    """,
                    (
                        data["code"],
                        data["description"],
                        data["discount_type"],
                        data["discount_value"],
                        data["min_order_amount"],
                        data["max_uses"],
                        data["valid_from"],
                        data["valid_until"],
                        data["is_active"],
                        promo_code_id,
                    ),
                )
            flash(f"Promo code '{data['code']}' updated.", "success")
            return redirect(url_for("admin_promos"))
        except Exception as exc:
            flash(format_db_error(exc), "danger")

    return render_template("admin/promo_edit.html", promo=promo, form_values=form_values)


# --- A5 Reports ---


@app.route("/admin/reports")
@admin_required
def admin_reports():
    with db_cursor() as cur:
        # 1. Sales Report
        cur.execute(
            """
            SELECT
                COUNT(*) AS order_count,
                COALESCE(SUM(subtotal_amount), 0.00) AS gross_sales,
                COALESCE(SUM(discount_amount), 0.00) AS total_discounts,
                COALESCE(SUM(total_amount), 0.00) AS net_revenue,
                COALESCE(AVG(total_amount), 0.00) AS avg_order_value
            FROM orders
            WHERE status <> 'CANCELLED'
            """
        )
        sales_summary = cur.fetchone()

        cur.execute(
            """
            SELECT DATE(order_date) AS sale_date,
                   COUNT(*) AS orders_count,
                   SUM(subtotal_amount) AS gross_sales,
                   SUM(discount_amount) AS discounts,
                   SUM(total_amount) AS net_revenue
            FROM orders
            WHERE status <> 'CANCELLED'
            GROUP BY DATE(order_date)
            ORDER BY sale_date DESC
            """
        )
        daily_sales = cur.fetchall()

        cur.execute(
            """
            SELECT c.name AS category_name,
                   COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity ELSE 0 END), 0) AS units_sold,
                   COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity * oi.unit_price ELSE 0.00 END), 0.00) AS revenue
            FROM categories c
            LEFT JOIN products p ON p.category_id = c.category_id
            LEFT JOIN order_items oi ON oi.product_id = p.product_id
            LEFT JOIN orders o ON o.order_id = oi.order_id AND o.status <> 'CANCELLED'
            GROUP BY c.category_id, c.name
            ORDER BY revenue DESC
            """
        )
        category_sales = cur.fetchall()

        # 2. Top Customers
        cur.execute("SELECT * FROM vw_top_customers")
        top_customers = cur.fetchall()

        # 3. Best Sellers
        cur.execute("SELECT * FROM vw_best_sellers")
        best_sellers = cur.fetchall()

        # 4. Pending Supplier Orders
        cur.execute("SELECT * FROM vw_pending_supplier_orders")
        pending_supplier_orders = cur.fetchall()

        # 5. Promo Code Usage
        cur.execute("SELECT * FROM vw_promo_code_usage")
        promo_usage = cur.fetchall()

    return render_template(
        "admin/reports.html",
        sales_summary=sales_summary,
        daily_sales=daily_sales,
        category_sales=category_sales,
        top_customers=top_customers,
        best_sellers=best_sellers,
        pending_supplier_orders=pending_supplier_orders,
        promo_usage=promo_usage,
    )


if __name__ == "__main__":
    raw_port = (os.environ.get("PORT") or "5050").strip()
    try:
        port = int(raw_port)
    except ValueError:
        port = 5050
    app.run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
