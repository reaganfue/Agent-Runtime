
# Verify Feature DesignCloner Optimization (v1.1.0)
import asyncio
import sys
from pathlib import Path
from pprint import pprint

# Ensure src is in path
sys.path.append(str(Path(__file__).parent.parent))

from src.tools.browser.controller import get_controller, BrowserController

async def verify_optimization():
    print("=== Design Cloner Optimization Verification (Lab-Grade) ===")
    
    # Target: Real site (Google) to test basic integration
    target_url = "https://www.google.com"
    
    try:
        ctrl = get_controller()
        print(f"1. Cloning {target_url}...")
        
        # Execute Clone
        # Controller now returns { ok: True, data: { html_content: ... }, ... }
        wrapper_result = await ctrl.clone_page(target_url, wait_until="domcontentloaded")
        
        # 2. Check Result Structure
        print("\n2. Validating Result Structure...")
        # Check unified envelope
        assert wrapper_result.get("ok") is True, f"Operation failed: {wrapper_result.get('error')}"
        
        # Extract data
        result = wrapper_result.get("data", {})
        assert result.get("html_content"), "Should have html_content in data"
        
        # Meta info is merged into data for clone_page or inside meta field
        # The new controller implementation puts 'meta' in data['meta']
        meta = result.get("meta", {})
        assert "reports" in meta, "Should have 'reports' field in meta"
        
        reports = meta["reports"]
        print("Reports found:", reports.keys())
        
        # 3. Validate Steps
        # Scroll
        scroll_rep = reports.get("scroll")
        assert scroll_rep, "Scroll report missing"
        assert scroll_rep.get("ok"), "Scroll step failed"
        print(f"   - Scroll: {scroll_rep.get('elapsedMs')}ms, rounds: {scroll_rep.get('settleRounds')}")
        
        # Clean
        clean_rep = reports.get("clean")
        assert clean_rep, "Clean report missing"
        assert clean_rep.get("ok"), "Clean step failed"
        print(f"   - Clean: {clean_rep.get('removedCount')} elements removed, undoable: {clean_rep.get('enableUndo')}")
        
        # Clone
        clone_rep = reports.get("clone")
        assert clone_rep, "Clone report missing"
        assert clone_rep.get("nodeCount") is not None, "Clone nodeCount missing"
        print(f"   - Clone: {clone_rep.get('nodeCount')} nodes, batchSize: {clone_rep.get('batchSize')}, elapsed: {clone_rep.get('elapsedMs')}ms")
        
        # 4. Content Check
        html = result["html_content"]
        assert "<!DOCTYPE html>" in html, "HTML should contain doctype"
        assert "style=" in html, "HTML should contain inline styles"
        
        print("\n✅ Design Cloner Optimization Verified Successfully!")
        return True

    except Exception as e:
        print(f"\n❌ Verification Failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        pass 

if __name__ == "__main__":
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(verify_optimization())
