-- ============================================================================
--   Admin:    admin@voltedge.com    / Admin@123
--   Customer: omar.hassan@example.com / Customer@123
--   Customer: nour.ali@example.com    / Customer@123
-- ============================================================================

USE voltedge_ecommerce;

-- ============================================================================
-- 1. USERS (2 Admins, 5 Customers)
-- ============================================================================
INSERT INTO users (user_id, full_name, email, password_hash, role, phone, address, city) VALUES
(1, 'Salma El-Masry',   'admin@voltedge.com',        'pbkdf2:sha256:1000000$iAPJ5kgxhUidWmjV$d6035a92306149b9dcc323e57bf3a46a74c94bd4459cc3d3fdd353e4371f98fe', 'ADMIN',    '01005550101', '12 Corniche Rd, Smouha',          'Alexandria'),
(2, 'Tarek Zaki',       'ops@voltedge.com',          'pbkdf2:sha256:1000000$iAPJ5kgxhUidWmjV$d6035a92306149b9dcc323e57bf3a46a74c94bd4459cc3d3fdd353e4371f98fe', 'ADMIN',    '01005550102', '45 Fouad St, Downtown',           'Alexandria'),
(3, 'Omar Hassan',      'omar.hassan@example.com',   'pbkdf2:sha256:1000000$yagxTLyXXdiceylY$495881ed69c3634e228b47bd36644f99c741ede769f3bc0a7a9812fff1bec994', 'CUSTOMER', '01112345678', '88 Kafr Abdo St, Roushdy',        'Alexandria'),
(4, 'Nour Ali',         'nour.ali@example.com',      'pbkdf2:sha256:1000000$yagxTLyXXdiceylY$495881ed69c3634e228b47bd36644f99c741ede769f3bc0a7a9812fff1bec994', 'CUSTOMER', '01123456789', '19 El-Horreya Ave, Stanley',      'Alexandria'),
(5, 'Youssef Tarek',    'youssef.tarek@example.com', 'pbkdf2:sha256:1000000$yagxTLyXXdiceylY$495881ed69c3634e228b47bd36644f99c741ede769f3bc0a7a9812fff1bec994', 'CUSTOMER', '01224567890', '7 Talaat Harb St, Zamalek',       'Cairo'),
(6, 'Mariam Adel',      'mariam.adel@example.com',   'pbkdf2:sha256:1000000$yagxTLyXXdiceylY$495881ed69c3634e228b47bd36644f99c741ede769f3bc0a7a9812fff1bec994', 'CUSTOMER', '01095678901', '34 Abbas El-Akkad St, Nasr City', 'Cairo'),
(7, 'Karim Nabil',      'karim.nabil@example.com',   'pbkdf2:sha256:1000000$yagxTLyXXdiceylY$495881ed69c3634e228b47bd36644f99c741ede769f3bc0a7a9812fff1bec994', 'CUSTOMER', '01556789012', '5 Sultan Hussein St, Azarita',    'Alexandria');

-- ============================================================================
-- 2. CATEGORIES (6 Electronics Categories)
-- ============================================================================
INSERT INTO categories (category_id, name, description) VALUES
(1, 'Laptops & Computers',     'Ultrabooks, workstations, and portable computing systems'),
(2, 'Smartphones & Tablets',   'Flagship smartphones, 5G devices, and productivity tablets'),
(3, 'Audio & Headphones',      'Noise-cancelling headphones, TWS earbuds, and soundbars'),
(4, 'Gaming & Peripherals',    'High-DPI mice, mechanical keyboards, and streaming webcams'),
(5, 'Monitors & Displays',     '4K IPS panels and ultrawide curved displays'),
(6, 'Power & Connectivity',    'GaN fast chargers, Thunderbolt docks, and USB-C hubs');

