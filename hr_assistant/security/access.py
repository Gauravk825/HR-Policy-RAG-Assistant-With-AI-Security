"""access — decides who may use the web app.

Kept free of Streamlit so the rule can be tested on its own; app.py turns the
decision into a screen. It fails CLOSED: with no login configured the app
refuses to run unless open mode was explicitly switched on.
"""

from collections.abc import Collection, Mapping
from enum import Enum


class Access(Enum):
    OPEN = "open"                    # local development, no login
    MISCONFIGURED = "misconfigured"  # no login configured and open mode is off
    LOGIN = "login"                  # show the login button
    DENIED = "denied"                # logged in, but not on the list
    ALLOWED = "allowed"


def decide_access(
    *,
    auth_configured: bool,
    user: Mapping,
    allowed_emails: Collection[str],
    allow_open_mode: bool,
) -> Access:
    """`user` is st.user as a mapping: is_logged_in, email, email_verified."""
    if not auth_configured:
        return Access.OPEN if allow_open_mode else Access.MISCONFIGURED
    if not user.get("is_logged_in"):
        return Access.LOGIN
    email = str(user.get("email") or "").strip().lower()
    if not email or user.get("email_verified") is False or email not in allowed_emails:
        return Access.DENIED
    return Access.ALLOWED
