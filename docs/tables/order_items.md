# Table: order_items

One row per item in an order. 112,650 rows. An order with three items has three rows, numbered by order_item_id 1, 2, 3.

Columns:
- order_id (CHAR 32): joins to orders.order_id.
- order_item_id (INT): position of the item inside the order. (order_id, order_item_id) is the primary key.
- product_id (CHAR 32): joins to products.product_id.
- seller_id (CHAR 32): joins to sellers.seller_id. Different items in one order can come from different sellers.
- shipping_limit_date (DATETIME): deadline for the seller to hand the item to the carrier.
- price (DECIMAL, BRL): price of this one item, without freight.
- freight_value (DECIMAL, BRL): shipping cost charged for this item.

This is the table for product revenue and seller revenue: SUM(price) gives item revenue; SUM(price + freight_value) includes shipping.

Counting: COUNT(*) on this table counts items, not orders. Use COUNT(DISTINCT order_id) to count orders.
