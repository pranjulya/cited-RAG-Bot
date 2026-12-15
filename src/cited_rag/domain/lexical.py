from __future__ import annotations

import re

_TOKEN = re.compile(r"[A-Za-z0-9_]+")

# Function words carry no evidence. Without this list, "how many days do employees
# get" matches any chunk that says "employees". "much" and "many" are the same kind
# of word: "How much leave?" is about "leave", not a partial overlap on "much".
_STOPWORDS = frozenset(
    """
    a an and are as at be been but by can could did do does for from had has have how
    i if in into is it its may me might more most much many my no not of on or our
    should so than that the their them then there these they this to too was we were
    what when where which who whom why will with would you your
    """.split()
)


def content_tokens(text: str) -> set[str]:
    """Lowercased word tokens that can support a citation. Function words are dropped."""
    return {token.lower() for token in _TOKEN.findall(text) if token.lower() not in _STOPWORDS}
