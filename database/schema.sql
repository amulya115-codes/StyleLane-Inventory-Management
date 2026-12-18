-- StyleLane – Fashion Inventory Management System
-- Database Schema (Compatible with AWS RDS MySQL 8.0+ and adaptable to SQLite)

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'customer',
    auth_provider VARCHAR(32) NOT NULL DEFAULT 'local',
    cognito_sub VARCHAR(128) NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    product_code VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    category VARCHAR(80) NOT NULL,
    section VARCHAR(64) NOT NULL DEFAULT 'WOMENSWEAR',
    description TEXT NOT NULL,
    price DECIMAL(10, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL DEFAULT 0,
    reorder_level INTEGER NOT NULL DEFAULT 10,
    stock_status VARCHAR(32) NOT NULL DEFAULT 'In Stock',
    image_url VARCHAR(255) NOT NULL,
    vendor_id INTEGER NULL,
    season_tag VARCHAR(64) DEFAULT 'SS26 Atelier',
    is_featured BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (vendor_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    order_code VARCHAR(32) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    order_status VARCHAR(32) NOT NULL DEFAULT 'Processing',
    shipping_address VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS shipments (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    tracking_number VARCHAR(48) NOT NULL UNIQUE,
    direction VARCHAR(24) NOT NULL DEFAULT 'outgoing',
    order_id INTEGER NULL,
    restock_request_id INTEGER NULL,
    carrier VARCHAR(80) NOT NULL DEFAULT 'StyleLane Express Logistics',
    origin_location VARCHAR(120) NOT NULL,
    destination_location VARCHAR(120) NOT NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'In Transit',
    estimated_delivery VARCHAR(32) NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS restock_requests (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    request_code VARCHAR(32) NOT NULL UNIQUE,
    product_id INTEGER NOT NULL,
    requested_by INTEGER NOT NULL,
    vendor_id INTEGER NULL,
    requested_quantity INTEGER NOT NULL,
    supplied_quantity INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL DEFAULT 'Requested',
    notes VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (requested_by) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (vendor_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS stock_alerts (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    product_id INTEGER NOT NULL,
    alert_type VARCHAR(40) NOT NULL,
    message VARCHAR(255) NOT NULL,
    channel VARCHAR(32) NOT NULL DEFAULT 'SNS_LOCAL_SIM',
    is_resolved BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS monthly_sales_metrics (
    id INTEGER PRIMARY KEY AUTO_INCREMENT,
    month_label VARCHAR(20) NOT NULL,
    units_sold INTEGER NOT NULL,
    revenue_usd DECIMAL(12, 2) NOT NULL,
    dataset_source VARCHAR(120) NOT NULL DEFAULT 'Sample Zara US-Inspired Demo Dataset'
);
