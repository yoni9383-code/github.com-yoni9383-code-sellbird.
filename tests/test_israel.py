"""Reaching businesses in Israel: an area of any shape, the Sunday-to-Thursday
week, French speakers first, Hebrew sites and shekel prices, and the
one-email rule of the Communications Law. Every name here is made up."""

from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest

from sellbird import israel
from sellbird.collectors import discover as D
from sellbird.collectors import renovation as rn
from sellbird.config import ComplianceConfig, SendWindowConfig
from sellbird.send_window import in_window, next_send_time, weekend_days
from sellbird.site_facts import renovation_facts
from sellbird.state import Company, Prospect
from tests.test_outbox_native import FakeProvider, _now_iso, make_sender, state  # noqa: F401

TRIANGLE = "poly: 32.40 34.84; 32.33 34.97; 31.86 35.29; 31.71 35.24; 31.70 34.58; 31.82 34.62"


# ── the area ──

def test_a_polygon_becomes_a_circle_for_other_sources_and_stays_exact_for_the_map():
    circle, poly = D.area_of(TRIANGLE)
    lat, lng, radius = circle.split(",")
    assert 31.7 < float(lat) < 32.4 and 34.5 < float(lng) < 35.3 and int(radius) >= 40
    assert poly.split()[:2] == ["32.40000", "34.84000"] and len(poly.split()) == 12
    assert D.area_of("48.8566,2.3522,8") == ("48.8566,2.3522,8", "")
    assert D.area_of("poly: 1 2; 3 4") == ("", "")          # two corners are not an area


def test_queries_carry_the_polygon():
    icp = SimpleNamespace(industries=["architecte d'intérieur"], geography=["Centre, Israël"],
                          geo_coordinates={"Centre, Israël": TRIANGLE}, keyword_variants={})
    [q] = D.build_queries(SimpleNamespace(icp=icp, product=SimpleNamespace(name="x")))
    assert q.polygon and q.coordinate


@pytest.mark.asyncio
async def test_osm_searches_inside_the_polygon_and_keeps_the_country():
    sent = {}

    def handler(request):
        sent["body"] = request.content.decode()
        return httpx.Response(200, json={"elements": [
            {"type": "node", "id": 7, "tags": {"name": "Studio Exemple", "shop": "interior_decoration",
                                               "addr:city": "Tel Aviv", "website": "https://studio.example"}}]})

    circle, poly = D.area_of(TRIANGLE)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        [found] = await D.OpenStreetMap().fetch(client, {}, D.DiscoveryQuery(
            term="אדריכלות פנים", location="Centre, Israël", coordinate=circle, polygon=poly))
    assert f'node[shop=interior_decoration](poly:"{poly}");' in sent["body"]
    assert "around:" not in sent["body"]
    assert found.location == "Tel Aviv, Israël"


# ── the working week ──

def test_the_israeli_week_is_sunday_to_thursday():
    assert weekend_days("Asia/Jerusalem") == frozenset({4, 5})
    assert weekend_days("Europe/Paris") == frozenset({5, 6})
    window = SendWindowConfig(start="09:00", end="18:00")
    friday_10_il = datetime(2026, 12, 18, 8, 0)      # 10:00 in Israel, a Friday
    sunday_10_il = datetime(2026, 12, 20, 8, 0)      # 10:00 in Israel, a Sunday
    assert not in_window(friday_10_il, "Asia/Jerusalem", window)
    assert in_window(sunday_10_il, "Asia/Jerusalem", window)
    assert not in_window(sunday_10_il, "Europe/Paris", window)
    nxt = next_send_time(friday_10_il, "Asia/Jerusalem", window)
    assert nxt.date() == sunday_10_il.date()


# ── French speakers, Hebrew and shekels ──

HE_AGENCY = """<html lang="he"><body><a href="/projects">הפרויקטים שלנו</a>
<p>דירת גן יוקרתית, דורשת שיפוץ, 6.5 מיליון ₪</p><p>פנטהאוז ₪4,200,000</p>
<p>שירות דובר צרפתית</p></body></html>"""


def test_hebrew_sites_are_read():
    assert rn.luxury_terms(HE_AGENCY) == ["יוקרתי"]
    assert rn.renovation_listings(HE_AGENCY) == 1
    assert rn.max_listing_price(HE_AGENCY) == 6_500_000
    assert rn.max_listing_price('מחיר: 3,950,000 ש"ח') == 3_950_000
    assert rn.portfolio_link(HE_AGENCY, "https://a.example", "a.example")[1] == "https://a.example/projects"
    assert rn.luxury_terms("<p>יוקר המחיה</p>") == []   # "cost of living" is not luxury


@pytest.mark.parametrize("html,level", [
    ('<html lang="fr-FR"><body>Bonjour</body></html>', 2),
    ('<html><body><p>Nous rénovons vos appartements avec vous et pour vous, dans les règles.</p></body></html>', 2),
    ('<html><head><link rel="alternate" hreflang="fr" href="/fr/"></head><body>Homes</body></html>', 1),
    ('<html lang="en"><body><a href="/fr/">Français</a></body></html>', 1),
    (HE_AGENCY, 1),
    ('<html lang="he"><body>אדריכלות פנים</body></html>', 0),
])
def test_french_speakers_are_recognised(html, level):
    assert rn.french_speaking(html)[0] == level