-- ============================================================================
-- 3. SUPPLIERS (4 Electronics Suppliers)
-- ============================================================================
INSERT INTO suppliers (supplier_id, name, contact_name, email, phone, address) VALUES
(1, 'Apex Tech Distribution',   'Hatem Mansour',   'orders@apextech.example.com',     '034801122', 'Industrial Zone B, Borg El-Arab, Alexandria'),
(2, 'SiliconWave Supply Co.',   'Dina Farouk',     'supply@siliconwave.example.com',  '022673344', 'Smart Village Bldg 14, Giza'),
(3, 'NovaSound Global',         'Ramy Shenouda',   'b2b@novasound.example.com',       '035427788', '10th of Ramadan Tech Park, Sharqia'),
(4, 'CoreLink Components',      'Laila Mostafa',   'dispatch@corelink.example.com',   '022759900', 'Maadi Tech Hub, Cairo');

-- ============================================================================
-- 4. PRODUCTS (14 Electronics Products)
-- Note: Stock quantities below reflect initial inventory prior to sample orders
--       so triggers deduct sold units cleanly.
-- ============================================================================
INSERT INTO products (product_id, sku, name, brand, description, category_id, supplier_id, unit_price, cost_price, stock_qty, reorder_level, image_url, is_active) VALUES
(1,  'APL-MBA15-M3',  'Apple MacBook Air 15" (M3)',          'Apple',    '15.3-inch Liquid Retina display, Apple M3 chip, 16GB unified memory, 512GB SSD.',                       1, 1, 1299.00, 980.00,  15, 5,  '/static/img/products/laptop.svg',     1),
(2,  'ASU-ZEP-G16',   'ASUS ROG Zephyrus G16',               'ASUS',     '16-inch 2.5K 240Hz OLED laptop, Intel Core Ultra 9, 32GB LPDDR5X, RTX 4070, 1TB NVMe SSD.',             1, 1, 1899.00, 1450.00, 4,  4,  '/static/img/products/laptop.svg',     1),
(3,  'APL-IP16P-256', 'Apple iPhone 16 Pro (256GB)',         'Apple',    '6.3-inch Super Retina XDR ProMotion display, A18 Pro chip, 256GB storage, 48MP Fusion camera system.',  2, 2, 999.00,  760.00,  20, 5,  '/static/img/products/smartphone.svg', 1),
(4,  'SAM-TABS9-11',  'Samsung Galaxy Tab S9 11"',           'Samsung',  '11-inch Dynamic AMOLED 2X 120Hz tablet with S Pen included, Snapdragon 8 Gen 2, 128GB storage.',        2, 2, 599.00,  430.00,  6,  5,  '/static/img/products/tablet.svg',     1),
(5,  'LOG-BRIO-4K',   'Logitech Brio 4K Ultra HD Webcam',    'Logitech', '4K Ultra HD Pro webcam with HDR, 5x digital zoom, RightLight 3, and dual omni-directional mics.',       4, 2, 129.00,  78.00,   0,  6,  '/static/img/products/webcam.svg',     1),
(6,  'JBL-BAR300',    'JBL Bar 300 Dolby Atmos Soundbar',    'JBL',      '5.0-channel all-in-one soundbar with MultiBeam surround sound, Dolby Atmos, Wi-Fi, and Bluetooth.',     3, 3, 329.00,  215.00,  10, 4,  '/static/img/products/audio.svg',      1),
(7,  'SNY-WH1000XM5', 'Sony WH-1000XM5 Wireless Headphones', 'Sony',     'Industry-leading active noise-cancelling over-ear headphones with 30-hour battery and multipoint BT.',  3, 3, 249.00,  155.00,  25, 8,  '/static/img/products/headphones.svg', 1),
(8,  'APL-AIRPODS4',  'Apple AirPods 4 (ANC)',               'Apple',    'True wireless earbuds with Active Noise Cancellation, Personalized Spatial Audio, and USB-C case.',     3, 3, 149.00,  88.00,   11, 10, '/static/img/products/earbuds.svg',    1),
(9,  'LOG-GPX-SL',    'Logitech G Pro X Superlight',         'Logitech', '63g ultralight LIGHTSPEED wireless gaming mouse with HERO 25K optical sensor and 70-hour battery.',     4, 4, 89.00,   49.00,   30, 10, '/static/img/products/mouse.svg',      1),
(10, 'KEY-K8PRO-TKL', 'Keychron K8 Pro TKL Keyboard',        'Keychron', 'Hot-swappable tenkeyless wireless/wired mechanical keyboard with double-shot PBT keycaps and RGB.',      4, 4, 139.00,  82.00,   18, 6,  '/static/img/products/keyboard.svg',   1),
(11, 'DEL-U2723QE',   'Dell UltraSharp U2723QE 27" 4K',      'Dell',     '27-inch 4K UHD IPS Black monitor, 98% DCI-P3 color accuracy, and USB-C hub with 90W power delivery.',   5, 4, 449.00,  310.00,  12, 4,  '/static/img/products/monitor.svg',    1),
(12, 'LGE-34GP83A',   'LG UltraGear 34GP83A-B 34" Ultrawide','LG',       '34-inch QHD Nano IPS curved gaming and productivity monitor, 160Hz refresh rate, 1ms response time.',   5, 4, 579.00,  410.00,  2,  3,  '/static/img/products/monitor.svg',    1),
(13, 'ANK-GAN-100W',  'Anker Prime 100W GaN Wall Charger',   'Anker',    'Compact 3-port GaNPrime USB-C/USB-A fast wall charger with PowerIQ 4.0 and foldable plug.',             6, 1, 59.00,   28.00,   40, 10, '/static/img/products/charger.svg',    1),
(14, 'UGR-HUB-11IN1', 'UGREEN Revodok Pro 11-in-1 USB-C Hub','UGREEN',   '11-in-1 aluminum USB-C hub with dual 4K HDMI, 10Gbps USB 3.2, 100W PD, Gigabit LAN, and SD/TF reader.', 6, 1, 79.00,   42.00,   22, 8,  '/static/img/products/charger.svg',    1);

