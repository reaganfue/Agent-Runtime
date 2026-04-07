
###
# [Imports]
###
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.adapters import get_adapter

def verify_adapters():
    print("Verifying Multi-Vendor Adapters...")
    
    providers = ["openai", "anthropic", "google"]
    
    for p in providers:
        adapter = get_adapter(p)
        if not adapter:
            print(f"FAILED: Could not load adapter for {p}")
            sys.exit(1)
            
        print(f"\n[{adapter.provider_name.upper()}]")
        instruction = adapter.get_system_instruction()
        print(f"Instruction: {instruction[:50]}...")
        assert len(instruction) > 10, "Instruction too short"
        
    print("\nSUCCESS: All adapters verified.")

if __name__ == "__main__":
    verify_adapters()
