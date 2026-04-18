import sys
from pathlib import Path

# Add project root to sys.path so we can import from app
project_root = Path(__file__).resolve().parent
sys.path.append(str(project_root))

from app.routers.auth import hash_password, verify_password
hp = hash_password("123")
print(f"Hashed '123': {hp}")
v = verify_password("123", hp)
print(f"Verify '123' with this hash: {v}")
