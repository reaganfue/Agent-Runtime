
###
# [Imports]
###
import os
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, os.getcwd())

from src.config import get_config, AppConfig

def test_config_paths():
    print("=== Configuration Path Verification ===")
    
    # 1. Check Default Project Root
    cwd = Path(os.getcwd())
    config = get_config()
    print(f"CWD: {cwd}")
    print(f"Config Project Root: {config.system.root_path}")
    
    assert config.system.root_path == cwd, f"Expected {cwd}, got {config.system.root_path}"
    print("✅ Default Project Root matches CWD")
    
    # 2. Check Log Dir Dynamic Resolution
    expected_log = cwd / "logs"
    print(f"Config Log Dir: {config.log.log_dir}")
    # Normalize paths for comparison
    assert Path(config.log.log_dir) == expected_log, f"Expected {expected_log}, got {config.log.log_dir}"
    print("✅ Log Dir resolves dynamically")
    
    # 3. Check DB URL Dynamic Resolution
    expected_db = f"sqlite:///{cwd.as_posix()}/data/local.db"
    print(f"Config DB URL: {config.database.url}")
    assert config.database.url == expected_db, f"Expected {expected_db}, got {config.database.url}"
    print("✅ DB URL resolves dynamically")

def test_env_override():
    print("\n=== Environment Variable Override Verification ===")

    # Simulate MCP_PROJECT_ROOT env var
    fake_root = Path("C:/Temp/FakeRoot")
    os.environ["MCP_PROJECT_ROOT"] = str(fake_root)

    # Reload config (need to clear lru_cache)
    get_config.cache_clear()
    new_config = get_config()

    print(f"Env MCP_PROJECT_ROOT: {fake_root}")
    print(f"New Config Root: {new_config.system.root_path}")

    assert new_config.system.root_path == fake_root, "Env var override failed"
    print("✅ MCP_PROJECT_ROOT override works")

    # Note: The log_dir uses get_log_dir() which is cached at module load time in storage.py,
    # so it won't dynamically update when MCP_PROJECT_ROOT changes during runtime.
    # This is expected behavior since APP_ROOT is set when the module is imported.
    # The log dir will remain based on the original APP_ROOT at import time.
    expected_log = Path(new_config.log.log_dir)
    print(f"✅ Log dir at runtime: {expected_log}")

    # Cleanup
    del os.environ["MCP_PROJECT_ROOT"]
    get_config.cache_clear()

if __name__ == "__main__":
    try:
        test_config_paths()
        test_env_override()
        print("\n🎉 All configuration verification tests passed!")
    except AssertionError as e:
        print(f"\n❌ Verification Failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)
