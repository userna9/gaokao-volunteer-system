"""Text normalization used when matching admissions records."""
import re
import unicodedata

def normalized(value: object) -> str:
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', str(value or '')))
