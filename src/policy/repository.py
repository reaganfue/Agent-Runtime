"""
Policy Repository (v3 Legacy)
==============================
負責 v3 格式 JSON 政策規則的持久化存儲與載入。

注意：v4 治理引擎已遷移至 Markdown 格式，儲存於 runtime/policies/*.md，
由 src.policy.manager.PolicyManager 載入。此模組僅作為向下相容層保留。
JSON 存儲位置已從 config/policies/ 遷移至 data/policies/。
"""

###
# [Imports]
###
import json
from typing import Optional
from src.utils import get_logger
from src.config import get_config
from src.policy.models import PolicySet, PolicyRule

logger = get_logger(__name__)

# 預設策略 (內嵌)

###
# [Module Constants]
###
DEFAULT_RULES = [
    {
        "id": "deny-root-deletion",
        "name": "根目錄刪除保護 (Root Deletion Protection)",
        "description": "防止刪除專案根目錄。",
        "resource_pattern": "/",
        "tool_actions": ["execute_command", "delete_file"],
        "risk_level": "critical",
        "enforcement": "deny"
    },
    {
        "id": "warn-high-risk-sql",
        "name": "高風險 SQL 警告 (High Risk SQL Warning)",
        "description": "針對 DROP/TRUNCATE 操作發出警告。",
        "resource_pattern": "database",
        "tool_actions": ["execute_sql_write"],
        "risk_level": "high",
        "enforcement": "approve" 
    }
]

class PolicyRepository:
    """管理政策集合的存取。"""
    
    def __init__(self):
        self.config = get_config()
        self.policy_dir = self.config.system.root_path / "data" / "policies"
        self.policy_file = self.policy_dir / "default.json"
        self._policy_set: Optional[PolicySet] = None
        
    def _ensure_defaults(self):
        """確保預設策略存在。"""
        if not self.policy_dir.exists():
            self.policy_dir.mkdir(parents=True, exist_ok=True)
            
        if not self.policy_file.exists():
            default_set = PolicySet(
                rules=[PolicyRule(**r) for r in DEFAULT_RULES]
            )
            self.save_policy(default_set)
            
    def load_policy(self) -> PolicySet:
        """載入當前生效的策略集合。"""
        if self._policy_set:
            return self._policy_set
            
        self._ensure_defaults()
        
        try:
            with open(self.policy_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                self._policy_set = PolicySet(**data)
                return self._policy_set
        except Exception as e:
            logger.error("policy_load_failed", error=str(e))
            # Fallback to defaults in memory
            return PolicySet(rules=[PolicyRule(**r) for r in DEFAULT_RULES])
            
    def save_policy(self, policy: PolicySet):
        """儲存策略集合。"""
        try:
            with open(self.policy_file, "w", encoding="utf-8") as f:
                f.write(policy.model_dump_json(indent=2))
            self._policy_set = policy
            logger.info("policy_saved", file=str(self.policy_file))
        except Exception as e:
            logger.error("policy_save_failed", error=str(e))
            raise

_repo: Optional[PolicyRepository] = None

def get_policy_repository() -> PolicyRepository:
    global _repo
    if not _repo:
        _repo = PolicyRepository()
    return _repo
