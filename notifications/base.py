from abc import ABC, abstractmethod
from typing import Any


class ApprovalChannel(ABC):
    @abstractmethod
    def request_approval(self, state: dict[str, Any]) -> bool:
        """
        Request human approval for submission.
        Returns True if approved, False if rejected.
        """
