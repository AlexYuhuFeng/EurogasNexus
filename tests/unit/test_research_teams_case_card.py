import pytest

from scripts.research.teams_case_card import message

ORIGIN = "https://nexus.example"


def test_card_contains_only_event_and_case_link():
    card = message("eta_revised", f"{ORIGIN}/cases/demo", ORIGIN)["attachments"][0]["content"]
    assert card["body"][0]["text"] == "Cargo ETA revised"
    assert card["actions"] == [
        {"type": "Action.OpenUrl", "title": "Open in Nexus", "url": f"{ORIGIN}/cases/demo"}
    ]


@pytest.mark.parametrize("link", [
    "https://other.example/cases/demo",
    "http://nexus.example/cases/demo",
    "https://nexus.example//other.example",
    "https://nexus.example/cases/demo?token=private",
])
def test_card_rejects_non_nexus_and_secret_bearing_links(link):
    with pytest.raises(ValueError, match="configured HTTPS"):
        message("eta_revised", link, ORIGIN)
