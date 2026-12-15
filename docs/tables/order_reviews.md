# Table: order_reviews

Customer reviews of orders. 99,224 rows. Most orders have one review, but 551 orders have more than one.

Columns:
- review_id (CHAR 32): (review_id, order_id) is the primary key.
- order_id (CHAR 32): joins to orders.order_id.
- review_score (TINYINT): 1 (worst) to 5 (best). 5 is the most common score (57,328 reviews), 1 is next (11,424).
- review_comment_title (text, often NULL): title in Portuguese.
- review_comment_message (text, often NULL): comment in Portuguese.
- review_creation_date (DATETIME): when the review survey was sent.
- review_answer_timestamp (DATETIME): when the customer answered.

Average review score: AVG(review_score). To link scores to products or sellers, join through order_items on order_id.
