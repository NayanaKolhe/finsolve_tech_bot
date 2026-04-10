"""
RBAC (Role Based Access Control) Access Matrix for FinBot.

Each role maps to a list of Qdrant collection names the role is allowed
to query.  The collection names must match the values stored in the
`collection` field of every Qdrant point payload and the `collection`
column of the `documents` table.
"""
from __future__ import annotations

from typing import Dict, List

# ---------------------------------------------------------------------------
# Access matrix
# ---------------------------------------------------------------------------
ROLE_ACCESS: Dict[str, List[str]] = {
    "employee":    ["general"],
    "finance":     ["general", "finance"],
    "engineering": ["general", "engineering"],
    "marketing":   ["general", "marketing"],
    "hr":          ["general", "hr"],
    "c_level":     ["general", "finance", "engineering", "marketing", "hr"],
}

# All valid collection names
# ALL_COLLECTIONS: List[str] = ["general", "finance", "engineering", "marketing", "hr"]

# # All valid role names (must match the ENUM in the users table)
# ALL_ROLES: List[str] = list(ROLE_ACCESS.keys())


def get_allowed_collections(role: str) -> List[str]:
    """
    Return the list of Qdrant collections that a given role may access.
    Falls back to the most restrictive set ("general" only) for unknown roles.
    """
    return ROLE_ACCESS.get(role, ["general"])


def role_can_access_collection(role: str, collection: str) -> bool:
    """Return True if *role* has access to *collection*."""
    return collection in get_allowed_collections(role)


def is_admin_role(role: str) -> bool:
    """Return True for roles that have full administrative privileges."""
    return role == "c_level"
