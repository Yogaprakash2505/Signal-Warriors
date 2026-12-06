"""Checks the approver code sent with every decision and work update.

The Human approval tab sends the signed-in team member's role and code in the
X-Approver-Role and X-Approver-Code headers. Only scrypt hashes of the codes
are kept (data/keys/approvers.json); five wrong codes lock a role for a minute.
"""

from fastapi import Header, HTTPException

from agents.operations import load_team
from agents.pq_crypto import approver_store


def signed_in_role(role: str | None, code: str | None) -> str:
    if not role or not code:
        raise HTTPException(status_code=401, detail="Sign in with your approver code first.")
    try:
        approver_store(load_team()).check(role, code)
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return role


def require_approver(x_approver_role: str | None = Header(default=None),
                     x_approver_code: str | None = Header(default=None)) -> str:
    return signed_in_role(x_approver_role, x_approver_code)
