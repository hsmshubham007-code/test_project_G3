# Retail E-Commerce SQLite Database Schema

This document defines the table structures, column specifications, domain values, and entity relationships for the retail SQLite database (`[source: 1]`).

---

## Entity Relationship Overview

```text
customers (1) ──────< (N) orders (1) ──────< (N) order_items (N) >────── (1) products
                            │
                            ├──────< (N) payments (1) ──────< (N) refunds
                            │                                       ▲
                            └───────────────────────────────────────┘
```

### Key Relationships
* **`customers` → `orders` (One-to-Many):** One customer (`customer_id`) can place multiple orders.
* **`orders` → `order_items` (One-to-Many):** One order (`order_id`) contains one or more line items.
* **`products` → `order_items` (One-to-Many):** One product (`product_id`) can appear across many order line items.
* **`orders` → `payments` (One-to-Many):** One order (`order_id`) can have one or more payment records (`payment_id`).
* **`payments` → `refunds` (One-to-Many):** One payment (`payment_id`) can have one or more associated refunds (`refund_id`).
* **`orders` → `refunds` (One-to-Many):** Refunds also reference the parent order directly via `order_id`.

---

## Table Definitions

### 1. `customers`
Stores customer profile attributes, geographic region, acquisition source, and account tier.

| Column | Data Type | Key / Role | Description & Observed Values |
| :--- | :--- | :--- | :--- |
| `customer_id` | `TEXT` | Primary Key | Unique customer identifier (e.g., `C000001` to `C020000`). |
| `created_at` | `TEXT` | Attribute | Account creation date in `YYYY-MM-DD` format (e.g., `2023-01-01`). |
| `country_code` | `TEXT` | Attribute | Two-letter ISO country code: `US`, `CA`, `GB`, `AU`, `DE`. |
| `acquisition_channel` | `TEXT` | Attribute | Marketing channel: `organic`, `paid_search`, `paid_social`, `referral`, `affiliate`. |
| `customer_segment` | `TEXT` | Attribute | Account classification: `consumer`, `small_business`, `enterprise`. |

---

### 2. `products`
Stores the product catalog across five retail categories, including SKU codes, unit costs, and list prices.

| Column | Data Type | Key / Role | Description & Observed Values |
| :--- | :--- | :--- | :--- |
| `product_id` | `TEXT` | Primary Key | Unique product identifier (e.g., `P00001` to `P01200`). |
| `sku` | `TEXT` | Attribute | Stock Keeping Unit code prefixed by category (e.g., `APP-00001`, `ELE-00002`, `HOM-00003`, `OUT-00004`, `BEA-00005`, `OFF-00006`). |
| `product_name` | `TEXT` | Attribute | Descriptive item name (e.g., `Apparel Item 0001`, `Electronics Item 0002`). |
| `category` | `TEXT` | Attribute | Product category: `apparel`, `electronics`, `home`, `outdoors`, `beauty`, `office`. |
| `unit_cost` | `NUMERIC` | Attribute | Internal unit cost of the item in USD. |
| `list_price` | `NUMERIC` | Attribute | Retail list price of the item in USD. |

---

### 3. `orders`
Stores order-level headers, timestamps, fulfillment status, currency, and financial totals.

| Column | Data Type | Key / Role | Description & Observed Values |
| :--- | :--- | :--- | :--- |
| `order_id` | `TEXT` | Primary Key | Unique order identifier (e.g., `O000001` to `O0004451`). |
| `customer_id` | `TEXT` | Foreign Key | References `customers.customer_id`. |
| `ordered_at` | `TEXT` | Attribute | ISO 8601 UTC timestamp when the order was placed (e.g., `2023-01-01T02:07:20Z`). |
| `order_status` | `TEXT` | Attribute | Current status of the order: `completed`, `cancelled`, `refunded`, `partially_refunded`. |
| `currency` | `TEXT` | Attribute | Transaction currency code (`USD`). |
| `subtotal` | `NUMERIC` | Attribute | Order subtotal before taxes and shipping. |
| `tax_amount` | `NUMERIC` | Attribute | Total tax charged on the order. |
| `shipping_amount` | `NUMERIC` | Attribute | Shipping fee charged on the order. |
| `order_total` | `NUMERIC` | Attribute | Final total amount (`subtotal + tax_amount + shipping_amount`). |

