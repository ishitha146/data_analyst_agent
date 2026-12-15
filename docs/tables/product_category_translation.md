# Table: product_category_translation

Translates product category names from Portuguese to English. 73 rows.

Columns:
- product_category_name (text, primary key): Portuguese name, matches products.product_category_name.
- product_category_name_english (text): English name, for example bed_bath_table, health_beauty, sports_leisure, furniture_decor, computers_accessories, watches_gifts, telephony, housewares, toys.

Join: products.product_category_name = product_category_translation.product_category_name. Use a LEFT JOIN so products without a category are not dropped.

The categories with the most items sold are bed_bath_table, health_beauty, sports_leisure, furniture_decor and computers_accessories.
