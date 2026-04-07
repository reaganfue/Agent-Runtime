
# Verify Feature DesignCloner (v3.2.0 - 20260111)

import asyncio
import os
import sys
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add project root to sys.path
sys.path.insert(0, os.getcwd())

from src.tools.browser.controller import get_controller
from src.config import get_config

# --- Test Server ---
SERVER_PORT = 9999
SERVER_URL = f"http://localhost:{SERVER_PORT}"
TEST_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Test Page</title>
    <style>
        .box {
            width: 100px;
            height: 100px;
            background-color: red;
            margin: 20px;
            box-shadow: 5px 5px 5px #888;
        }
        #title {
            color: blue;
            font-size: 24px;
        }
    </style>
</head>
<body>
    <div id="title">Hello World</div>
    <div class="box"></div>
    <script>console.log("This script should be removed");</script>
</body>
</html>
"""

class MockHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(TEST_HTML.encode("utf-8"))
        
    def log_message(self, format, *args):
        pass # Silence logs

# --- Verification Logic ---

async def verify_design_cloner():
    print("=== Design Cloner Verification (External) ===")
    
    # Target: Real site
    target_url = "https://www.google.com"
    
    try:
        # 2. Initialize Controller
        ctrl = get_controller()
        
        # 3. Execute Clone
        print(f"Cloning {target_url}...")
        result = await ctrl.clone_page(target_url, wait_until="domcontentloaded")
        
        html_content = result.get("html_content", "")
        print(f"Clone result size: {len(html_content)} bytes")
        
        # 4. Assertions
        print("Checking content...")
        
        # Check basic structure
        assert "<html" in html_content, "Missing HTML tag"
        assert "style=" in html_content, "Missing inline styles (Computed Styles)"
        
        print("✅ Design Cloner Functionality Verified on Real Site!")
        return True
        
    except Exception as e:
        print(f"❌ Verification Failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    if asyncio.run(verify_design_cloner()):
        sys.exit(0)
    else:
        sys.exit(1)