-- ============================================================================
-- 5. PROMO CODES (3 Active + 1 Expired for Validation Demo)
-- ============================================================================
INSERT INTO promo_codes (promo_code_id, code, description, discount_type, discount_value, min_order_amount, max_uses, current_uses, valid_from, valid_until, is_active) VALUES
(1, 'VOLT10',    '10% off orders of $100 or more',             'PERCENT', 10.00, 100.00, 50,  0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_ADD(NOW(), INTERVAL 180 DAY), 1),
(2, 'SAVE50',    '$50 flat discount on orders of $400+',       'FIXED',   50.00, 400.00, 20,  0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_ADD(NOW(), INTERVAL 180 DAY), 1),
(3, 'WELCOME15', '15% welcome discount on orders of $150+',    'PERCENT', 15.00, 150.00, 100, 0, DATE_SUB(NOW(), INTERVAL 30 DAY), DATE_ADD(NOW(), INTERVAL 180 DAY), 1),
(4, 'SPRING20',  'Expired seasonal 20% promo (validation test)','PERCENT',20.00, 100.00, 30,  0, DATE_SUB(NOW(), INTERVAL 90 DAY), DATE_SUB(NOW(), INTERVAL 10 DAY),  1);

-- ============================================================================
-- 6. HISTORICAL CUSTOMER ORDERS, ORDER ITEMS & PAYMENTS
-- Triggers automatically increment promo_codes.current_uses and deduct stock.
-- ============================================================================
INSERT INTO orders (order_id, customer_id, promo_code_id, order_date, status, shipping_address, shipping_city, subtotal_amount, discount_amount, total_amount) VALUES
(1, 3, 1,    DATE_SUB(NOW(), INTERVAL 10 DAY), 'DELIVERED',  '88 Kafr Abdo St, Roushdy',        'Alexandria', 1548.00, 154.80, 1393.20),
(2, 4, 2,    DATE_SUB(NOW(), INTERVAL 7 DAY),  'DELIVERED',  '19 El-Horreya Ave, Stanley',      'Alexandria', 1117.00, 50.00,  1067.00),
(3, 5, NULL, DATE_SUB(NOW(), INTERVAL 5 DAY),  'SHIPPED',    '7 Talaat Harb St, Zamalek',       'Cairo',      317.00,  0.00,   317.00),
(4, 3, 3,    DATE_SUB(NOW(), INTERVAL 3 DAY),  'PROCESSING', '88 Kafr Abdo St, Roushdy',        'Alexandria', 449.00,  67.35,  381.65),
(5, 6, NULL, DATE_SUB(NOW(), INTERVAL 2 DAY),  'PAID',       '34 Abbas El-Akkad St, Nasr City', 'Cairo',      748.00,  0.00,   748.00),
(6, 4, 1,    DATE_SUB(NOW(), INTERVAL 1 DAY),  'PAID',       '19 El-Horreya Ave, Stanley',      'Alexandria', 1899.00, 189.90, 1709.10),
(7, 7, NULL, NOW(),                            'PAID',       '5 Sultan Hussein St, Azarita',    'Alexandria', 487.00,  0.00,   487.00);

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
(1, 1,  1, 1299.00),
(1, 7,  1, 249.00),
(2, 3,  1, 999.00),
(2, 13, 2, 59.00),
(3, 9,  2, 89.00),
(3, 10, 1, 139.00),
(4, 11, 1, 449.00),
(5, 4,  1, 599.00),
(5, 8,  1, 149.00),
(6, 2,  1, 1899.00),
(7, 6,  1, 329.00),
(7, 14, 2, 79.00);

