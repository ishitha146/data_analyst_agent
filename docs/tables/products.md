# Table: products

One row per product. 32,951 products.

Columns:
- product_id (CHAR 32, primary key): joins to order_items.product_id.
- product_category_name (text, can be NULL): category name in PORTUGUESE, for example 'cama_mesa_banho' (bed, bath and table) or 'beleza_saude' (health and beauty). 610 products have no category.
- product_name_lenght, product_description_lenght (INT): number of characters in the product name and description. The column names keep the original misspelling "lenght".
- product_photos_qty (INT): number of photos.
- product_weight_g (INT): weight in grams.
- product_length_cm, product_height_cm, product_width_cm (INT): package size in centimetres.

Category names in English are in the table product_category_translation. Always join it when the question or the answer uses English category names.
