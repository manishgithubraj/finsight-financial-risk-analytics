-- FinSight schema (MySQL 8). ALL DATA IS SYNTHETIC.
-- Run in MySQL Workbench: File > Open SQL Script > this file > run all (lightning bolt).

CREATE DATABASE IF NOT EXISTS finsight;
USE finsight;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS repayments;
DROP TABLE IF EXISTS transaction_details;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS accounts;
DROP TABLE IF EXISTS merchants;
DROP TABLE IF EXISTS payment_methods;
DROP TABLE IF EXISTS customers;
SET FOREIGN_KEY_CHECKS = 1;

-- Grain: one row per customer
CREATE TABLE customers (
    customer_id      INT           PRIMARY KEY,
    full_name        VARCHAR(100)  NOT NULL,
    email            VARCHAR(150)  NULL,
    age              TINYINT       NOT NULL,
    city             VARCHAR(50)   NULL,
    state            VARCHAR(50)   NULL,
    employment_type  VARCHAR(30)   NOT NULL,
    annual_income    INT           NOT NULL,
    income_band      VARCHAR(20)   NOT NULL,
    signup_date      DATE          NOT NULL
);

-- Grain: one row per payment method
CREATE TABLE payment_methods (
    payment_method_id INT          PRIMARY KEY,
    method_name       VARCHAR(30)  NOT NULL UNIQUE,
    is_credit_based   TINYINT(1)   NOT NULL
);

-- Grain: one row per merchant
CREATE TABLE merchants (
    merchant_id    INT          PRIMARY KEY,
    merchant_name  VARCHAR(100) NOT NULL,
    category       VARCHAR(40)  NOT NULL,
    city           VARCHAR(50)  NULL
);

-- Grain: one row per account (each customer has one account: CREDIT or WALLET)
-- outstanding_balance is a SNAPSHOT as of 2025-12-31 (credit accounts only)
CREATE TABLE accounts (
    account_id           INT            PRIMARY KEY,
    customer_id          INT            NOT NULL,
    account_type         VARCHAR(10)    NOT NULL,
    credit_limit         DECIMAL(12,2)  NULL,
    outstanding_balance  DECIMAL(12,2)  NULL,
    open_date            DATE           NOT NULL,
    status               VARCHAR(12)    NOT NULL,
    CONSTRAINT fk_acc_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT chk_acc_type CHECK (account_type IN ('CREDIT','WALLET'))
);

-- Grain: one row per payment attempt
-- NOTE: raw data intentionally contains ~150 duplicate rows (new id, same content) to be cleaned later
CREATE TABLE transactions (
    transaction_id     INT            PRIMARY KEY,
    customer_id        INT            NOT NULL,
    account_id         INT            NOT NULL,
    merchant_id        INT            NOT NULL,
    payment_method_id  INT            NOT NULL,
    transaction_ts     DATETIME       NOT NULL,
    amount             DECIMAL(12,2)  NOT NULL,
    status             VARCHAR(10)    NOT NULL,
    CONSTRAINT fk_txn_customer FOREIGN KEY (customer_id)       REFERENCES customers(customer_id),
    CONSTRAINT fk_txn_account  FOREIGN KEY (account_id)        REFERENCES accounts(account_id),
    CONSTRAINT fk_txn_merchant FOREIGN KEY (merchant_id)       REFERENCES merchants(merchant_id),
    CONSTRAINT fk_txn_pm       FOREIGN KEY (payment_method_id) REFERENCES payment_methods(payment_method_id),
    CONSTRAINT chk_txn_status  CHECK (status IN ('SUCCESS','FAILED','PENDING')),
    INDEX idx_txn_ts (transaction_ts),
    INDEX idx_txn_customer (customer_id),
    INDEX idx_txn_merchant (merchant_id)
);

-- Grain: one row per transaction (1:1 with transactions); holds wide / rarely-used attributes
CREATE TABLE transaction_details (
    transaction_id    INT          PRIMARY KEY,
    channel           VARCHAR(10)  NOT NULL,
    device_type       VARCHAR(20)  NOT NULL,
    is_international  TINYINT(1)   NOT NULL,
    failure_reason    VARCHAR(40)  NULL,
    CONSTRAINT fk_td_txn FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id)
);

-- Grain: one row per credit account per monthly statement due date
CREATE TABLE repayments (
    repayment_id  INT            PRIMARY KEY,
    account_id    INT            NOT NULL,
    due_date      DATE           NOT NULL,
    due_amount    DECIMAL(12,2)  NOT NULL,
    paid_amount   DECIMAL(12,2)  NOT NULL,
    paid_date     DATE           NULL,
    status        VARCHAR(10)    NOT NULL,
    CONSTRAINT fk_rep_account FOREIGN KEY (account_id) REFERENCES accounts(account_id),
    CONSTRAINT chk_rep_status CHECK (status IN ('ON_TIME','LATE','PARTIAL','MISSED')),
    INDEX idx_rep_due (due_date)
);
