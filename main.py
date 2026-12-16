import time

from config.settings import settings
from core.plugin import AutomationPlugin
from core.registry import load_plugins
from notifications.base import ApprovalChannel
from notifications.telegram import TelegramApprovalChannel
from observability.health import run_preflight_checks


def _run_poll_cycle(
    plugins: list[AutomationPlugin],
    approval_channel: ApprovalChannel,
) -> None:
    for plugin in plugins:
        try:
            items = plugin.poll()
            for item in items:
                try:
                    plugin.run_item(item, approval_channel)
                except Exception as item_err:  # noqa: BLE001
                    print(f"[main] Plugin '{plugin.name}' failed on item: {item_err}")
        except Exception as plugin_err:  # noqa: BLE001
            print(f"[main] Plugin '{plugin.name}' poll failed: {plugin_err}")


def main() -> None:
    print("\n[main] Running preflight health checks...")
    if not run_preflight_checks():
        print("[main] Preflight health checks warning or failure. Proceeding with caution...")

    enabled_names = [name.strip() for name in settings.enabled_plugins.split(",") if name.strip()]
    plugins = load_plugins(enabled_names)
    approval_channel = TelegramApprovalChannel()
    started_plugins: list[AutomationPlugin] = []

    try:
        for plugin in plugins:
            print(f"\n[main] Starting plugin: {plugin.name}")
            plugin.startup()
            started_plugins.append(plugin)

        if settings.run_once:
            _run_poll_cycle(started_plugins, approval_channel)
        else:
            print(
                f"[main] Daemon mode enabled. Polling every {settings.poll_interval_seconds} seconds."
            )
            while True:
                try:
                    _run_poll_cycle(started_plugins, approval_channel)
                except Exception as e:  # noqa: BLE001
                    print(f"[main] Poll cycle failed: {e}")
                time.sleep(settings.poll_interval_seconds)

    except KeyboardInterrupt:
        print("\n[main] Interrupted by user. Shutting down...")
    finally:
        for plugin in started_plugins:
            try:
                plugin.shutdown()
            except Exception as err:  # noqa: BLE001
                print(f"[main] Failed to shut down plugin '{plugin.name}': {err}")
        print("[main] Automation shutdown complete.")


if __name__ == "__main__":
    main()
