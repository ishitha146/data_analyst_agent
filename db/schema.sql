-- Olist Brazilian e-commerce database (Kaggle: olistbr/brazilian-ecommerce)
-- 8 tables, about 100k orders placed between Sep 2016 and Oct 2018.
-- Money columns are in Brazilian reais (BRL).

CREATE DATABASE IF NOT EXISTS olist CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE olist;

DROP TABLE IF EXISTS order_reviews, order_payments, order_items, orders,
                     products, product_category_translation, sellers, customers;

-- One row per customer per order. The same person gets a new customer_id for
-- every order; customer_unique_id identifies the person.
CREATE TABLE customers (
    customer_id              CHAR(32)     NOT NULL PRIMARY KEY,
    customer_unique_id       CHAR(32)     NOT NULL,
    customer_zip_code_prefix CHAR(5)      NOT NULL,
    customer_city            VARCHAR(64)  NOT NULL,
    customer_state           CHAR(2)      NOT NULL,
    INDEX idx_customers_unique (customer_unique_id),
    INDEX idx_customers_state (customer_state)
);

CREATE TABLE sellers (
    seller_id              CHAR(32)    NOT NULL PRIMARY KEY,
    seller_zip_code_prefix CHAR(5)     NOT NULL,
    seller_city            VARCHAR(64) NOT NULL,
    seller_state           CHAR(2)     NOT NULL,
    INDEX idx_sellers_state (seller_state)
);

CREATE TABLE product_category_translation (
    product_category_name         VARCHAR(64) NOT NULL PRIMARY KEY,
    product_category_name_english VARCHAR(64) NOT NULL
);

CREATE TABLE products (
    product_id                 CHAR(32)    NOT NULL PRIMARY KEY,
    product_category_name      VARCHAR(64) NULL,
    product_name_lenght        INT         NULL,  -- original Kaggle spelling kept
    product_description_lenght INT         NULL,
    product_photos_qty         INT         NULL,
    product_weight_g           INT         NULL,
    product_length_cm          INT         NULL,
    product_height_cm          INT         NULL,
    product_width_cm           INT         NULL,
    INDEX idx_products_category (product_category_name)
);

CREATE TABLE orders (
    order_id                      CHAR(32)    NOT NULL PRIMARY KEY,
    customer_id                   CHAR(32)    NOT NULL,
    order_status                  VARCHAR(16) NOT NULL,
    order_purchase_timestamp      DATETIME    NOT NULL,
    order_approved_at             DATETIME    NULL,
    order_delivered_carrier_date  DATETIME    NULL,
    order_delivered_customer_date DATETIME    NULL,
    order_estimated_delivery_date DATETIME    NOT NULL,
    INDEX idx_orders_customer (customer_id),
    INDEX idx_orders_status (order_status),
    INDEX idx_orders_purchase (order_purchase_timestamp),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

-- One row per item in an order. An order with 3 items has 3 rows.
CREATE TABLE order_items (
    order_id            CHAR(32)      NOT NULL,
    order_item_id       INT           NOT NULL,
    product_id          CHAR(32)      NOT NULL,
    seller_id           CHAR(32)      NOT NULL,
    shipping_limit_date DATETIME      NOT NULL,
    price               DECIMAL(10,2) NOT NULL,
    freight_value       DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id),
    INDEX idx_items_product (product_id),
    INDEX idx_items_seller (seller_id),
    CONSTRAINT fk_items_order   FOREIGN KEY (order_id)   REFERENCES orders (order_id),
    CONSTRAINT fk_items_product FOREIGN KEY (product_id) REFERENCES products (product_id),
    CONSTRAINT fk_items_seller  FOREIGN KEY (seller_id)  REFERENCES sellers (seller_id)
);

-- An order can be paid in several parts (for example card plus voucher).
CREATE TABLE order_payments (
    order_id             CHAR(32)      NOT NULL,
    payment_sequential   INT           NOT NULL,
    payment_type         VARCHAR(16)   NOT NULL,
    payment_installments INT           NOT NULL,
    payment_value        DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (order_id, payment_sequential),
    INDEX idx_payments_type (payment_type),
    CONSTRAINT fk_payments_order FOREIGN KEY (order_id) REFERENCES orders (order_id)
);

-- Usually one review per order, but 551 orders have more than one.
CREATE TABLE order_reviews (
    review_id               CHAR(32)  NOT NULL,
    order_id                CHAR(32)  NOT NULL,
    review_score            TINYINT   NOT NULL,
    review_comment_title    TEXT      NULL,
    review_comment_message  TEXT      NULL,
    review_creation_date    DATETIME  NOT NULL,
    review_answer_timestamp DATETIME  NOT NULL,
    PRIMARY KEY (review_id, order_id),
    INDEX idx_reviews_order (order_id),
    CONSTRAINT fk_reviews_order FOREIGN KEY (order_id) REFERENCES orders (order_id)
);
