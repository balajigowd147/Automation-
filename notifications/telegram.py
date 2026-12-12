import time
from pathlib import Path
from typing import Any

import requests

from agent.state import ClassroomState
from config.settings import settings
from notifications.base import ApprovalChannel
from security.redactor import redact


class CLIApprovalChannel(ApprovalChannel):
    def request_approval(self, state: ClassroomState) -> bool:
        course = redact(str(state.get("course_name") or state.get("course_id") or "Unknown Course"))
        title = redact(state.get("title", "Untitled Assignment"))
        raw_path = str(state.get("matched_artifact_path") or state.get("generated_file_path") or "")
        file_name = redact(Path(raw_path).name if raw_path else "None")
        confidence = state.get("confidence", 0.0)

        print("\n========================================")
        print("           APPROVAL REQUEST             ")
        print("========================================")
        print(f"Course: {course}")
        print(f"Assignment Title: {title}")
        print(f"File Name: {file_name}")
        print(f"Confidence: {confidence:.2f}")
        print("========================================")

        while True:
            choice = input("Do you approve turning in this assignment? (y/n): ").strip().lower()
            if choice in ("y", "yes"):
                state["approval_status"] = "approved"
                return True
            elif choice in ("n", "no"):
                state["approval_status"] = "rejected"
                return False
            print("Please enter 'y' or 'n'.")


class TelegramApprovalChannel(ApprovalChannel):
    def __init__(self, token: str | None = None, chat_id: str | None = None):
        self.token = token or settings.telegram_bot_token
        self.chat_id = chat_id or settings.telegram_chat_id
        self.fallback = CLIApprovalChannel()

    def request_approval(self, state: ClassroomState) -> bool:
        if not self.token or not self.chat_id:
            print("[telegram] Telegram bot token or chat ID not set. Falling back to CLI approval channel.")
            return self.fallback.request_approval(state)

        course = redact(str(state.get("course_name") or state.get("course_id") or "Unknown Course"))
        title = redact(state.get("title", "Untitled"))
        raw_path = str(state.get("matched_artifact_path") or state.get("generated_file_path") or "")
        file_name = redact(Path(raw_path).name if raw_path else "None")
        confidence = state.get("confidence", 0.0)

        message = redact(
            f"Approval required for assignment:\n"
            f"Course: {course}\n"
            f"Assignment Title: {title}\n"
            f"File Name: {file_name}\n"
            f"Confidence: {confidence:.2f}"
        )

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "Approve ✅", "callback_data": "approve"},
                    {"text": "Reject ❌", "callback_data": "reject"}
                ]
            ]
        }
        payload: dict[str, Any] = {
            "chat_id": self.chat_id,
            "text": message,
            "reply_markup": keyboard,
        }

        try:
            resp = requests.post(url, json=payload, timeout=10)
            data = resp.json()
            if not data.get("ok"):
                print(f"[telegram] Failed to send message: {data}. Falling back to CLI.")
                return self.fallback.request_approval(state)
            
            message_id = data["result"]["message_id"]

            # Long polling for callback query
            updates_url = f"https://api.telegram.org/bot{self.token}/getUpdates"
            offset = 0
            print("[telegram] Waiting for Telegram approval response...")
            start_time = time.time()
            while time.time() - start_time < 300: # 5 minute timeout
                up_resp = requests.get(updates_url, params={"offset": offset, "timeout": 5}, timeout=10)
                up_data = up_resp.json()
                if up_data.get("ok"):
                    for result in up_data.get("result", []):
                        offset = result["update_id"] + 1
                        callback = result.get("callback_query")
                        if callback and callback.get("message", {}).get("message_id") == message_id:
                            data_str = callback.get("data")
                            # Answer callback query to remove loading state
                            ans_url = f"https://api.telegram.org/bot{self.token}/answerCallbackQuery"
                            requests.post(ans_url, json={"callback_query_id": callback["id"]}, timeout=5)

                            if data_str == "approve":
                                state["approval_status"] = "approved"
                                print("[telegram] Approved via Telegram!")
                                return True
                            elif data_str == "reject":
                                state["approval_status"] = "rejected"
                                print("[telegram] Rejected via Telegram.")
                                return False
                time.sleep(2)

            print("[telegram] Telegram approval timed out. Falling back to CLI.")
            return self.fallback.request_approval(state)

        except Exception as e:  # noqa: BLE001
            print(f"[telegram] Error communicating with Telegram API: {e}. Falling back to CLI.")
            return self.fallback.request_approval(state)
