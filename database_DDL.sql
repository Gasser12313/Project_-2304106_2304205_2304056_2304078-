DROP DATABASE IF EXISTS voltedge_ecommerce;
CREATE DATABASE voltedge_ecommerce;
USE voltedge_ecommerce;

-- Tables

-- Users (customers and store admins)
CREATE TABLE users (
    user_id       INT NOT NULL AUTO_INCREMENT,
    full_name     VARCHAR(120) NOT NULL,
    email         VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('CUSTOMER', 'ADMIN') NOT NULL DEFAULT 'CUSTOMER',
    phone         VARCHAR(30),
    address       VARCHAR(255),
    city          VARCHAR(100),
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    UNIQUE (email),
    CHECK (CHAR_LENGTH(TRIM(full_name)) >= 2),
    CHECK (email LIKE '%_@_%._%' AND email NOT LIKE '% %'),
    CHECK (phone IS NULL OR phone REGEXP '^[0-9]+$')
);

-- Product categories
CREATE TABLE categories (
    category_id INT NOT NULL AUTO_INCREMENT,
    name        VARCHAR(100) NOT NULL,
    description TEXT,
    PRIMARY KEY (category_id),
    UNIQUE (name),
    CHECK (CHAR_LENGTH(TRIM(name)) >= 2)
);

-- Suppliers
CREATE TABLE suppliers (
    supplier_id  INT NOT NULL AUTO_INCREMENT,
    name         VARCHAR(150) NOT NULL,
    contact_name VARCHAR(120),
    email        VARCHAR(150) NOT NULL,
    phone        VARCHAR(30) NOT NULL,
    address      VARCHAR(255),
    created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (supplier_id),
    UNIQUE (name),
    UNIQUE (email),
    CHECK (CHAR_LENGTH(TRIM(name)) >= 2),
    CHECK (email LIKE '%_@_%._%' AND email NOT LIKE '% %'),
    CHECK (phone REGEXP '^[0-9]+$')
);

-- Products
CREATE TABLE products (
    product_id    INT NOT NULL AUTO_INCREMENT,
    sku           VARCHAR(50) NOT NULL,
    name          VARCHAR(180) NOT NULL,
    brand         VARCHAR(100) NOT NULL,
    description   TEXT,
    category_id   INT NOT NULL,
    supplier_id   INT NOT NULL,
    unit_price    DECIMAL(10, 2) NOT NULL,
    cost_price    DECIMAL(10, 2) NOT NULL,
    stock_qty     INT NOT NULL DEFAULT 0,
    reorder_level INT NOT NULL DEFAULT 5,
    image_url     VARCHAR(255),
    is_active     TINYINT(1) NOT NULL DEFAULT 1,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (product_id),
    UNIQUE (sku),
    FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (CHAR_LENGTH(TRIM(sku)) >= 1),
    CHECK (CHAR_LENGTH(TRIM(name)) >= 2),
    CHECK (CHAR_LENGTH(TRIM(brand)) >= 1),
    CHECK (unit_price > 0),
    CHECK (cost_price > 0),
    CHECK (stock_qty >= 0),
    CHECK (reorder_level >= 0),
    CHECK (is_active IN (0, 1))
);

