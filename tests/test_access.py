"""Who gets past the login. Run:  python -m pytest tests"""

from hr_assistant.security.access import Access, decide_access

ALLOWED = frozenset({"alice@example.com"})


def _decide(user, auth=True, open_mode=False, allowed=ALLOWED):
    return decide_access(auth_configured=auth, user=user, allowed_emails=allowed, allow_open_mode=open_mode)


def _user(email="alice@example.com", **extra):
    return {"is_logged_in": True, "email": email, **extra}


def test_missing_login_config_fails_closed():
    assert _decide({}, auth=False) is Access.MISCONFIGURED


def test_open_mode_must_be_explicit():
    assert _decide({}, auth=False, open_mode=True) is Access.OPEN


def test_open_mode_never_skips_a_configured_login():
    assert _decide({"is_logged_in": False}, open_mode=True) is Access.LOGIN


def test_listed_email_is_allowed_whatever_its_case():
    assert _decide(_user("Alice@Example.com", email_verified=True)) is Access.ALLOWED


def test_unlisted_or_unverified_email_is_denied():
    assert _decide(_user("mallory@example.com")) is Access.DENIED
    assert _decide(_user(email_verified=False)) is Access.DENIED


def test_empty_allow_list_admits_nobody():
    assert _decide(_user(), allowed=frozenset()) is Access.DENIED
