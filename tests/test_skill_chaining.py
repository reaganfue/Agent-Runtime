
import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(os.getcwd())
sys.path.append(str(project_root))

from src.skills.loader import SkillLoader

def test_skill_chaining():
    print("=== Testing Agent Skills Chaining ===")
    
    loader = SkillLoader(str(project_root / "src" / "skills"))
    
    # 1. Simulate Chain Execution
    chain = ["debugging", "feature_dev", "git_ops"]
    context_stack = []
    
    print(f"Simulating Skill Chain: {' -> '.join(chain)}")
    
    for skill_name in chain:
        print(f"\n[Step] Loading '{skill_name}'...")
        skill = loader.load_skill(skill_name)
        
        if not skill:
            print(f"FAIL: Could not load {skill_name}")
            return False
            
        print(f"  > Loaded: {skill.metadata.description}")
        print(f"  > Context Length: {len(skill.to_prompt())} chars")
        
        # Simulate Context Injection (Stacking)
        context_stack.append(skill.to_prompt())
        
    # Verify Stack Integrity
    if len(context_stack) != 3:
        print(f"FAIL: Stack size incorrect. Expected 3, got {len(context_stack)}")
        return False
        
    print("\n[Success] Chain execution completed.")
    print(f"Final Context Stack Size: {sum(len(c) for c in context_stack)} chars")
    return True

if __name__ == "__main__":
    success = test_skill_chaining()
    sys.exit(0 if success else 1)
