"""High-end interior renovation: finding prescribers on the map, reading
their sites for free signals, and handing what's true to the Writer.
Every business, name and domain here is made up."""

from pathlib import Path

import pytest

from sellbird.collectors import discover as D
from sellbird.collectors import renovation as rn
from sellbird.models.company import Company
from sellbird.signals import SIGNAL_CATALOG, seed_signal_catalog
from sellbird.site_facts import renovation_facts, site_facts
from tests.test_collectors_profile import collector, state  # noqa: F401  (fixture)

AGENCY = """<html><body>
<nav><a href="/nos-realisations">Nos réalisations</a><a href="https://other.example/p">Projets</a></nav>
<h1>Agence immobilière de prestige</h1>
<p>Appartements d&#39;exception et maisons de luxe, accompagnement sur-mesure. Bureau au Luxembourg.</p>
<div>Appartement 5 pièces à rénover entièrement, 2&nbsp;450&nbsp;000&nbsp;€ FAI</div>
<div>Maison de ville, travaux à prévoir : 1,2 M€</div>
<div>Location : 3 500 € / mois</div><div>Prix au m² : 12 000 €/m2</div><div>Honoraires 5,5 %</div>
<script>var hidden = "à rénover 9 999 999 €";</script>
</body></html>"""

PLAIN = "<html><body><h1>Boulangerie du coin</h1><p>Pain frais tous les jours. 1,20 €</p></body></html>"


# ── the detectors ──

def test_luxury_words_are_found_once_and_not_inside_other_words():
    assert rn.luxury_terms(AGENCY) == ["luxe", "prestige", "d'exception", "sur mesure"]
    assert rn.luxury_terms(PLAIN) == []
    assert rn.luxury_terms("<p>Luxembourg, Luxor Street</p>") == []


def test_listings_needing_works_are_counted_from_visible_text_only():
    assert rn.renovation_listings(AGENCY) == 2
    assert rn.renovation_listings("<p>Charming flat, needs renovation. Fixer-upper too.</p>") == 2
    assert rn.renovation_listings(PLAIN) == 0


def test_the_highest_sale_price_ignores_rents_fees_and_prices_per_metre():
    assert rn.max_listing_price(AGENCY) == 2_450_000
    assert rn.max_listing_price("Prix : 795.000 € puis 1.350.000 €") == 1_350_000
    assert rn.max_listing_price("CHF 2'400'000") == 2_400_000
    assert rn.max_listing_price("from £1.75m") == 1_750_000
    assert rn.max_listing_price("€850,000 duplex") == 850_000
    assert rn.max_listing_price(PLAIN) is None
    assert rn.max_listing_price("Loyer 4 000 € par mois") is None


def test_a_portfolio_link_must_be_on_their_own_site():
    assert rn.portfolio_link(AGENCY, "https://agence.example", "agence.example") == (
        "Nos réalisations", "https://agence.example/nos-realisations")
    other = '<a href="https://other.example/projets">Projets</a>'
    assert rn.portfolio_link(other, "https://agence.example", "agence.example") is None
    by_path = '<a href="/portfolio/">Voir</a>'
    assert rn.portfolio_link(by_path, "https://studio.example", "studio.example")[1] == (
        "https://studio.example/portfolio/")


def test_prices_read_the_french_way():
    assert rn.format_price(2_450_000) == "2,45 M€"
    assert rn.format_price(1_000_000) == "1 M€"
    assert rn.format_price(850_000) == "850 000 €"


# ── OpenStreetMap: the prescribers, in French or English ──

@pytest.mark.parametrize("term,tags", [
    ("Architecte d’intérieur", ["shop=interior_decoration", "craft=interior_decorator"]),
    ("Décoratrice", ["shop=interior_decoration", "craft=interior_decorator"]),
    ("interior designer", ["shop=interior_decoration", "craft=interior_decorator"]),
    ("Cabinet d'architecte", ["office=architect"]),
    ("Hôtel de luxe", ["tourism=hotel;stars~^[45]"]),
    ("hôtel", ["tourism=hotel"]),
    ("Agence immobilière de prestige", ["office=estate_agent"]),
    ("Conciergerie", ["office=property_management"]),
    ("Gestion de patrimoine", ["office=financial_advisor"]),
    ("Cuisiniste", ["shop=kitchen"]),
    ("Salle de bain", ["shop=bathroom_furnishing"]),
    ("immeuble", []),                      # not "meuble"
])
def test_osm_maps_renovation_prescribers(term, tags):
    assert D.OpenStreetMap()._tags(term) == tags


