"""
Tests for src/runtime/watcher.py — RuntimeWatcher
==================================================
驗證熱重載監控器的正確性。
"""

import time
from pathlib import Path

import pytest

from src.runtime.watcher import RuntimeWatcher, ChangeEvent, FileSnapshot


SAMPLE_AGENT_MD = """---
kind: agent
name: watch_test
display_name: Watcher Test Agent
description: For testing watcher
version: "4.0"
tags: [test]
triggers:
  keywords: [test]
governance:
  invariants: ["test"]
  checklist: ["test"]
capabilities:
  tools_allowed: []
output:
  format: markdown
---
# Watch Test Agent
Body
"""


@pytest.fixture
def tmp_runtime(tmp_path):
    agents_dir = tmp_path / "agents"
    policies_dir = tmp_path / "policies"
    workflows_dir = tmp_path / "workflows"
    agents_dir.mkdir()
    policies_dir.mkdir()
    workflows_dir.mkdir()
    (agents_dir / "watch_test.md").write_text(SAMPLE_AGENT_MD, encoding="utf-8")
    return tmp_path


class TestRuntimeWatcher:

    def test_initial_scan(self, tmp_runtime):
        watcher = RuntimeWatcher(runtime_dir=str(tmp_runtime))
        manifest = watcher.reload()
        assert manifest is not None
        assert len(manifest.agents) == 1
        assert "watch_test" in manifest.agents

    def test_start_stop(self, tmp_runtime):
        watcher = RuntimeWatcher(
            runtime_dir=str(tmp_runtime),
            poll_interval=0.1,
        )
        watcher.start()
        assert watcher._running is True
        assert watcher.manifest is not None

        watcher.stop()
        assert watcher._running is False

    def test_detect_new_file(self, tmp_runtime):
        events_received = []

        def on_change(events, manifest):
            events_received.extend(events)

        watcher = RuntimeWatcher(
            runtime_dir=str(tmp_runtime),
            on_change=on_change,
            poll_interval=0.2,
        )
        watcher.start()
        time.sleep(0.3)

        # Add a new agent
        new_agent = SAMPLE_AGENT_MD.replace("watch_test", "new_agent")
        (tmp_runtime / "agents" / "new_agent.md").write_text(new_agent, encoding="utf-8")

        # Wait for detection
        time.sleep(0.5)
        watcher.stop()

        assert len(events_received) > 0
        created_events = [e for e in events_received if e.event_type == "created"]
        assert len(created_events) >= 1

    def test_detect_modified_file(self, tmp_runtime):
        events_received = []

        def on_change(events, manifest):
            events_received.extend(events)

        watcher = RuntimeWatcher(
            runtime_dir=str(tmp_runtime),
            on_change=on_change,
            poll_interval=0.2,
        )
        watcher.start()
        time.sleep(0.3)

        # Modify existing agent
        modified = SAMPLE_AGENT_MD.replace("Watcher Test Agent", "Modified Agent")
        (tmp_runtime / "agents" / "watch_test.md").write_text(modified, encoding="utf-8")

        time.sleep(0.5)
        watcher.stop()

        modified_events = [e for e in events_received if e.event_type == "modified"]
        assert len(modified_events) >= 1

    def test_detect_deleted_file(self, tmp_runtime):
        events_received = []

        def on_change(events, manifest):
            events_received.extend(events)

        watcher = RuntimeWatcher(
            runtime_dir=str(tmp_runtime),
            on_change=on_change,
            poll_interval=0.2,
        )
        watcher.start()
        time.sleep(0.3)

        # Delete the agent
        (tmp_runtime / "agents" / "watch_test.md").unlink()

        time.sleep(0.5)
        watcher.stop()

        deleted_events = [e for e in events_received if e.event_type == "deleted"]
        assert len(deleted_events) >= 1

    def test_change_history(self, tmp_runtime):
        watcher = RuntimeWatcher(runtime_dir=str(tmp_runtime), poll_interval=0.2)
        watcher.start()
        time.sleep(0.3)

        # Modify
        modified = SAMPLE_AGENT_MD.replace("Watcher Test Agent", "V2")
        (tmp_runtime / "agents" / "watch_test.md").write_text(modified, encoding="utf-8")

        time.sleep(0.5)
        watcher.stop()

        history = watcher.change_history
        assert len(history) >= 1

    def test_manifest_property(self, tmp_runtime):
        watcher = RuntimeWatcher(runtime_dir=str(tmp_runtime))
        assert watcher.manifest is None  # Before start

        watcher.start()
        assert watcher.manifest is not None
        assert len(watcher.manifest.agents) == 1

        watcher.stop()
