# Table: orders

One row per order. 99,441 orders placed between 2016-09-04 and 2018-10-17. This is the central table; most questions start here.

Columns:
- order_id (CHAR 32, primary key).
- customer_id (CHAR 32): joins to customers.customer_id.
- order_status (text): one of delivered (96,478), shipped, canceled, unavailable, invoiced, processing, created, approved.
- order_purchase_timestamp (DATETIME): when the customer placed the order. Use this column for "when" questions such as orders per month or sales in 2017.
- order_approved_at (DATETIME, can be NULL): when payment was approved.
- order_delivered_carrier_date (DATETIME, can be NULL): when the seller handed the order to the carrier.
- order_delivered_customer_date (DATETIME, can be NULL): when the customer received it. NULL for orders not delivered.
- order_estimated_delivery_date (DATETIME): delivery date promised to the customer at purchase.

Joins: orders.customer_id = customers.customer_id; orders.order_id = order_items.order_id = order_payments.order_id = order_reviews.order_id.

Data coverage: complete months run from 2017-01 to 2018-08. 2016 has very few orders and 2018-09 and 2018-10 have only 20 orders between them, so treat those months as incomplete.
