
###
# [Imports]
###
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import get_config
from src.policy.repository import get_policy_repository

def diag():
    config = get_config()
    print(f"Project Root: {config.system.project_root}")
    
    repo = get_policy_repository()
    print(f"Policy Dir: {repo.policy_dir}")
    print(f"Policy Dir Exists: {repo.policy_dir.exists()}")
    print(f"Policy File: {repo.policy_file}")

if __name__ == "__main__":
    diag()