INSERT INTO payments (order_id, payment_method, amount, payment_status, transaction_ref, paid_at) VALUES
(1, 'CREDIT_CARD',      1393.20, 'COMPLETED', 'TXN-VE-2026-0001', DATE_SUB(NOW(), INTERVAL 10 DAY)),
(2, 'DEBIT_CARD',       1067.00, 'COMPLETED', 'TXN-VE-2026-0002', DATE_SUB(NOW(), INTERVAL 7 DAY)),
(3, 'WALLET',           317.00,  'COMPLETED', 'TXN-VE-2026-0003', DATE_SUB(NOW(), INTERVAL 5 DAY)),
(4, 'CREDIT_CARD',      381.65,  'COMPLETED', 'TXN-VE-2026-0004', DATE_SUB(NOW(), INTERVAL 3 DAY)),
(5, 'CASH_ON_DELIVERY', 748.00,  'PENDING',   'TXN-VE-2026-0005', DATE_SUB(NOW(), INTERVAL 2 DAY)),
(6, 'CREDIT_CARD',      1709.10, 'COMPLETED', 'TXN-VE-2026-0006', DATE_SUB(NOW(), INTERVAL 1 DAY)),
(7, 'WALLET',           487.00,  'COMPLETED', 'TXN-VE-2026-0007', NOW());

-- ============================================================================
-- 7. ACTIVE SHOPPING CART ITEMS (Pre-populated for Omar Hassan)
-- ============================================================================
INSERT INTO cart_items (user_id, product_id, quantity) VALUES
(3, 13, 1),
(3, 9,  1);

-- ============================================================================
-- 8. SUPPLIER ORDERS (1 Received via Trigger + 2 Pending for Admin Demo)
-- ============================================================================
INSERT INTO supplier_orders (supplier_order_id, supplier_id, admin_id, order_date, expected_date, status, notes) VALUES
(1, 1, 1, DATE_SUB(NOW(), INTERVAL 12 DAY), DATE_SUB(CURDATE(), INTERVAL 8 DAY), 'PENDING', 'Routine MacBook Air 15" replenishment batch'),
(2, 2, 1, DATE_SUB(NOW(), INTERVAL 2 DAY),  DATE_ADD(CURDATE(), INTERVAL 3 DAY), 'PENDING', 'Urgent restock for out-of-stock Logitech Brio 4K & low Galaxy Tab S9'),
(3, 4, 2, DATE_SUB(NOW(), INTERVAL 1 DAY),  DATE_ADD(CURDATE(), INTERVAL 5 DAY), 'PENDING', 'Restock LG UltraGear 34" Ultrawide monitors');

INSERT INTO supplier_order_items (supplier_order_id, product_id, quantity, unit_cost) VALUES
(1, 1,  5,  980.00),
(2, 5,  15, 78.00),
(2, 4,  10, 430.00),
(3, 12, 8,  410.00);

-- Confirm supplier order #1 so the AFTER UPDATE trigger updates Product #1 stock (+5)
UPDATE supplier_orders
SET status = 'RECEIVED'
WHERE supplier_order_id = 1;
