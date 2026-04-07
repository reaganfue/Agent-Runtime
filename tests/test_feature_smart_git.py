# Verify Feature_SmartGit (Migration 20260111)
###
# [Imports]
###
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

# Import the registration function to test the tool wrapper
from src.tools.composite.git import register_git_tool

@pytest.fixture
def mock_server():
    server = MagicMock()
    tools = {}
    # Mock the tool decorator to capture the function
    server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    # Store tools for access in tests
    server.tools = tools 
    return server

@pytest.mark.asyncio
async def test_smart_commit_auto_stage(mock_server):
    """Verify smart_commit auto-stages files when dirty."""
    register_git_tool(mock_server)
    git_tool = mock_server.tools["git_tool"]
    
    with patch("src.tools.composite.git.get_status_logic", new_callable=AsyncMock) as mock_status, \
         patch("src.tools.composite.git._run_git_async", new_callable=AsyncMock) as mock_run_git, \
         patch("src.tools.composite.git.commit_changes_logic", new_callable=AsyncMock) as mock_commit:
        
        # Mock status: Dirty (untracked file)
        mock_status.return_value = {
            "success": True, 
            "is_clean": False, 
            "files": [{"is_untracked": True, "path": "new.py"}]
        }
        
        # Mock git add success
        mock_run_git.return_value = {"success": True}
        
        # Mock commit success
        mock_commit.return_value = {"success": True, "stdout": "[main abc1234] msg"}
        
        # Execute
        result_str = await git_tool(action="smart_commit", params={"message": "feat: new file"})
        
        # Verify
        mock_status.assert_called_once()
        mock_run_git.assert_called_once_with(["add", "."]) # Auto-stage triggered
        mock_commit.assert_called_once_with(message="feat: new file", files=None)
        
        assert "success" in result_str

@pytest.mark.asyncio
async def test_smart_commit_clean_tree(mock_server):
    """Verify smart_commit returns success message when tree is clean."""
    register_git_tool(mock_server)
    git_tool = mock_server.tools["git_tool"]
    
    with patch("src.tools.composite.git.get_status_logic", new_callable=AsyncMock) as mock_status, \
         patch("src.tools.composite.git.commit_changes_logic", new_callable=AsyncMock) as mock_commit:
        
        # Mock status: Clean
        mock_status.return_value = {
            "success": True, 
            "is_clean": True, 
            "files": []
        }
        
        # Execute
        result_str = await git_tool(action="smart_commit", params={"message": "feat: clean"})
        
        # Verify
        mock_commit.assert_not_called()
        assert "Nothing to commit" in result_str

@pytest.mark.asyncio
async def test_smart_commit_specific_files(mock_server):
    """Verify auto-stage is skipped when specific files are provided."""
    register_git_tool(mock_server)
    git_tool = mock_server.tools["git_tool"]
    
    with patch("src.tools.composite.git.get_status_logic", new_callable=AsyncMock) as mock_status, \
         patch("src.tools.composite.git._run_git_async", new_callable=AsyncMock) as mock_run_git, \
         patch("src.tools.composite.git.commit_changes_logic", new_callable=AsyncMock) as mock_commit:
        
        # Mock status: Dirty
        mock_status.return_value = {
            "success": True, 
            "is_clean": False, 
            "files": [{"is_untracked": True, "path": "new.py"}]
        }
        
        # Mock commit success
        mock_commit.return_value = {"success": True}
        
        # Execute with files param
        await git_tool(
            action="smart_commit", 
            params={"message": "feat: specific", "files": ["test.py"]}
        )
        
        # Verify
        mock_run_git.assert_not_called() # Should NOT auto-stage
        mock_commit.assert_called_once_with(message="feat: specific", files=["test.py"])
