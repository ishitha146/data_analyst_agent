# Evaluation results

25 test questions (22 with one correct answer, 3 ambiguous ones where the right move is to ask for clarification). An answer counts as correct when its result rows match the result of a hand-written gold query.

| Setup | Correct | Answer questions | Clarification questions | Avg steps | SQL errors | Avg seconds |
| --- | --- | --- | --- | --- | --- | --- |
| baseline | 17/25 (68%) | 16/22 | 1/3 | 2.2 | 0 | 5.1 |
| rag | 24/25 (96%) | 22/22 | 2/3 | 3.0 | 0 | 8.7 |
| full | 25/25 (100%) | 22/22 | 3/3 | 2.9 | 0 | 7.4 |

## Per question

| Question | baseline | rag | full |
| --- | --- | --- | --- |
| q01: How many orders are in the database? | yes | yes | yes |
| q02: How many distinct customers have placed orders? | yes | yes | yes |
| q03: Which customer state has the most customers, and how many? | no | yes | yes |
| q04: What is the total revenue? | no | yes | yes |
| q05: Which 5 product categories have the highest revenue? Give English category names. | no | yes | yes |
| q06: What is the average order value? | no | yes | yes |
| q07: What percentage of delivered orders arrived later than the estimated delivery date? | yes | yes | yes |
| q08: On average, how many days does it take from purchase to delivery for delivered orders? | yes | yes | yes |
| q09: How many customers have placed more than one order? | yes | yes | yes |
| q10: Which payment type appears most often in the payment records, and how many times? | yes | yes | yes |
| q11: What is the average number of instalments for credit card payments? | yes | yes | yes |
| q12: What is the average review score? | yes | yes | yes |
| q13: Compare the average review score of delivered orders that arrived late with those that arrived on time. | yes | yes | yes |
| q14: How many orders were placed in each month of 2017? | yes | yes | yes |
| q15: Which month had the most orders, and how many? | yes | yes | yes |
| q16: Who are the top 3 sellers by revenue? Show seller id and revenue. | no | yes | yes |
| q17: How many sellers are based in the state of Sao Paulo? | yes | yes | yes |
| q18: What percentage of orders were canceled? | yes | yes | yes |
| q19: Among product categories with at least 1000 reviewed items, which has the highest average review score? Use the English name. | yes | yes | yes |
| q20: What is the total amount paid by customers across all orders? | yes | yes | yes |
| q21: On average, how many items does an order contain? | yes | yes | yes |
| q22: What was the revenue in August 2018? | no | yes | yes |
| q23: What were our sales last month? | no | yes | yes |
| q24: How did we do this year? | no | yes | yes |
| q25: Show me the best products. | yes | no | yes |
