# Business rules and definitions

## Revenue

Revenue means the value of items sold: SUM(order_items.price), in Brazilian reais (BRL). Unless the question says otherwise, count only orders with order_status = 'delivered'. Revenue including shipping is SUM(order_items.price + order_items.freight_value). Total paid by customers is SUM(order_payments.payment_value); it includes freight and can differ slightly from item revenue.

## Number of orders and customers

Count orders with COUNT(DISTINCT orders.order_id), not COUNT(*) after joining order_items, because an order can have several items. Count customers (people) with COUNT(DISTINCT customers.customer_unique_id). customers.customer_id is different for each order and overcounts people.

## Average order value

Average order value (AOV) is item revenue divided by the number of orders: SUM(order_items.price) / COUNT(DISTINCT order_items.order_id), over delivered orders unless stated otherwise. It is about 137.75 BRL over all orders with items.

## Repeat customers

A repeat customer is a person (customer_unique_id) with more than one order. Group orders by customers.customer_unique_id and keep groups with COUNT(DISTINCT order_id) > 1. About 3% of people ordered more than once.

## Late deliveries

A delivered order is late when orders.order_delivered_customer_date > orders.order_estimated_delivery_date. Only consider orders with order_status = 'delivered' and a non-NULL delivery date. Delivery time in days is DATEDIFF(order_delivered_customer_date, order_purchase_timestamp).

## Time periods

Use orders.order_purchase_timestamp for dates. Monthly figures: DATE_FORMAT(order_purchase_timestamp, '%Y-%m'). The data covers 2016-09 to 2018-10, but only 2017-01 to 2018-08 are complete months. Words like "last month" or "this year" are ambiguous for this data set and need clarification.

## Product categories

products.product_category_name is in Portuguese. Join product_category_translation to report or filter English names, for example WHERE t.product_category_name_english = 'health_beauty'.

## States

customer_state and seller_state are two-letter codes: SP Sao Paulo, RJ Rio de Janeiro, MG Minas Gerais, RS Rio Grande do Sul, PR Parana, SC Santa Catarina, BA Bahia, DF Distrito Federal.
