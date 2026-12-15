# Table: order_payments

One row per payment for an order. 103,886 rows. An order can be paid in several parts, for example part credit card and part voucher; 2,961 orders have more than one payment row.

Columns:
- order_id (CHAR 32): joins to orders.order_id.
- payment_sequential (INT): 1 for the first payment of the order, 2 for the second, and so on.
- payment_type (text): credit_card (most common), boleto (a Brazilian bank slip paid in cash or online), voucher, debit_card, not_defined.
- payment_installments (INT): number of monthly instalments. Only credit cards use more than 1 (average about 3.5).
- payment_value (DECIMAL, BRL): amount of this payment, including freight.

To get the total paid for an order, SUM(payment_value) grouped by order_id. Joining order_payments directly to order_items multiplies rows (every payment row meets every item row) and double counts money; aggregate one of them first.
