
import sys

def check_import(module_name):
    try:
        __import__(module_name)
        print(f"[OK] {module_name}")
        return True
    except ImportError as e:
        print(f"[FAIL] {module_name}: {e}")
        return False

modules = [
    "mcp",
    "pydantic_settings",
    "structlog",
    "aiosqlite",
    "playwright",
    "rich"
]

print(f"Python Version: {sys.version}")
print("Checking dependencies...")

failed = []
for m in modules:
    if not check_import(m):
        failed.append(m)

if failed:
    print(f"\nFailed modules: {failed}")
    sys.exit(1)
else:
    print("\nAll dependencies check passed!")
    sys.exit(0)
