"""Generate local secrets. Never overwrite an existing .env."""
from pathlib import Path
import secrets

root = Path(__file__).resolve().parents[1]
target = root / '.env'
if target.exists():
    raise SystemExit('.env already exists; preserved')
text = (root / '.env.example').read_text(encoding='utf-8')
lines = [line.replace('replace_me', secrets.token_hex(24)) if '=replace_me' in line else line
         for line in text.splitlines()]
target.write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('Created .env with local credentials. Do not publish it.')
