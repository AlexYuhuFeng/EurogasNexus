"""Every watched publication's document link passes the rules the watcher applies to it.

Since the SSRF hardening (``9ac4045``), a document that a publication's page links is read only
when it stays on the page's own HTTPS origin (``publication_watch._on_publisher_origin``); a
document moved to another host (a CDN) makes the publication ``unreachable``. Every request,
page or document, must also be a public HTTPS address (``news_ingest._validate_public_https_url``,
the fetcher's own check, redirects included). Desk review 2026-12-03, section 1.15 and test 12:
this checks, with no network, that the document links recorded for each registry entry pass
those rules, so the hardening does not silently stop a feed.

The links are the ones recorded in ``tests/fixtures/publication_seed.py`` and
``tests/fixtures/consented_seed.py`` (the publishers' layouts and links as read on 2026-11-28,
with invented content; no publisher's file is committed). Each is derived through the watcher's
own code path (the parser's ``locate`` for a document found on a page, the request plan for a
price series or an operator's notices), not typed here. Whether the live sites still link the
same documents needs the live sites; it is not checked here.

A request plan (price series, operators' notices) is not held to the same-origin rule by the
watcher: a request on another host has that host's ``robots.txt`` read first instead. Such a
case is listed in :data:`OTHER_HOST_FINDINGS` with its finding, so a new one shows up here.
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest

from eurogas_nexus.application import publication_watch as watch
from eurogas_nexus.application.news_ingest import _validate_public_https_url
from eurogas_nexus.domain.publications.registry import (
    FETCHED_VERDICTS,
    WATCHED_PUBLICATIONS,
    watched_publication,
)
from tests.fixtures import consented_seed as seed
from tests.fixtures import publication_seed as entsog_seed

#: The instant the request plans are made for (the registry's terms check).
NOW = datetime(2026, 11, 28, 12, tzinfo=UTC)

#: The page each entry's watcher reads first, as recorded (only entries whose check reads a
#: page before the document; the others request their registry address directly).
RECORDED_PAGES: dict[str, bytes] = {
    "entsog-cam-auction-calendar": entsog_seed.page_html(entsog_seed.FILE_2627,
                                                         entsog_seed.FILE_2526),
    "eex-trading-calendar": seed.eex_calendar_page(),
    "eex-holiday-calendar": seed.eex_calendar_page(),
    "eex-ngp": seed.eex_ngp_page(),
    "fluxys-lng-zeebrugge-slots": seed.fluxys_market_page(seed.FLUXYS_NEWS),
    "dunkerque-lng-slots": seed.fluxys_market_page(seed.FLUXYS_NEWS),
}

#: The documents each entry's check reads (query strings left out), from the recorded pages.
RECORDED_DOCUMENTS: dict[str, tuple[str, ...]] = {
    "entsog-cam-auction-calendar": (entsog_seed.FILE_2627,),
    "eex-trading-calendar": (seed.EEX_GAS_XLSX,),
    "eex-holiday-calendar": (seed.EEX_HOLIDAY_PDF,),
    "ice-endex-trading-schedule": (seed.ENDEX_PDF,),
    "ice-futures-europe-trading-schedule": (seed.IFEU_PDF,),
    "fluxys-lng-zeebrugge-slots": (seed.FLUXYS_NEWS,),
    "dunkerque-lng-slots": (seed.FLUXYS_NEWS,),
    "grain-lng-uioli-board": (seed.GRAIN_PAGE,),
    "det-lng-auctions": (seed.DET_PAGE,),
    "the-imbalance-prices": (seed.THE_API,),
    "national-gas-smp": (seed.NG_API,),
    "mibgas-prices": tuple(
        seed.mibgas_url(year).split("?")[0] for year in range(watch.MIBGAS_FIRST_YEAR, 2027)
    ),
    "eex-ngp": (seed.EEX_NGP_FILE,),
}

#: Entries whose recorded document is on another host than the registry page, with the
#: finding. None is a located document (those must stay on the page's origin).
OTHER_HOST_FINDINGS: dict[str, str] = {
    "eex-ngp": (
        "the TTF neutral gas price file is on gasandregistry.eex.com while the page is on "
        "www.eex.com; read as a price series (robots.txt of that host first), so the "
        "same-origin rule does not stop it"
    ),
}

_FETCHED_WITH_PARSER = sorted(
    item.publication_id
    for item in WATCHED_PUBLICATIONS
    if item.verdict in FETCHED_VERDICTS and item.parser
)


def test_every_fetched_entry_has_a_recorded_document_link() -> None:
    assert set(RECORDED_DOCUMENTS) == set(_FETCHED_WITH_PARSER)
    assert set(OTHER_HOST_FINDINGS) <= set(RECORDED_DOCUMENTS)


def _documents_read(publication_id: str) -> list[str]:
    """The documents the watcher's own code path reads for one entry, from recorded pages."""

    item = watched_publication(publication_id)
    page = RECORDED_PAGES.get(publication_id)
    fetch = seed.ConsentedFetcher({item.url: page} if page is not None else {})
    if item.parser in watch.PARSERS:
        parser = watch.PARSERS[item.parser]
        if parser.locate is None:
            return [item.url]
        document_url = parser.locate(page, item.url)
        # The rule _check_document applies to a located document.
        assert watch._on_publisher_origin(document_url, item.url), (publication_id, document_url)
        return [document_url]
    source = watch.SERIES_SOURCES.get(item.parser) or watch.NOTICE_SOURCES[item.parser]
    first_read = SimpleNamespace(record=None)
    return [request.url for request in source.plan(item, first_read, NOW, fetch)]


@pytest.mark.parametrize("publication_id", _FETCHED_WITH_PARSER)
def test_recorded_document_links_pass_the_watchers_origin_rules(publication_id: str) -> None:
    item = watched_publication(publication_id)
    assert _validate_public_https_url(item.url) is None, item.url

    documents = _documents_read(publication_id)

    assert sorted({url.split("?")[0] for url in documents}) == sorted(
        RECORDED_DOCUMENTS[publication_id]
    )
    for url in documents:
        assert _validate_public_https_url(url) is None, url
    on_page_origin = {watch._on_publisher_origin(url, item.url) for url in documents}
    if publication_id in OTHER_HOST_FINDINGS:
        assert on_page_origin == {False}, OTHER_HOST_FINDINGS[publication_id]
        assert item.parser in watch.SERIES_SOURCES or item.parser in watch.NOTICE_SOURCES
    else:
        assert on_page_origin == {True}, (publication_id, documents)


@pytest.mark.parametrize(
    ("document_url", "allowed"),
    [
        (entsog_seed.FILE_2627, True),
        (entsog_seed.FILE_2627.replace("www.entsog.eu", "WWW.ENTSOG.EU"), True),
        (entsog_seed.FILE_2627.replace("https://", "http://"), False),
        (entsog_seed.FILE_2627.replace("www.entsog.eu", "cdn.entsog.eu"), False),
        (entsog_seed.FILE_2627.replace("www.entsog.eu", "entsog.eu"), False),
        (entsog_seed.FILE_2627.replace("www.entsog.eu", "www.entsog.eu:8443"), False),
        (entsog_seed.FILE_2627.replace("www.entsog.eu", "user@www.entsog.eu"), False),
    ],
)
def test_the_origin_rule_itself(document_url: str, allowed: bool) -> None:
    page = entsog_seed.PAGE_URL
    assert urlsplit(page).hostname == "www.entsog.eu"
    assert watch._on_publisher_origin(document_url, page) is allowed
