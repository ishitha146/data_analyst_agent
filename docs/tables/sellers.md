# Table: sellers

One row per seller (a shop selling through Olist). 3,095 sellers.

Columns:
- seller_id (CHAR 32, primary key): joins to order_items.seller_id.
- seller_zip_code_prefix (CHAR 5): first five digits of the postcode.
- seller_city (text): city in lowercase Portuguese.
- seller_state (CHAR 2): Brazilian state code, for example SP.

Sellers are linked to orders only through order_items, because one order can contain items from several sellers. Seller revenue is SUM(order_items.price) for that seller_id.
