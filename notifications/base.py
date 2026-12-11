from abc import ABC, abstractmethod

from agent.state import ClassroomState


class ApprovalChannel(ABC):
    @abstractmethod
    def request_approval(self, state: ClassroomState) -> bool:
        """
        Request human approval for submission.
        Returns True if approved, False if rejected.
        """
