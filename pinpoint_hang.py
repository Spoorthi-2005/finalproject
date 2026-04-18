import sys
import os
import traceback

print("Pinpointing import hang...")
modules_to_check = [
    "app.config",
    "app.database",
    "app.models",
    "app.schemas",
    "app.routers.auth",
    "app.routers.users",
    "app.routers.transactions",
    "app.routers.audit",
    "app.routers.keys",
    "app.routers.blockchain",
    "app.routers.ml",
    "app.routers.otp",
    "app.routers.notifications",
    "app.routers.dashboards",
    "app.routers.scam_detection",
    "app.routers.parent",
    "app.routers.analysis",
    "app.routers.qr",
    "app.main"
]

for mod in modules_to_check:
    print(f"Importing {mod}...")
    try:
        __import__(mod)
        print(f"DONE: {mod}")
    except Exception:
        print(f"FAILED: {mod}")
        traceback.print_exc()

print("Pinpointing complete.")