def test_the_writer_is_told_which_language_to_write_in():
    assert "write to them in French" in renovation_facts(
        {"FRENCH_SPEAKING": 1}, {"FRENCH_SPEAKING": "dit parler français; site: he"})[0]
    assert "write in Hebrew" in renovation_facts(
        {"FRENCH_SPEAKING": 0}, {"FRENCH_SPEAKING": "site: he"})[0]


@pytest.mark.asyncio
async def test_french_speakers_are_written_for_first(state):  # noqa: F811
    from sellbird.agents.writer import Writer
    from sellbird.signals import seed_signal_catalog
    await seed_signal_catalog(state)
    ids = {}
    for name, level in (("israeli", 0), ("franco", 2), ("unknown", None)):
        cid = await state.add_company(Company(name=name, domain=f"{name}.example"))
        if level is not None:
            await state.add_observations([{"signal_code": "FRENCH_SPEAKING", "company_id": cid,
                                           "collector": "profile", "value_num": level, "value_text": "",
                                           "confidence": 1.0, "evidence_url": ""}])
        ids[name] = cid
    people = [SimpleNamespace(company_id=ids[n], name=n) for n in ("israeli", "unknown", "franco")]
    writer = Writer.__new__(Writer)
    writer.state = state
    writer.config = SimpleNamespace(writer=SimpleNamespace(priority_signals=["FRENCH_SPEAKING"]))
    ordered = await writer._by_priority(people)
    assert [p.name for p in ordered] == ["franco", "israeli", "unknown"]


def test_hebrew_terms_reach_the_map():
    assert D.OpenStreetMap()._tags("אדריכלות פנים") == ["shop=interior_decoration", "craft=interior_decorator"]
    assert D.OpenStreetMap()._tags("מלון יוקרה") == ["tourism=hotel;stars~^[45]"]
    assert D.OpenStreetMap()._tags('תיווך נדל"ן') == ["office=estate_agent"]


# ── the law ──

def test_the_label_is_added_once():
    assert israel.prefixed("vos biens à rénover") == "פרסומת: vos biens à rénover"
    assert israel.prefixed("פרסומת: הנכסים שלכם") == "פרסומת: הנכסים שלכם"


async def _israeli(state, email="dana@studio.example", location="Tel Aviv, Israel"):
    cid = await state.add_company(Company(name="Studio", domain=email.split("@")[1], location=location))
    return await state.add_prospect(Prospect(
        first_name="Dana", last_name="Exemple", title="Fondatrice", company="Studio",
        company_id=cid, email=email, email_status="verified", email_verified=True))


async def _queue(state, pid, email, step, subject="vos projets en cours"):
    return await state.add_outbox_item(
        prospect_id=pid, to_email=email, subject=subject,
        body="Bonjour Dana,\n\nVotre studio présente ses projets. Puis-je vous envoyer nos réalisations ?",
        send_at=_now_iso(), status="approved", campaign_id="c1", step=step, kind="sequence")


def _sender(state, provider):  # noqa: F811
    sender = make_sender(state, provider)
    sender.config.compliance = ComplianceConfig()
    return sender


@pytest.mark.asyncio
async def test_israel_one_email_labelled_and_no_follow_up(state):  # noqa: F811
    pid = await _israeli(state)
    first = await _queue(state, pid, "dana@studio.example", step=1)
    second = await _queue(state, pid, "dana@studio.example", step=2)
    provider = FakeProvider()
    sender = _sender(state, provider)
    await sender._drain_due()          # the first email goes out
    await sender._drain_due()          # the follow-up is now due, and is stopped
    rows = {r["id"]: r for r in await state.get_outbox()}
    assert rows[second]["status"] == "cancelled" and "one cold email" in rows[second]["error"]
    assert [m["subject"] for m in provider.sent] == ["פרסומת: vos projets en cours"]
    assert rows[first]["subject"].startswith("פרסומת")


@pytest.mark.asyncio
async def test_an_il_address_counts_even_without_a_location(state):  # noqa: F811
    pid = await _israeli(state, email="dana@studio.co.il", location="")
    assert await israel.applies(state, await state.get_prospect(pid),
                                SimpleNamespace(compliance=ComplianceConfig()))


@pytest.mark.asyncio
async def test_french_recipients_are_untouched(state):  # noqa: F811
    pid = await _israeli(state, email="paul@agence.example", location="Paris, France")
    await _queue(state, pid, "paul@agence.example", step=2)
    provider = FakeProvider()
    await _sender(state, provider)._drain_due()
    assert [m["subject"] for m in provider.sent] == ["vos projets en cours"]


@pytest.mark.asyncio
async def test_the_rules_can_be_switched_off(state):  # noqa: F811
    pid = await _israeli(state)
    await _queue(state, pid, "dana@studio.example", step=2)
    provider = FakeProvider()
    sender = _sender(state, provider)
    sender.config.compliance.israel.enabled = False
    await sender._drain_due()
    assert [m["subject"] for m in provider.sent] == ["vos projets en cours"]
