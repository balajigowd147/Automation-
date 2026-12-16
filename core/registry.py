import importlib
from typing import Any

from core.plugin import AutomationPlugin


def _resolve_plugin_class(module: Any, plugin_name: str) -> type[AutomationPlugin]:
    explicit = getattr(module, "PLUGIN_CLASS", None)
    if isinstance(explicit, type) and issubclass(explicit, AutomationPlugin):
        return explicit

    for attr in vars(module).values():
        if (
            isinstance(attr, type)
            and issubclass(attr, AutomationPlugin)
            and attr is not AutomationPlugin
        ):
            return attr

    raise LookupError(f"No AutomationPlugin implementation found in plugins.{plugin_name}.plugin")


def load_plugins(enabled: list[str]) -> list[AutomationPlugin]:
    """Instantiate enabled plugins from plugins.<name>.plugin."""
    plugins: list[AutomationPlugin] = []
    for raw_name in enabled:
        plugin_name = raw_name.strip().lower()
        if not plugin_name:
            continue
        module_path = f"plugins.{plugin_name}.plugin"
        try:
            module = importlib.import_module(module_path)
        except ModuleNotFoundError as exc:
            raise ValueError(f"Unknown plugin '{plugin_name}' (missing {module_path})") from exc
        plugin_cls = _resolve_plugin_class(module, plugin_name)
        plugins.append(plugin_cls())
    return plugins
