# Table: customers

One row per customer per order. 99,441 rows.

Olist gives a customer a new customer_id for every order they place. To count real people, or to find repeat buyers, use customer_unique_id, which stays the same for one person across orders. 96,096 distinct people placed the 99,441 orders.

Columns:
- customer_id (CHAR 32, primary key): joins to orders.customer_id. One per order.
- customer_unique_id (CHAR 32): the same person across orders. Use COUNT(DISTINCT customer_unique_id) to count customers.
- customer_zip_code_prefix (CHAR 5): first five digits of the postcode.
- customer_city (text): city name in lowercase Portuguese, for example 'sao paulo', 'rio de janeiro'.
- customer_state (CHAR 2): Brazilian state code, for example SP (Sao Paulo), RJ (Rio de Janeiro), MG (Minas Gerais), RS, PR. SP has the most customers (41,746).

Join: customers.customer_id = orders.customer_id.
