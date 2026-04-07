
import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(os.getcwd())
sys.path.append(str(project_root))

from src.skills.loader import SkillLoader
from src.skills.schema import SkillContent

def test_skill_system():
    print("=== Testing Agent Skills System ===")
    
    skills_dir = project_root / "src" / "skills"
    if not skills_dir.exists():
        print(f"FAIL: Skills dir not found: {skills_dir}")
        return False
        
    loader = SkillLoader(str(skills_dir))
    
    # 1. Test Listing
    print("\n1. Listing Skills...")
    skills = loader.list_skills()
    found_opt = False
    for s in skills:
        print(f"  - [{s.name}] v{s.version}: {s.description}")
        if s.name == "optimization":
            found_opt = True
            
    if not found_opt:
        print("FAIL: 'optimization' skill not found in list")
        return False
    print("PASS: Listing works")
    
    # 2. Test Loading
    print("\n2. Loading 'optimization' Skill...")
    skill = loader.load_skill("optimization")
    if not skill:
        print("FAIL: Could not load 'optimization' skill")
        return False
        
    print(f"  Loaded Skill: {skill.metadata.name}")
    print(f"  Version: {skill.metadata.version}")
    
    # 3. Test Prompt Generation
    print("\n3. Verifying Prompt Injection Material...")
    prompt = skill.to_prompt()
    
    required_phrases = [
        "### ACTIVE SKILL: optimization",
        "IDENTITY: L5 Optimization Engineer",
        "Unified Response Envelope",
        "Risk Gating"
    ]
    
    missing = []
    for phrase in required_phrases:
        if phrase not in prompt:
            missing.append(phrase)
            
    if missing:
        print(f"FAIL: Missing expected content in prompt: {missing}")
        return False
        
    print("\n--- Preview of Prompt ---")
    print(prompt[:500] + "...\n(truncated)\n-------------------------")
    
    print("PASS: Skill loaded and parsed correctly")
    return True

if __name__ == "__main__":
    success = test_skill_system()
    sys.exit(0 if success else 1)