-- Shopping cart items
CREATE TABLE cart_items (
    cart_item_id INT NOT NULL AUTO_INCREMENT,
    user_id      INT NOT NULL,
    product_id   INT NOT NULL,
    quantity     INT NOT NULL,
    added_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (cart_item_id),
    UNIQUE (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CHECK (quantity > 0)
);

-- Promo codes
CREATE TABLE promo_codes (
    promo_code_id    INT NOT NULL AUTO_INCREMENT,
    code             VARCHAR(40) NOT NULL,
    description      VARCHAR(255),
    discount_type    ENUM('PERCENT', 'FIXED') NOT NULL,
    discount_value   DECIMAL(10, 2) NOT NULL,
    min_order_amount DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    max_uses         INT,
    current_uses     INT NOT NULL DEFAULT 0,
    valid_from       DATETIME NOT NULL,
    valid_until      DATETIME NOT NULL,
    is_active        TINYINT(1) NOT NULL DEFAULT 1,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (promo_code_id),
    UNIQUE (code),
    CHECK (CHAR_LENGTH(TRIM(code)) >= 2 AND code NOT LIKE '% %'),
    CHECK (discount_value > 0),
    CHECK (discount_type <> 'PERCENT' OR discount_value <= 100.00),
    CHECK (min_order_amount >= 0),
    CHECK (current_uses >= 0),
    CHECK (max_uses IS NULL OR (max_uses > 0 AND current_uses <= max_uses)),
    CHECK (valid_until >= valid_from),
    CHECK (is_active IN (0, 1))
);

-- Customer orders
CREATE TABLE orders (
    order_id         INT NOT NULL AUTO_INCREMENT,
    customer_id      INT NOT NULL,
    promo_code_id    INT,
    order_date       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status           ENUM('PAID', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'CANCELLED') NOT NULL DEFAULT 'PAID',
    shipping_address VARCHAR(255) NOT NULL,
    shipping_city    VARCHAR(100) NOT NULL,
    subtotal_amount  DECIMAL(10, 2) NOT NULL,
    discount_amount  DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    total_amount     DECIMAL(10, 2) NOT NULL,
    PRIMARY KEY (order_id),
    FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (promo_code_id) REFERENCES promo_codes(promo_code_id) ON DELETE SET NULL ON UPDATE CASCADE,
    CHECK (CHAR_LENGTH(TRIM(shipping_address)) >= 2),
    CHECK (CHAR_LENGTH(TRIM(shipping_city)) >= 2),
    CHECK (subtotal_amount >= 0),
    CHECK (discount_amount >= 0 AND discount_amount <= subtotal_amount),
    CHECK (total_amount >= 0 AND total_amount = subtotal_amount - discount_amount)
);

-- Order items (unit_price keeps the price at purchase time)
CREATE TABLE order_items (
    order_item_id INT NOT NULL AUTO_INCREMENT,
    order_id      INT NOT NULL,
    product_id    INT NOT NULL,
    quantity      INT NOT NULL,
    unit_price    DECIMAL(10, 2) NOT NULL,
    PRIMARY KEY (order_item_id),
    UNIQUE (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (quantity > 0),
    CHECK (unit_price > 0)
);

-- Payments (one payment per order)
CREATE TABLE payments (
    payment_id      INT NOT NULL AUTO_INCREMENT,
    order_id        INT NOT NULL,
    payment_method  ENUM('CREDIT_CARD', 'DEBIT_CARD', 'WALLET', 'CASH_ON_DELIVERY') NOT NULL,
    amount          DECIMAL(10, 2) NOT NULL,
    payment_status  ENUM('COMPLETED', 'PENDING', 'FAILED', 'REFUNDED') NOT NULL DEFAULT 'COMPLETED',
    transaction_ref VARCHAR(100) NOT NULL,
    paid_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (payment_id),
    UNIQUE (order_id),
    UNIQUE (transaction_ref),
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE ON UPDATE CASCADE,
    CHECK (amount >= 0),
    CHECK (CHAR_LENGTH(TRIM(transaction_ref)) >= 3)
);

-- Supplier orders
CREATE TABLE supplier_orders (
    supplier_order_id INT NOT NULL AUTO_INCREMENT,
    supplier_id       INT NOT NULL,
    admin_id          INT NOT NULL,
    order_date        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expected_date     DATE,
    status            ENUM('PENDING', 'RECEIVED', 'CANCELLED') NOT NULL DEFAULT 'PENDING',
    received_at       DATETIME,
    notes             VARCHAR(255),
    PRIMARY KEY (supplier_order_id),
    FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (admin_id) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

-- Supplier order items
CREATE TABLE supplier_order_items (
    supplier_order_item_id INT NOT NULL AUTO_INCREMENT,
    supplier_order_id      INT NOT NULL,
    product_id             INT NOT NULL,
    quantity               INT NOT NULL,
    unit_cost              DECIMAL(10, 2) NOT NULL,
    PRIMARY KEY (supplier_order_item_id),
    UNIQUE (supplier_order_id, product_id),
    FOREIGN KEY (supplier_order_id) REFERENCES supplier_orders(supplier_order_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (quantity > 0),
    CHECK (unit_cost > 0)
);

-- Indexes for search and reports
CREATE INDEX idx_products_name ON products(name);
CREATE INDEX idx_products_brand ON products(brand);
CREATE INDEX idx_products_category_active ON products(category_id, is_active);
CREATE INDEX idx_products_stock ON products(stock_qty, reorder_level);
CREATE INDEX idx_orders_customer_date ON orders(customer_id, order_date);
CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_supplier_orders_status ON supplier_orders(status, order_date);

-- Triggers

DELIMITER //

-- Check customer role, product active status, and stock before adding to cart
CREATE TRIGGER trg_cart_items_before_ins
BEFORE INSERT ON cart_items
FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    DECLARE v_active TINYINT(1);
    DECLARE v_role VARCHAR(20);

    SELECT role INTO v_role
    FROM users
    WHERE user_id = NEW.user_id;

    IF v_role IS NULL OR v_role <> 'CUSTOMER' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only a CUSTOMER user can add items to a shopping cart.';
    END IF;

    SELECT stock_qty, is_active INTO v_stock, v_active
    FROM products
    WHERE product_id = NEW.product_id;

    IF v_active IS NULL OR v_active = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot add an inactive product to the shopping cart.';
    END IF;

    IF NEW.quantity > v_stock THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Requested cart quantity exceeds available product stock.';
    END IF;
END //

-- Check product is active and in stock before updating cart quantity
CREATE TRIGGER trg_cart_items_before_upd
BEFORE UPDATE ON cart_items
FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    DECLARE v_active TINYINT(1);

    SELECT stock_qty, is_active INTO v_stock, v_active
    FROM products
    WHERE product_id = NEW.product_id;

    IF v_active IS NULL OR v_active = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot keep an inactive product in the shopping cart.';
    END IF;

    IF NEW.quantity > v_stock THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Updated cart quantity exceeds available product stock.';
    END IF;
END //

-- Validate customer role, promo code, and discount before creating an order
CREATE TRIGGER trg_orders_before_ins
BEFORE INSERT ON orders
FOR EACH ROW
BEGIN
    DECLARE v_role VARCHAR(20);
    DECLARE v_active TINYINT(1);
    DECLARE v_from DATETIME;
    DECLARE v_until DATETIME;
    DECLARE v_max_uses INT;
    DECLARE v_cur_uses INT;
    DECLARE v_min_order DECIMAL(10, 2);
    DECLARE v_disc_type VARCHAR(20);
    DECLARE v_disc_val DECIMAL(10, 2);
    DECLARE v_expected_disc DECIMAL(10, 2);
    DECLARE v_check_time DATETIME;

    SELECT role INTO v_role
    FROM users
    WHERE user_id = NEW.customer_id;

    IF v_role IS NULL OR v_role <> 'CUSTOMER' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only a CUSTOMER user can place an order.';
    END IF;

    SET v_check_time = COALESCE(NEW.order_date, NOW());

    IF NEW.promo_code_id IS NOT NULL THEN
        SELECT is_active, valid_from, valid_until, max_uses, current_uses, min_order_amount, discount_type, discount_value
        INTO v_active, v_from, v_until, v_max_uses, v_cur_uses, v_min_order, v_disc_type, v_disc_val
        FROM promo_codes
        WHERE promo_code_id = NEW.promo_code_id;

        IF v_active IS NULL OR v_active = 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Promo code is inactive.';
        END IF;

        IF v_check_time < v_from OR v_check_time > v_until THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Promo code is outside its valid date window.';
        END IF;

        IF v_max_uses IS NOT NULL AND v_cur_uses >= v_max_uses THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Promo code has reached its maximum usage limit.';
        END IF;

        IF NEW.subtotal_amount < v_min_order THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order subtotal does not meet the promo code minimum order amount.';
        END IF;

        IF v_disc_type = 'PERCENT' THEN
            SET v_expected_disc = LEAST(ROUND(NEW.subtotal_amount * v_disc_val / 100, 2), NEW.subtotal_amount);
        ELSE
            SET v_expected_disc = LEAST(v_disc_val, NEW.subtotal_amount);
        END IF;

        IF NEW.discount_amount > v_expected_disc THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Order discount exceeds the allowed promo code value.';
        END IF;
    ELSE
        IF NEW.discount_amount > 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Discount amount cannot exceed 0 without a valid promo code.';
        END IF;
    END IF;
END //

-- Increase promo code usage count after order is created
CREATE TRIGGER trg_orders_after_ins
AFTER INSERT ON orders
FOR EACH ROW
BEGIN
    IF NEW.promo_code_id IS NOT NULL THEN
        UPDATE promo_codes
        SET current_uses = current_uses + 1
        WHERE promo_code_id = NEW.promo_code_id;
    END IF;
END //

-- Check product is active and has enough stock before inserting order item
CREATE TRIGGER trg_order_items_before_ins
BEFORE INSERT ON order_items
FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    DECLARE v_active TINYINT(1);

    SELECT stock_qty, is_active INTO v_stock, v_active
    FROM products
    WHERE product_id = NEW.product_id;

    IF v_active IS NULL OR v_active = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot place an order for an inactive product.';
    END IF;

    IF v_stock < NEW.quantity THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Insufficient stock to fulfill order item.';
    END IF;
END //

-- Deduct product stock after inserting order item
CREATE TRIGGER trg_order_items_after_ins
AFTER INSERT ON order_items
FOR EACH ROW
BEGIN
    UPDATE products
    SET stock_qty = stock_qty - NEW.quantity
    WHERE product_id = NEW.product_id;
END //

-- Only ADMIN users can create supplier orders
CREATE TRIGGER trg_supplier_orders_before_ins
BEFORE INSERT ON supplier_orders
FOR EACH ROW
BEGIN
    DECLARE v_role VARCHAR(20);

    SELECT role INTO v_role
    FROM users
    WHERE user_id = NEW.admin_id;

    IF v_role IS NULL OR v_role <> 'ADMIN' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only an ADMIN user can create a supplier reorder.';
    END IF;
END //

-- Check supplier order is pending and product belongs to that supplier
CREATE TRIGGER trg_supplier_order_items_before_ins
BEFORE INSERT ON supplier_order_items
FOR EACH ROW
BEGIN
    DECLARE v_order_supplier_id INT;
    DECLARE v_prod_supplier_id INT;
    DECLARE v_order_status VARCHAR(20);

    SELECT supplier_id, status INTO v_order_supplier_id, v_order_status
    FROM supplier_orders
    WHERE supplier_order_id = NEW.supplier_order_id;

    SELECT supplier_id INTO v_prod_supplier_id
    FROM products
    WHERE product_id = NEW.product_id;

    IF v_order_status <> 'PENDING' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot add items to a non-PENDING supplier order.';
    END IF;

    IF v_order_supplier_id <> v_prod_supplier_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Product does not belong to the supplier specified on the supplier order.';
    END IF;
END //

-- Enforce valid supplier order status changes and set received_at
CREATE TRIGGER trg_supplier_orders_before_upd
BEFORE UPDATE ON supplier_orders
FOR EACH ROW
BEGIN
    DECLARE v_item_count INT;

    IF OLD.status <> 'PENDING' AND NEW.status <> OLD.status THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only PENDING supplier orders can change status.';
    END IF;

    IF OLD.status = 'PENDING' AND NEW.status = 'RECEIVED' THEN
        SELECT COUNT(*) INTO v_item_count
        FROM supplier_order_items
        WHERE supplier_order_id = NEW.supplier_order_id;

        IF v_item_count = 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot mark an empty supplier order as RECEIVED.';
        END IF;

        SET NEW.received_at = COALESCE(NEW.received_at, NOW());
    END IF;
END //

-- Add stock when a supplier order is marked RECEIVED
CREATE TRIGGER trg_supplier_orders_after_upd
AFTER UPDATE ON supplier_orders
FOR EACH ROW
BEGIN
    IF OLD.status = 'PENDING' AND NEW.status = 'RECEIVED' THEN
        UPDATE products p
        JOIN supplier_order_items soi ON soi.product_id = p.product_id
        SET p.stock_qty = p.stock_qty + soi.quantity
        WHERE soi.supplier_order_id = NEW.supplier_order_id;
    END IF;
END //

DELIMITER ;

-- Views

-- Product catalog with category, supplier, and stock status
CREATE VIEW vw_product_catalog AS
SELECT p.product_id, p.sku, p.name, p.brand, p.description,
       p.category_id, c.name AS category_name,
       p.supplier_id, s.name AS supplier_name,
       p.unit_price, p.cost_price, p.stock_qty, p.reorder_level,
       p.image_url, p.is_active,
       CASE
           WHEN p.stock_qty = 0 THEN 'OUT_OF_STOCK'
           WHEN p.stock_qty <= p.reorder_level THEN 'LOW_STOCK'
           ELSE 'IN_STOCK'
       END AS availability_status
FROM products p
JOIN categories c ON c.category_id = p.category_id
JOIN suppliers s ON s.supplier_id = p.supplier_id;

-- Low-stock products needing reorder
CREATE VIEW vw_low_stock_products AS
SELECT p.product_id, p.sku, p.name, p.brand,
       c.name AS category_name,
       s.supplier_id, s.name AS supplier_name, s.email AS supplier_email,
       p.stock_qty, p.reorder_level, p.cost_price,
       GREATEST(p.reorder_level * 2 - p.stock_qty, 5) AS suggested_reorder_qty
FROM products p
JOIN categories c ON c.category_id = p.category_id
JOIN suppliers s ON s.supplier_id = p.supplier_id
WHERE p.is_active = 1 AND p.stock_qty <= p.reorder_level
ORDER BY p.stock_qty ASC, p.name ASC;

-- Best sellers report
CREATE VIEW vw_best_sellers AS
SELECT p.product_id, p.sku, p.name, p.brand,
       c.name AS category_name,
       COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity ELSE 0 END), 0) AS total_units_sold,
       COALESCE(SUM(CASE WHEN o.order_id IS NOT NULL THEN oi.quantity * oi.unit_price ELSE 0.00 END), 0.00) AS total_revenue,
       COUNT(DISTINCT o.order_id) AS order_count
FROM products p
JOIN categories c ON c.category_id = p.category_id
LEFT JOIN order_items oi ON oi.product_id = p.product_id
LEFT JOIN orders o ON o.order_id = oi.order_id AND o.status <> 'CANCELLED'
GROUP BY p.product_id, p.sku, p.name, p.brand, c.name
ORDER BY total_units_sold DESC, total_revenue DESC;

-- Top customers report
CREATE VIEW vw_top_customers AS
SELECT u.user_id, u.full_name, u.email, u.city,
       COUNT(o.order_id) AS total_orders,
       COALESCE(SUM(o.total_amount), 0.00) AS total_spent,
       COALESCE(SUM(o.discount_amount), 0.00) AS total_saved,
       MAX(o.order_date) AS last_order_date
FROM users u
LEFT JOIN orders o ON o.customer_id = u.user_id AND o.status <> 'CANCELLED'
WHERE u.role = 'CUSTOMER'
GROUP BY u.user_id, u.full_name, u.email, u.city
ORDER BY total_spent DESC, total_orders DESC;

-- Pending supplier orders report
CREATE VIEW vw_pending_supplier_orders AS
SELECT so.supplier_order_id, so.order_date, so.expected_date, so.status, so.notes,
       s.supplier_id, s.name AS supplier_name, s.contact_name, s.email AS supplier_email, s.phone AS supplier_phone,
       u.full_name AS ordered_by_admin,
       COUNT(soi.supplier_order_item_id) AS line_count,
       COALESCE(SUM(soi.quantity), 0) AS total_units,
       COALESCE(SUM(soi.quantity * soi.unit_cost), 0.00) AS total_cost
FROM supplier_orders so
JOIN suppliers s ON s.supplier_id = so.supplier_id
JOIN users u ON u.user_id = so.admin_id
LEFT JOIN supplier_order_items soi ON soi.supplier_order_id = so.supplier_order_id
WHERE so.status = 'PENDING'
GROUP BY so.supplier_order_id, so.order_date, so.expected_date, so.status, so.notes,
         s.supplier_id, s.name, s.contact_name, s.email, s.phone, u.full_name
ORDER BY so.expected_date ASC, so.order_date ASC;

-- Promo code usage report
CREATE VIEW vw_promo_code_usage AS
SELECT pc.promo_code_id, pc.code, pc.discount_type, pc.discount_value,
       pc.min_order_amount, pc.current_uses, pc.max_uses,
       pc.valid_from, pc.valid_until, pc.is_active,
       COUNT(o.order_id) AS orders_count,
       COALESCE(SUM(o.discount_amount), 0.00) AS total_discount_granted,
       COALESCE(SUM(o.total_amount), 0.00) AS revenue_generated
FROM promo_codes pc
LEFT JOIN orders o ON o.promo_code_id = pc.promo_code_id AND o.status <> 'CANCELLED'
GROUP BY pc.promo_code_id, pc.code, pc.discount_type, pc.discount_value,
         pc.min_order_amount, pc.current_uses, pc.max_uses,
         pc.valid_from, pc.valid_until, pc.is_active
ORDER BY orders_count DESC, total_discount_granted DESC;