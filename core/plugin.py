from abc import ABC, abstractmethod
from typing import Any

from notifications.base import ApprovalChannel


class AutomationPlugin(ABC):
    """Base contract for pluggable automation sources."""

    name: str

    @abstractmethod
    def startup(self) -> None:
        """Initialize plugin resources before polling begins."""

    @abstractmethod
    def poll(self) -> list[dict[str, Any]]:
        """Collect items to process during a poll cycle."""

    @abstractmethod
    def run_item(self, item: dict[str, Any], approval_channel: ApprovalChannel) -> None:
        """Process a single item returned by poll()."""

    @abstractmethod
    def shutdown(self) -> None:
        """Clean up plugin resources on shutdown."""
