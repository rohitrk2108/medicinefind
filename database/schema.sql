-- ============================================================================
-- MedFind: Medicine Availability and Nearby Pharmacy Finder
-- MySQL 8.0+ Database Schema
-- Database: medicine_finder_db
-- ============================================================================

CREATE DATABASE IF NOT EXISTS medicine_finder_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE medicine_finder_db;

-- Drop tables in reverse dependency order for clean re-initialization
DROP TABLE IF EXISTS pharmacy_approval_logs;
DROP TABLE IF EXISTS search_history;
DROP TABLE IF EXISTS pharmacy_inventory;
DROP TABLE IF EXISTS medicines;
DROP TABLE IF EXISTS pharmacies;
DROP TABLE IF EXISTS users;

-- ----------------------------------------------------------------------------
-- 1. users
-- Stores customers, pharmacy owners, and system administrators
-- ----------------------------------------------------------------------------
CREATE TABLE users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(190) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    address VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    pincode VARCHAR(12) NOT NULL,
    role ENUM('customer', 'pharmacy', 'admin') NOT NULL DEFAULT 'customer',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_users_email UNIQUE (email),
    INDEX idx_users_role (role),
    INDEX idx_users_city (city),
    INDEX idx_users_pincode (pincode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 2. pharmacies
-- Registered medical stores linked to a pharmacy owner user account
-- ----------------------------------------------------------------------------
CREATE TABLE pharmacies (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    owner_user_id INT UNSIGNED NOT NULL,
    pharmacy_name VARCHAR(160) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    email VARCHAR(190) NOT NULL,
    address VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    pincode VARCHAR(12) NOT NULL,
    latitude DECIMAL(9, 6) NULL,
    longitude DECIMAL(9, 6) NULL,
    registration_number VARCHAR(80) NOT NULL,
    approval_status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    is_verified TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_pharmacies_reg_no UNIQUE (registration_number),
    CONSTRAINT fk_pharmacies_owner FOREIGN KEY (owner_user_id)
        REFERENCES users(id) ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_pharmacies_owner (owner_user_id),
    INDEX idx_pharmacies_status (approval_status),
    INDEX idx_pharmacies_city (city),
    INDEX idx_pharmacies_pincode (pincode),
    INDEX idx_pharmacies_coords (latitude, longitude)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. medicines
-- Centralized medicine catalog (brand, generic, category, neutral info)
-- ----------------------------------------------------------------------------
CREATE TABLE medicines (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    medicine_name VARCHAR(160) NOT NULL,
    brand_name VARCHAR(160) NOT NULL,
    generic_name VARCHAR(160) NULL,
    category VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_medicines_name (medicine_name),
    INDEX idx_medicines_brand (brand_name),
    INDEX idx_medicines_generic (generic_name),
    INDEX idx_medicines_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. pharmacy_inventory
-- Pharmacy-reported medicine stock and price per pharmacy
-- Prevents duplicate inventory records for the same medicine in one pharmacy
-- ----------------------------------------------------------------------------
CREATE TABLE pharmacy_inventory (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    pharmacy_id INT UNSIGNED NOT NULL,
    medicine_id INT UNSIGNED NOT NULL,
    quantity INT NOT NULL DEFAULT 0,
    price DECIMAL(10, 2) NULL,
    last_updated TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    availability_status ENUM(
        'In Stock',
        'Low Stock',
        'Out of Stock',
        'Availability Not Confirmed'
    ) NOT NULL DEFAULT 'Availability Not Confirmed',

    CONSTRAINT uq_pharmacy_medicine UNIQUE (pharmacy_id, medicine_id),
    CONSTRAINT fk_inventory_pharmacy FOREIGN KEY (pharmacy_id)
        REFERENCES pharmacies(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_inventory_medicine FOREIGN KEY (medicine_id)
        REFERENCES medicines(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT chk_inventory_quantity CHECK (quantity >= 0),
    CONSTRAINT chk_inventory_price CHECK (price IS NULL OR price >= 0),
    INDEX idx_inventory_status (availability_status),
    INDEX idx_inventory_medicine (medicine_id),
    INDEX idx_inventory_pharmacy (pharmacy_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. search_history
-- Tracks logged-in user medicine searches for quick dashboard access
-- ----------------------------------------------------------------------------
CREATE TABLE search_history (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    medicine_id INT UNSIGNED NULL,
    search_query VARCHAR(160) NULL,
    searched_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_search_user FOREIGN KEY (user_id)
        REFERENCES users(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_search_medicine FOREIGN KEY (medicine_id)
        REFERENCES medicines(id) ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX idx_search_user_time (user_id, searched_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6. pharmacy_approval_logs
-- Audit log of administrator pharmacy approval/verification actions
-- ----------------------------------------------------------------------------
CREATE TABLE pharmacy_approval_logs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    pharmacy_id INT UNSIGNED NOT NULL,
    admin_id INT UNSIGNED NOT NULL,
    action ENUM('approved', 'rejected', 'verified', 'updated') NOT NULL,
    remarks TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_approval_pharmacy FOREIGN KEY (pharmacy_id)
        REFERENCES pharmacies(id) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_approval_admin FOREIGN KEY (admin_id)
        REFERENCES users(id) ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX idx_approval_pharmacy (pharmacy_id),
    INDEX idx_approval_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
