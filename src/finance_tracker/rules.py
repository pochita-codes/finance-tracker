"""
rules.py — match a merchant name to a category using the MerchantRules sheet.

A rule is (keyword, category, sub_category, note_prompt).
  * keyword matches as a whole word/phrase inside the lowercased merchant name.
  * blank sub_category means "always ask me" (Amazon, Shell, bars...).
  * note_prompt is the text shown when asking for a note on an always-ask rule.
Only existing categories are used — rules never create new ones.
"""

import re

DEFAULT_RULES = [
    # groceries
    ("hy-vee", "groceries", "groceries", ""),
    ("365 market", "groceries", "groceries", ""),
    ("365 retail", "groceries", "groceries", ""),
    ("heritage natural", "groceries", "groceries", ""),
    ("promix", "groceries", "groceries", ""),
    # transport
    ("lyft", "transport", "uber", ""),
    # eating out
    ("doordash", "entertainment", "eating out", ""),
    ("culver", "entertainment", "eating out", ""),
    ("egg parlor", "entertainment", "eating out", ""),
    ("mantra", "entertainment", "eating out", ""),
    ("dead poet", "entertainment", "eating out", ""),
    ("common chord", "entertainment", "eating out", ""),
    # other
    ("extra space", "subscriptions", "storage", ""),
    ("depop", "shopping", "clothes", ""),
    # always ask (blank sub-category)
    ("amazon", "", "", "What was it? (optional note)"),
    ("amzn", "", "", "What was it? (optional note)"),
    ("shell", "", "", "Note (e.g. gas, snacks)"),
    ("boss bar", "", "", "Food or alcohol?"),
    ("hangge uppe", "", "", "Food or alcohol?"),
    ("great river brewer", "", "", "Food or alcohol?"),
    ("raccoon motel", "", "", "Food or alcohol?"),
]

_PREFIX = re.compile(r"^(tst\*|sq \*|sq\*|pp\*|sp )\s*")


def keyword_for(merchant):
    """A clean keyword for a merchant: lowercase, processor prefix and
    store-number tokens removed ('SQ *COMMON CHORD 12' -> 'common chord')."""
    name = _PREFIX.sub("", merchant.lower().strip())
    name = re.sub(r"[*#]", " ", name)
    tokens = [t for t in name.split() if not any(c.isdigit() for c in t)]
    return " ".join(tokens)


def match_rule(merchant, rules):
    """Return the best-matching rule (longest keyword wins) or None."""
    text = merchant.lower()
    best = None
    for rule in rules:
        kw = rule[0]
        if not kw:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text):
            if best is None or len(kw) > len(best[0]):
                best = rule
    return best
