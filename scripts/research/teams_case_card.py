"""Render a local Teams Adaptive Card message for a read-only Nexus case link."""

import argparse
import json
from urllib.parse import urlsplit

EVENT_TITLES = {
    "eta_revised": "Cargo ETA revised",
    "berth_unavailable": "Berth option unavailable",
    "deadline_approaching": "Decision deadline approaching",
}


def message(event: str, case_url: str, nexus_origin: str) -> dict:
    """Keep the card limited to a known event title and an approved case URL."""
    origin = urlsplit(nexus_origin)
    link = urlsplit(case_url)
    if (
        origin.scheme != "https"
        or not origin.hostname
        or origin.username is not None
        or origin.path not in ("", "/")
        or origin.query
        or origin.fragment
        or (link.scheme, link.netloc) != (origin.scheme, origin.netloc)
        or not link.path.startswith("/")
        or link.path.startswith("//")
        or link.query
        or link.fragment
        or any(ord(char) <= 32 or char == "\\" for char in case_url)
    ):
        raise ValueError("case link must be on the configured HTTPS Nexus origin")
    return {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.2",
                    "body": [{"type": "TextBlock", "text": EVENT_TITLES[event], "wrap": True}],
                    "actions": [
                        {"type": "Action.OpenUrl", "title": "Open in Nexus", "url": case_url}
                    ],
                },
            }
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", choices=EVENT_TITLES)
    parser.add_argument("case_url")
    parser.add_argument("--nexus-origin", required=True)
    args = parser.parse_args()
    print(json.dumps(message(args.event, args.case_url, args.nexus_origin), indent=2))


if __name__ == "__main__":
    main()
