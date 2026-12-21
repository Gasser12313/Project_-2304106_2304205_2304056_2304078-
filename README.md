# VoltEdge Electronics — E-Commerce Order Processing System

An end-to-end **E-Commerce Order Processing System** built for the **Introduction to Database Systems** course project.  
The system models an electronics online store (**VoltEdge Electronics**) with a **3NF/BCNF MySQL 8.4 database** (constraints, triggers, views, and ACID transactions) and a **Python Flask** web application covering all Admin and Customer features.

---

## Project Structure

```text
project-group-1/
├── database_DDL.sql       # Schema creation: 11 normalized tables, CHECK/FK constraints, 10 triggers, 6 views
├── database_DML.sql       # Sample dataset covering every customer and admin feature
├── report.pdf             # Full project report: features, ERD, relational schema, 3NF proof, and screens
├── README.md              # Step-by-step setup and execution guide
└── website/
    ├── app.py             # Flask web application & transactional endpoints
    ├── db.py              # MySQL PyMySQL connection & transaction helpers
    ├── requirements.txt   # Python dependencies
    ├── .env.example       # Sample environment configuration
    ├── static/            # Stylesheet and product SVG illustrations
    └── templates/         # Customer storefront and Admin management templates
```

---

## Prerequisites

- **MySQL Server 8.0+** (tested on **MySQL 8.4.10**; required for enforced `CHECK` constraints, `SIGNAL` triggers, and InnoDB transactions)
- **Python 3.10+** and `pip`

---

## Step-by-Step Setup & Run Instructions

### 1. Clone the Repository
```bash
git clone <your-github-repo-url>
cd project-<group-id>
```

### 2. Initialize the MySQL Database (DDL + Sample DML)
Make sure your MySQL server is running, then execute `database_DDL.sql` followed by `database_DML.sql`:

```bash
mysql -u root -p < database_DDL.sql
mysql -u root -p < database_DML.sql
```

*(If your local Linux MySQL uses UNIX socket authentication without a password, run `mysql -S /var/lib/mysql/mysql.sock -u root < database_DDL.sql` and similarly for `database_DML.sql`.)*

This creates the `voltedge_ecommerce` database, 11 normalized tables, 10 triggers, 6 reporting/catalog views, and populates realistic electronics products, customers, admins, promo codes, past orders, and supplier orders.

### 3. Install Python Dependencies
```bash
cd website
python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configure Database Credentials
Copy `.env.example` to `.env` and edit values if your MySQL server uses a password or non-default port:
```bash
cp .env.example .env
```
Key variables in `.env`:
- `DB_HOST=127.0.0.1`
- `DB_PORT=3306`
- `DB_USER=root`
- `DB_PASSWORD=` *(leave blank if none, or set your MySQL root password)*
- `DB_NAME=voltedge_ecommerce`
- `DB_UNIX_SOCKET=` *(optional on Linux, e.g. `/var/lib/mysql/mysql.sock`)*
- `PORT=5050`

### 5. Start the Website
```bash
python app.py
```
Open your browser and visit: **http://127.0.0.1:5050**

---

## Accounts & Promo Codes

| Role | Email | Password |
| :--- | :--- | :--- |
| **Admin** | `admin@voltedge.com` | `Admin@123` |
| **Admin (Ops)** | `ops@voltedge.com` | `Admin@123` |
| **Customer** | `omar.hassan@example.com` | `Customer@123` |
| **Customer** | `nour.ali@example.com` | `Customer@123` |

### Sample Promo Codes
- `VOLT10` — 10% off orders of $100+ (active)
- `SAVE50` — $50 fixed discount on orders of $400+ (active)
- `WELCOME15` — 15% off orders of $150+ (active)
- `SPRING20` — Expired promo code (for demonstrating database validation)

---

## Implemented Features Coverage

- **Admin Features (`A1`–`A5`)**:
  - `A1` Add new products and update existing products (`/admin/products`)
  - `A2` Track product stock levels and reorder low-stock items from their supplier (`/admin/stock`)
  - `A3` Confirm arrival of pending supplier orders, triggering automatic stock updates (`/admin/supplier-orders`)
  - `A4` Create, edit, and toggle promo codes (`/admin/promos`)
  - `A5` Live reports: Sales, Top Customers, Best Sellers, Pending Supplier Orders, and Promo Code Usage (`/admin/reports`)
- **Customer Features (`C1`–`C5`)**:
  - `C1` Sign up, log in, log out, and update profile/shipping info (`/register`, `/login`, `/account`)
  - `C2` Search and browse products with category, availability, and sorting filters (available to customers & admins)
  - `C3` Persistent database-backed shopping cart (`/cart`)
  - `C4` Atomic transactional checkout with payment method and optional promo code (`/checkout`)
  - `C5` View past orders and detailed receipts (`/orders`)
- **Database Engineering (`D1`–`D3`)**:
  - `D1` 3NF / BCNF normalized schema across 11 tables
  - `D2` Foreign keys, `UNIQUE`, `CHECK` constraints, and 10 `BEFORE`/`AFTER` triggers enforcing stock, promo validity, supplier matching, and automatic restocking
  - `D3` Explicit `START TRANSACTION` / `SELECT ... FOR UPDATE` / `COMMIT` / `ROLLBACK` for checkout and supplier order workflows
