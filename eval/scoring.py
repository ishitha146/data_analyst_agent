"""Decide whether the agent's answer is correct.

We compare results, not SQL text: two different queries can both be right.
The gold query is run on the database, and the agent's rows must contain the
same values.

Rules
-----
- Every gold row must be matched by a different agent row. A gold row is
  matched when each of its values appears somewhere in the agent row.
- Numbers match within 0.5% (or 0.01), so 8.11 matches 8.1093. A percentage
  also matches its fraction (8.11 matches 0.0811).
- Text matches ignoring case and spaces.
- The agent may return at most one extra row (for example a NULL category).
- For "which is highest" questions (the gold answer is one row), it is also
  correct if the agent's first row matches, even when it lists more rows.
- If the gold answer is one number and the rows do not match, we accept the
  number if it appears in the agent's written answer.
"""

import re


def _num(x):
    if isinstance(x, bool):
        return float(x)
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return float(str(x).replace(",", ""))
    except ValueError:
        return None


def values_match(gold, agent) -> bool:
    g, a = _num(gold), _num(agent)
    if g is not None and a is not None:
        for candidate in (a, a * 100, a / 100):
            if abs(g - candidate) <= max(0.01, 0.005 * abs(g)):
                return True
        return False
    return str(gold).strip().casefold() == str(agent).strip().casefold()


def rows_match(gold_rows, agent_rows, compare_columns=None) -> bool:
    if not gold_rows:
        return not agent_rows
    if len(agent_rows) < len(gold_rows) or len(agent_rows) > len(gold_rows) + 1:
        return False
    used = set()
    for g in gold_rows:
        wanted = [g[i] for i in compare_columns] if compare_columns else g
        found = False
        for j, a in enumerate(agent_rows):
            if j in used:
                continue
            if all(any(values_match(v, x) for x in a) for v in wanted):
                used.add(j)
                found = True
                break
        if not found:
            return False
    return True


def number_in_text(value, text: str) -> bool:
    """Is this number written in the answer text (allowing rounding)?"""
    g = _num(value)
    if g is None:
        return False
    for token in re.findall(r"-?\d[\d,]*\.?\d*", text):
        if values_match(g, token.replace(",", "")):
            return True
    return False


def is_correct(item: dict, result: dict, gold_rows) -> bool:
    if item["expect"] == "clarification":
        return result["status"] == "clarification"
    if result["status"] != "answer":
        return False
    if rows_match(gold_rows, result["rows"], item.get("compare_columns")):
        return True
    if len(gold_rows) == 1 and result["rows"] and rows_match(gold_rows, result["rows"][:1]):
        return True
    if len(gold_rows) == 1 and len(gold_rows[0]) == 1:
        return number_in_text(gold_rows[0][0], result["answer"])
    return False
