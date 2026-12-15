"""System prompt and tool definitions given to the model."""

SCHEMA_SUMMARY = """Tables in the MySQL database `olist` (Brazilian e-commerce, 2016-2018, money in BRL):
- customers(customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state)
- orders(order_id, customer_id, order_status, order_purchase_timestamp, order_approved_at,
         order_delivered_carrier_date, order_delivered_customer_date, order_estimated_delivery_date)
- order_items(order_id, order_item_id, product_id, seller_id, shipping_limit_date, price, freight_value)
- order_payments(order_id, payment_sequential, payment_type, payment_installments, payment_value)
- order_reviews(review_id, order_id, review_score, review_comment_title, review_comment_message,
                review_creation_date, review_answer_timestamp)
- products(product_id, product_category_name, product_name_lenght, product_description_lenght,
           product_photos_qty, product_weight_g, product_length_cm, product_height_cm, product_width_cm)
- product_category_translation(product_category_name, product_category_name_english)
- sellers(seller_id, seller_zip_code_prefix, seller_city, seller_state)"""


def system_prompt(use_rag: bool, self_correct: bool) -> str:
    steps = []
    if use_rag:
        steps.append("Before writing SQL, call search_docs to read the documentation for the "
                     "tables and business rules the question needs (column meanings, join keys, "
                     "how metrics such as revenue are defined). Search again if something is unclear.")
    steps.append("Call run_sql with one MySQL SELECT query to get the data. Only SELECT is allowed.")
    if self_correct:
        steps.append("If run_sql returns an error or a slow-query warning, read it, fix the query "
                     "and call run_sql again.")
    steps.append("If the question is ambiguous in a way that changes the answer (for example an "
                 "undefined time period like 'last month', or an unclear metric), call "
                 "ask_clarification instead of guessing. Do not ask when a sensible default exists.")
    steps.append("When you have the result, call final_answer with a short answer that states the "
                 "numbers, and the exact SQL the answer is based on.")
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    return f"""You are a data analyst agent. You answer questions about a MySQL database by using tools.

{SCHEMA_SUMMARY}

At each step decide which tool to use:
{numbered}

Always finish by calling exactly one of final_answer or ask_clarification."""


def tool_definitions(use_rag: bool) -> list[dict]:
    """Tools in the OpenAI function-calling format: a name, a description the
    model reads to decide when to use it, and a JSON schema for arguments."""
    tools = [
        {"type": "function", "function": {
            "name": "run_sql",
            "description": "Run one read-only MySQL SELECT query on the olist database and get the rows back.",
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string", "description": "A single MySQL SELECT statement."}},
                "required": ["query"]}}},
        {"type": "function", "function": {
            "name": "ask_clarification",
            "description": "Ask the user a question when their request is ambiguous. Ends the turn.",
            "parameters": {"type": "object", "properties": {
                "question": {"type": "string", "description": "The question to ask the user."}},
                "required": ["question"]}}},
        {"type": "function", "function": {
            "name": "final_answer",
            "description": "Give the final answer to the user. Ends the turn.",
            "parameters": {"type": "object", "properties": {
                "answer": {"type": "string", "description": "Short answer in plain English with the numbers."},
                "sql": {"type": "string", "description": "The SQL query the answer is based on."}},
                "required": ["answer", "sql"]}}},
    ]
    if use_rag:
        tools.insert(0, {"type": "function", "function": {
            "name": "search_docs",
            "description": ("Search the database documentation: table descriptions, column meanings, "
                            "join keys and business rules such as how revenue or late delivery is defined."),
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string", "description": "What you want to look up, in plain words."}},
                "required": ["query"]}}})
    return tools
