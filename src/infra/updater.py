
"""
Updater Module — STUB IMPLEMENTATION
=====================================
THIS MODULE IS A STUB. Auto-update functionality is not yet implemented.

All methods return mock/hardcoded values and do not perform real network
requests or binary replacement. No actual update will be downloaded or
applied when these methods are called.

Intended behaviour when real implementation is added:
- check_for_updates: HTTP GET to GitHub Releases API, compare semver
- perform_update: download release asset, verify checksum, replace binary, restart
"""

###
# [Imports]
###
from typing import Dict, Any
from src.observability.logger import get_logger

logger = get_logger(__name__)

# Indicates that this module is operating in stub mode.
# Set to False once the real implementation is wired up.
_STUB_MODE = True


class Updater:
    def __init__(self):
        self.current_version = "3.2.0"
        self.update_url = "https://api.github.com/repos/reaganfue/Agent-Runtime/releases/latest"

    async def check_for_updates(self) -> Dict[str, Any]:
        """
        Check if a new version is available.

        STUB: Does not make any network request. Always reports that the
        current version is up-to-date by returning a hardcoded mock payload.
        """
        # STUB: real implementation would GET self.update_url and parse the JSON response
        if _STUB_MODE:
            logger.warning(
                "updater_stub_mode",
                msg="Auto-update is not implemented yet, returning mock result",
                method="check_for_updates",
            )

        logger.info("checking_updates", url=self.update_url)

        return {
            "update_available": False,
            "current_version": self.current_version,
            "latest_version": self.current_version,
            "message": "You are on the latest version.",
        }

    async def perform_update(self) -> bool:
        """
        Download and apply an update.

        STUB: Does not download, verify, or apply any binary. Always returns
        True to avoid breaking callers that check the return value, but no
        real update operation is performed.

        Real logic (not yet implemented):
          Download binary -> Rename current -> Move new -> Restart
        """
        # STUB: real implementation would follow the download-rename-restart sequence
        if _STUB_MODE:
            logger.warning(
                "updater_stub_mode",
                msg="Auto-update is not implemented yet, returning mock result",
                method="perform_update",
            )

        logger.info("update_started")
        return True


_updater = Updater()


def get_updater() -> Updater:
    """Return the module-level singleton Updater instance."""
    return _updater
