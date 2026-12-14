"""Cold email to recipients in Israel (compliance.israel).

Israel's Communications Law, section 30A (the "spam law", 2008), forbids
sending an advertisement by email without the recipient's prior consent,
including to businesses. It allows one exception that matters here: a single
message to a business that offers to send it advertising and asks whether it
agrees. Every advertisement must also say it is one: the subject starts with
the word "פרסומת" ("advertisement"), and the message gives the sender's
name and address and a way to refuse.

So, for a recipient Sellbird places in Israel, a cold email is:

- one email only: follow-ups are cancelled, never sent;
- sent with "פרסומת" at the start of its subject (added at send time if the
  draft lacks it);
- not sent to Precleared, which doesn't cover Israel (its verdict could only
  hold the email forever); these rules apply instead.

Replies to someone who wrote to you are not cold email and are left alone.
This is not legal advice: have an Israeli lawyer confirm the wording of your
first message, which should ask permission rather than sell.
"""

from __future__ import annotations

from sellbird.send_window import recipient_country, recipient_zone, zone_country

SUBJECT_PREFIX = "פרסומת"
ONE_EMAIL_REASON = ("Israel: one cold email only (Communications Law 30A): a follow-up "
                    "needs their consent first")


def settings(config):
    """compliance.israel, or None when it is switched off."""
    israel = getattr(getattr(config, "compliance", None), "israel", None)
    return israel if israel is not None and getattr(israel, "enabled", False) else None


def _israeli_domain(email: str) -> bool:
    domain = (email or "").rpartition("@")[2].strip().lower().rstrip(".")
    return domain.endswith(".il")


async def applies(state, prospect, config, email: str = "") -> bool:
    """Whether the Israel rules cover this recipient: the rules are on, and
    the address is under .il, or Sellbird places the recipient in Israel."""
    if settings(config) is None:
        return False
    if _israeli_domain(email or getattr(prospect, "email", "")):
        return True
    if prospect is None:
        return False
    try:
        if await recipient_country(state, prospect) == "IL":
            return True
        zone = await recipient_zone(state, prospect, config)
        return bool(zone) and zone_country(zone) == "IL"
    except Exception:
        return False


def prefixed(subject: str, prefix: str = SUBJECT_PREFIX) -> str:
    """``subject`` starting with the advertisement label, once."""
    subject = (subject or "").strip()
    if subject.startswith(prefix):
        return subject
    return f"{prefix}: {subject}" if subject else prefix