@pytest.mark.asyncio
async def test_osm_query_filters_hotels_by_stars_and_keeps_the_category():
    import httpx
    sent = {}

    def handler(request):
        sent["body"] = request.content.decode()
        return httpx.Response(200, json={"elements": [
            {"type": "node", "id": 1, "tags": {"name": "Hôtel Exemple", "tourism": "hotel",
                                               "stars": "5", "website": "https://hotel.example"}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        found = await D.OpenStreetMap().fetch(client, {}, D.DiscoveryQuery(
            term="hôtel de luxe", location="Paris", coordinate="48.85,2.35,10"))
    assert 'node[tourism=hotel][stars~"^[45]"](around:10000,48.85,2.35);' in sent["body"]
    assert found[0].category == "hotel" and found[0].domain == "hotel.example"


# ── the catalog and the profile ──

def test_the_renovation_signals_are_in_the_catalog_and_proposed_not_collected():
    codes = {s["code"]: s for s in SIGNAL_CATALOG}
    for code in ("LUXURY_POSITIONING", "RENOVATION_LISTINGS", "HIGH_VALUE_LISTINGS",
                 "PROJECT_PORTFOLIO"):
        assert codes[code]["collector"] == "profile"
        assert codes[code]["cost_note"].startswith("free")


@pytest.mark.asyncio
async def test_profile_reads_the_renovation_signals_only_when_confirmed(state):  # noqa: F811
    await seed_signal_catalog(state)
    for code in ("LUXURY_POSITIONING", "RENOVATION_LISTINGS", "HIGH_VALUE_LISTINGS",
                 "PROJECT_PORTFOLIO"):
        await state.set_signal_status(code, "confirmed")
    c = collector(await state.confirmed_signal_codes())
    c.state = state

    async def fake_get(url):
        return AGENCY if url.rstrip("/") == "https://agence.example" else ""
    c._get = fake_get

    cid = await state.add_company(Company(name="Agence Exemple", domain="agence.example"))
    obs = {o["signal_code"]: o for o in await c.profile_company(cid, "agence.example")}
    assert obs["LUXURY_POSITIONING"]["value_num"] == 4
    assert obs["RENOVATION_LISTINGS"]["value_num"] == 2
    assert obs["HIGH_VALUE_LISTINGS"]["value_num"] == 2_450_000
    assert obs["HIGH_VALUE_LISTINGS"]["value_text"] == "2,45 M€"
    assert obs["PROJECT_PORTFOLIO"]["evidence_url"] == "https://agence.example/nos-realisations"

    # Not confirmed: not collected, even with the page right there.
    c2 = collector(set())
    c2._get = fake_get
    c2.state = state
    assert not [o for o in await c2.profile_company(cid, "agence.example")
                if o["signal_code"] in ("LUXURY_POSITIONING", "RENOVATION_LISTINGS")]


@pytest.mark.asyncio
async def test_the_listings_page_is_read_when_the_homepage_shows_none(state):  # noqa: F811
    await seed_signal_catalog(state)
    await state.set_signal_status("RENOVATION_LISTINGS", "confirmed")
    await state.set_signal_status("HIGH_VALUE_LISTINGS", "confirmed")
    c = collector(await state.confirmed_signal_codes())
    c.state = state
    listings = "<html><body>" + ("x" * 600) + "<p>Hôtel particulier à restaurer, 6 800 000 €</p></body></html>"

    async def fake_get(url):
        if url.rstrip("/") == "https://agence.example":
            return "<html><body><h1>Bienvenue</h1></body></html>"
        return listings if url.endswith("/biens") else ""
    c._get = fake_get
    cid = await state.add_company(Company(name="Agence Exemple", domain="agence.example"))
    obs = {o["signal_code"]: o for o in await c.profile_company(cid, "agence.example")}
    assert obs["RENOVATION_LISTINGS"]["value_num"] == 1
    assert obs["RENOVATION_LISTINGS"]["evidence_url"] == "https://agence.example/biens"
    assert obs["HIGH_VALUE_LISTINGS"]["value_num"] == 6_800_000


# ── what the Writer is told ──

def test_writer_facts_name_only_what_was_found():
    facts = renovation_facts(
        {"RENOVATION_LISTINGS": 2, "HIGH_VALUE_LISTINGS": 2_450_000,
         "LUXURY_POSITIONING": 3, "PROJECT_PORTFOLIO": 1},
        {"HIGH_VALUE_LISTINGS": "2,45 M€", "LUXURY_POSITIONING": "prestige, d'exception, luxe",
         "PROJECT_PORTFOLIO": "Nos réalisations"})
    text = "\n".join(facts)
    assert "à rénover" in text and "2 mention(s)" in text
    assert "2,45 M€" in text and "prestige, d'exception, luxe" in text
    assert "Nos réalisations" in text
    # Absences and small prices are not facts.
    assert renovation_facts({"RENOVATION_LISTINGS": 0, "HIGH_VALUE_LISTINGS": 400_000,
                             "LUXURY_POSITIONING": 0, "PROJECT_PORTFOLIO": 0}, {}) == []


@pytest.mark.asyncio
async def test_site_facts_carries_the_renovation_lines(state):  # noqa: F811
    await seed_signal_catalog(state)
    cid = await state.add_company(Company(name="Agence Exemple", domain="agence.example"))
    await state.add_observations([
        {"signal_code": "RENOVATION_LISTINGS", "company_id": cid, "collector": "profile",
         "value_num": 3, "value_text": "", "confidence": 1.0, "evidence_url": "https://agence.example"},
    ])
    lines = await site_facts(state, cid)
    assert lines and "3 mention(s)" in lines[-1]


# ── the preset ──

def _home(tmp_path):
    from types import SimpleNamespace
    return SimpleNamespace(root=tmp_path, config_file=None, skills_dir=tmp_path / "skills")


def test_the_preset_is_listed_and_its_config_loads():
    from sellbird import presets
    from sellbird.config import load_config
    assert "renovation-haut-de-gamme" in presets.available()
    cfg = load_config(str(presets.presets_dir() / "renovation-haut-de-gamme" / "config.yaml"))
    assert cfg.usage.quiet_hours.timezone == "Europe/Paris"
    assert cfg.channels.email.require_approval            # nothing goes out on its own
    assert cfg.compliance.precleared.sender_country == "FR"
    # Every search term reaches a category on the free map source.
    for term in cfg.icp.industries:
        assert D.OpenStreetMap()._tags(term), term


def test_applying_the_preset_never_overwrites_without_force(tmp_path):
    from sellbird import presets
    home = _home(tmp_path)
    done = presets.apply("renovation-haut-de-gamme", home=home)
    assert done.config == tmp_path / "sellbird.local.yaml" and done.backup is None
    assert (tmp_path / "skills" / "email_rules.md").read_text(encoding="utf-8").startswith("# Règles")
    assert any("[Votre prénom]" == b for _, b in done.blanks)
    assert "RENOVATION_LISTINGS" in done.signals

    (tmp_path / "sellbird.local.yaml").write_text("persona: {}\n", encoding="utf-8")
    (tmp_path / "skills" / "email_rules.md").write_text("mine", encoding="utf-8")
    with pytest.raises(presets.PresetError, match="already exists"):
        presets.apply("renovation-haut-de-gamme", home=home)
    assert (tmp_path / "sellbird.local.yaml").read_text(encoding="utf-8") == "persona: {}\n"

    again = presets.apply("renovation-haut-de-gamme", home=home, force=True)
    assert again.backup and again.backup.read_text(encoding="utf-8") == "persona: {}\n"
    with pytest.raises(presets.PresetError, match="No preset"):
        presets.apply("nope", home=home)


def test_the_gate_refuses_an_email_with_a_blank_left_in():
    from sellbird.gate import pre_send_check
    body = ("Bonjour Claire,\n\nVotre agence propose deux appartements à rénover. "
            "Voulez-vous un chiffrage des travaux ?\n\n[Votre prénom]")
    result = pre_send_check("claire@agence.example", "vos biens à rénover", body)
    assert not result.ok and any("unfilled placeholders" in r for r in result.reasons)
    fine = pre_send_check("claire@agence.example", "vos biens à rénover", body.replace("[Votre prénom]", "Paul"))
    assert not any("placeholder" in r for r in fine.reasons)


def test_french_ai_tells_are_caught():
    from sellbird.email_style import style_problems
    bad = "Bonjour Claire,\n\nJe me permets de vous contacter au sujet de vos biens.\n\nVoulez-vous un chiffrage ?"
    assert style_problems("vos biens", bad, step=1, shape=False)
    good = ("Bonjour Claire,\n\nVotre agence propose deux appartements à rénover. "
            "Voulez-vous que je chiffre les travaux ?")
    assert style_problems("vos biens à rénover", good, step=1, shape=False) == []


def test_the_preset_covers_upscale_paris_and_israel():
    import yaml
    from sellbird.collectors.discover import area_of
    from sellbird.send_window import zone_for
    path = Path(__file__).resolve().parent.parent / "presets/renovation-haut-de-gamme/config.yaml"
    icp = yaml.safe_load(path.read_text(encoding="utf-8"))["icp"]
    assert set(icp["geography"]) == set(icp["geo_coordinates"])
    assert all(area_of(icp["geo_coordinates"][place])[0] for place in icp["geography"])
    french = [p for p in icp["geography"] if p.endswith(", France")]
    assert len(french) >= 20 and {zone_for(p) for p in french} == {"Europe/Paris"}
    assert any(p.startswith("Neuilly") for p in french)
