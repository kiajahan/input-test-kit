import re
from datetime import date

from kit import run


def strip_and_read(text):
    """A common way to read a price. It looks harmless, and it is the mistake this kit finds most."""
    digits = re.sub(r'[^0-9.]', '', text)
    return float(digits) if digits else 0


run({
    'float()': ('number', float),
    'strip_and_read()': ('number', strip_and_read),
    'date.fromisoformat()': ('date', date.fromisoformat),
    'str.strip()': ('text', str.strip),
})
