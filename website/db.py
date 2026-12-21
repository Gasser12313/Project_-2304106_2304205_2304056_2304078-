"""Database connection and transaction utilities for VoltEdge Electronics."""

import os
from contextlib import contextmanager
import pymysql
from pymysql.cursors import DictCursor


CHECK_CONSTRAINT_MESSAGES = {
    "chk_users_full_name": "Full name must be at least 2 characters.",
    "users_chk_1": "Full name must be at least 2 characters.",
    "chk_users_email": "Please enter a valid email address (e.g. name@example.com).",
    "users_chk_2": "Please enter a valid email address (e.g. name@example.com).",
    "chk_users_phone": "Phone number must contain digits only (0-9).",
    "users_chk_3": "Phone number must contain digits only (0-9).",
    "chk_categories_name": "Category name must be at least 2 characters.",
    "chk_suppliers_name": "Supplier name must be at least 2 characters.",
    "chk_suppliers_email": "Please enter a valid supplier email address.",
    "chk_suppliers_phone": "Supplier phone number must contain digits only (0-9).",
    "chk_products_sku": "Product SKU is required.",
    "chk_products_name": "Product name must be at least 2 characters.",
    "chk_products_brand": "Product brand is required.",
    "chk_products_unit_price": "Unit price must be greater than 0.",
    "products_chk_1": "Unit price must be greater than 0.",
    "chk_products_cost_price": "Supplier cost price must be greater than 0.",
    "products_chk_2": "Supplier cost price must be greater than 0.",
    "chk_products_stock_qty": "Stock quantity cannot be negative.",
    "products_chk_3": "Stock quantity cannot be negative.",
    "chk_products_reorder_level": "Reorder level cannot be negative.",
    "products_chk_4": "Reorder level cannot be negative.",
    "chk_products_is_active": "Invalid product visibility status.",
    "chk_cart_items_quantity": "Cart quantity must be at least 1.",
    "chk_promo_codes_code": "Promo code must be at least 2 characters with no spaces.",
    "chk_promo_codes_discount_value": "Promo discount value must be greater than 0.",
    "promo_codes_chk_1": "Promo discount value must be greater than 0.",
    "chk_promo_codes_percent_max": "Percentage discount cannot exceed 100%.",
    "promo_codes_chk_2": "Percentage discount cannot exceed 100%.",
    "chk_promo_codes_min_order": "Minimum order amount cannot be negative.",
    "promo_codes_chk_3": "Minimum order amount cannot be negative.",
    "chk_promo_codes_current_uses": "Promo code usage count cannot be negative.",
    "chk_promo_codes_max_uses": "Max uses must be a positive whole number and not less than current uses.",
    "promo_codes_chk_5": "Max uses must be a positive whole number and not less than current uses.",
    "chk_promo_codes_dates": "'Valid Until' must be on or after 'Valid From'.",
    "promo_codes_chk_6": "'Valid Until' must be on or after 'Valid From'.",
    "chk_promo_codes_is_active": "Invalid promo code status.",
    "chk_orders_shipping_address": "Shipping address must be at least 2 characters.",
    "chk_orders_shipping_city": "Shipping city must be at least 2 characters.",
    "chk_orders_subtotal": "Order subtotal cannot be negative.",
    "chk_orders_discount": "Order discount cannot be negative or exceed the subtotal.",
    "chk_orders_total": "Order total does not match subtotal minus discount.",
    "chk_order_items_quantity": "Order item quantity must be at least 1.",
    "chk_order_items_unit_price": "Order item unit price must be greater than 0.",
    "chk_payments_amount": "Payment amount cannot be negative.",
    "chk_payments_tx_ref": "Payment transaction reference is invalid.",
    "chk_supplier_order_items_qty": "Reorder quantity must be at least 1.",
    "chk_supplier_order_items_cost": "Supplier unit cost must be greater than 0.",
}


def _connection_kwargs():
    """Build PyMySQL connection kwargs from environment variables."""
    unix_socket = os.environ.get("DB_UNIX_SOCKET", "").strip()
    if not unix_socket and not os.environ.get("DB_HOST"):
        default_sock = "/var/lib/mysql/mysql.sock"
        if os.path.exists(default_sock):
            unix_socket = default_sock

    raw_port = (os.environ.get("DB_PORT") or "3306").strip()
    try:
        port = int(raw_port)
    except ValueError:
        port = 3306

    kwargs = {
        "user": os.environ.get("DB_USER") or "root",
        "password": os.environ.get("DB_PASSWORD", ""),
        "database": os.environ.get("DB_NAME") or "voltedge_ecommerce",
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
    }
    if unix_socket:
        kwargs["unix_socket"] = unix_socket
    else:
        kwargs["host"] = (os.environ.get("DB_HOST") or "127.0.0.1").strip()
        kwargs["port"] = port
    return kwargs


def get_connection():
    """Open a new MySQL connection."""
    return pymysql.connect(**_connection_kwargs())


@contextmanager
def db_cursor(commit=False):
    """Yield a DictCursor inside a managed connection (auto-rollback on error)."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def db_transaction():
    """Yield (conn, cur) inside an explicit database transaction."""
    conn = get_connection()
    try:
        conn.begin()
        with conn.cursor() as cur:
            yield conn, cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def format_db_error(exc):
    """Extract a clean, user-friendly message from a PyMySQL or validation exception."""
    if isinstance(exc, ValueError):
        return str(exc)

    if hasattr(exc, "args") and len(exc.args) >= 2:
        code, msg = exc.args[0], str(exc.args[1])
        lower_msg = msg.lower()

        if code == 1644:  # Trigger SIGNAL SQLSTATE '45000'
            return msg

        if code == 1062:  # Duplicate entry
            if "email" in lower_msg:
                return "An account with this email address already exists."
            if "sku" in lower_msg:
                return "A product with this SKU already exists."
            if "code" in lower_msg:
                return "A promo code with this code already exists."
            if "transaction_ref" in lower_msg:
                return "Duplicate payment transaction reference. Please try again."
            return "A record with that unique value already exists."

        if code == 1451:
            return "Cannot delete or modify this record because it is referenced by existing orders."
        if code in (1213, 1205):  # deadlock / lock wait timeout
            return "The system was busy processing another request. Please try again."
        if code in (1265, 1366, 1292):
            return "One of the values you entered is not in a valid format."
        if code == 1406:
            return "One of the values you entered exceeds the maximum allowed length."
        if code == 1264:
            return "One of the numbers you entered is out of the allowed range."
        if code == 1048:
            return "A required field is missing."
        if code == 1452:
            return "A selected related record (category, supplier, or product) does not exist."
        if code in (2002, 2003, 1045, 1049):
            return "Database connection unavailable. Please verify that MySQL is running and properly configured."

        if code == 3819:  # Check constraint violation
            for constraint_name, friendly in CHECK_CONSTRAINT_MESSAGES.items():
                if constraint_name.lower() in lower_msg:
                    return friendly
            return "One of the entered values violated a validation rule. Please review your inputs."

        return "Could not complete the database operation. Please check your inputs and try again."

    return str(exc)
