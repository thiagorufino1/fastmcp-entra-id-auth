"""Metadata shared by the arithmetic example tools."""

from mcp.types import ToolAnnotations

from ..auth import require_roles
from ..auth.policy import ALLOWED_ROLES

# Pure functions: nothing is modified and no external system is reached.
# Annotations are hints for clients, not a security control; `auth` enforces access.
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

AUTHORIZED = require_roles(*ALLOWED_ROLES)