---

### 4. `order_items`
Stores line-item details for each product included in an order.

| Column | Data Type | Key / Role | Description & Observed Values |
| :--- | :--- | :--- | :--- |
| `order_item_id` | `TEXT` | Primary Key | Unique line-item identifier. |
| `order_id` | `TEXT` | Foreign Key | References `orders.order_id`. |
| `product_id` | `TEXT` | Foreign Key | References `products.product_id`. |
| `quantity` | `INTEGER` | Attribute | Number of units purchased for this line item. |
| `unit_price` | `NUMERIC` | Attribute | Price per unit at the time of purchase. |
| `discount_amount` | `NUMERIC` | Attribute | Promotional or volume discount deducted from the line item. |
| `line_total` | `NUMERIC` | Attribute | Net line-item total after discounts (`(quantity * unit_price) - discount_amount`). |

---

### 5. `payments`
Stores payment transactions associated with customer orders.

| Column | Data Type | Key / Role | Description & Observed Values |
| :--- | :--- | :--- | :--- |
| `payment_id` | `TEXT` | Primary Key | Unique payment transaction identifier (e.g., `PAY0000171`). |
| `order_id` | `TEXT` | Foreign Key | References `orders.order_id`. |
| `paid_at` | `TEXT` | Attribute | ISO 8601 UTC timestamp when payment was processed. |
| `payment_method` | `TEXT` | Attribute | Payment instrument used for the transaction. |
| `payment_status` | `TEXT` | Attribute | Status of the payment transaction. |
| `amount` | `NUMERIC` | Attribute | Payment amount processed in USD. |

---

### 6. `refunds`
Stores full and partial refund records tied to payments and orders.

| Column | Data Type | Key / Role | Description & Observed Values |
| :--- | :--- | :--- | :--- |
| `refund_id` | `TEXT` | Primary Key | Unique refund identifier (e.g., `R000013` to `R000052`). |
| `payment_id` | `TEXT` | Foreign Key | References `payments.payment_id`. |
| `order_id` | `TEXT` | Foreign Key | References `orders.order_id`. |
| `refunded_at` | `TEXT` | Attribute | ISO 8601 UTC timestamp when the refund was issued (e.g., `2023-03-30T12:14:02Z`). |
| `refund_reason` | `TEXT` | Attribute | Categorized reason for refund: `customer_return`, `damaged`, `late_delivery`, `duplicate`. |
| `amount` | `NUMERIC` | Attribute | Refunded amount in USD. |

---

## Original DDL Statements

```sql
CREATE TABLE "customers" (
  "customer_id" TEXT,
  "created_at" TEXT,
  "country_code" TEXT,
  "acquisition_channel" TEXT,
  "customer_segment" TEXT
);

CREATE TABLE "products" (
  "product_id" TEXT,
  "sku" TEXT,
  "product_name" TEXT,
  "category" TEXT,
  "unit_cost" NUMERIC,
  "list_price" NUMERIC
);

CREATE TABLE "orders" (
  "order_id" TEXT,
  "customer_id" TEXT,
  "ordered_at" TEXT,
  "order_status" TEXT,
  "currency" TEXT,
  "subtotal" NUMERIC,
  "tax_amount" NUMERIC,
  "shipping_amount" NUMERIC,
  "order_total" NUMERIC
);

CREATE TABLE "order_items" (
  "order_item_id" TEXT,
  "order_id" TEXT,
  "product_id" TEXT,
  "quantity" INTEGER,
  "unit_price" NUMERIC,
  "discount_amount" NUMERIC,
  "line_total" NUMERIC
);

CREATE TABLE "payments" (
  "payment_id" TEXT,
  "order_id" TEXT,
  "paid_at" TEXT,
  "payment_method" TEXT,
  "payment_status" TEXT,
  "amount" NUMERIC
);

CREATE TABLE "refunds" (
  "refund_id" TEXT,
  "payment_id" TEXT,
  "order_id" TEXT,
  "refunded_at" TEXT,
  "refund_reason" TEXT,
  "amount" NUMERIC
);
```
