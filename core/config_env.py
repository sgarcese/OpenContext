"""Expand ``${NAME}`` environment placeholders in a loaded configuration.

``config.yaml`` documents credentials as placeholders, for example
``app_token: "${SOCRATA_APP_TOKEN}"``. YAML loading does not fill them in, so
the helpers here do it once, right after the file is loaded. Only the braced
``${NAME}`` form is recognised; a bare ``$NAME`` is left alone.
"""

import os
import re
from typing import Any, List, Mapping, Optional, Tuple

from core.validators import ConfigurationError

_PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _child_path(path: str, key: Any) -> str:
    """Return the dotted path of *key* under *path*."""
    return f"{path}.{key}" if path else str(key)


def find_env_placeholders(config: Any) -> List[Tuple[str, str]]:
    """List every ``${NAME}`` placeholder found in the values of *config*.

    Args:
        config: A loaded configuration (nested dicts, lists and scalars).

    Returns:
        ``(config key, variable name)`` pairs in document order, for example
        ``("plugins.socrata.app_token", "SOCRATA_APP_TOKEN")``.
    """
    found: List[Tuple[str, str]] = []

    def walk(node: Any, path: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, _child_path(path, key))
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}[{index}]")
        elif isinstance(node, str):
            for name in _PLACEHOLDER.findall(node):
                found.append((path, name))

    walk(config, "")
    return found


def find_missing_env_vars(
    config: Any, environ: Optional[Mapping[str, str]] = None
) -> List[Tuple[str, str]]:
    """Return the placeholders in *config* whose variable is not set.

    Args:
        config: A loaded configuration.
        environ: Environment to read from. Defaults to ``os.environ``.

    Returns:
        ``(config key, variable name)`` pairs for every unset variable.
    """
    env = os.environ if environ is None else environ
    return [
        (key, name) for key, name in find_env_placeholders(config) if name not in env
    ]


def expand_env_placeholders(
    config: Any, environ: Optional[Mapping[str, str]] = None
) -> Any:
    """Return a copy of *config* with ``${NAME}`` placeholders filled in.

    Args:
        config: A loaded configuration. It is not modified.
        environ: Environment to read from. Defaults to ``os.environ``.

    Returns:
        A new structure with every placeholder replaced by the value of its
        environment variable. Values without a placeholder are unchanged.

    Raises:
        ConfigurationError: If a referenced variable is not set. The message
            names each variable and the config key that refers to it.
    """
    env = os.environ if environ is None else environ

    missing = find_missing_env_vars(config, env)
    if missing:
        details = "; ".join(f"{name} (referenced by {key})" for key, name in missing)
        raise ConfigurationError(
            f"Environment variable not set: {details}. "
            "Set it, or replace the ${...} placeholder in config.yaml with a value."
        )

    def expand(node: Any) -> Any:
        if isinstance(node, dict):
            return {key: expand(value) for key, value in node.items()}
        if isinstance(node, list):
            return [expand(value) for value in node]
        if isinstance(node, str):
            return _PLACEHOLDER.sub(lambda match: env[match.group(1)], node)
        return node

    return expand(config)
