"""Load local environment configuration before creating the application."""
import os
from .paths import PROJECT_ROOT

def load_env() -> None:
    path = PROJECT_ROOT / '.env'
    if path.exists():
        # utf-8-sig：自动剥离可能存在的 BOM，否则首行的键名会变成 "\ufeffKEY" 而读不到
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip())
