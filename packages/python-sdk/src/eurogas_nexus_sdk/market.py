"""SDK client for /api/market."""

from typing import Any

from pydantic import BaseModel, Field, StrictBool, StrictStr

from eurogas_nexus_sdk._transport import SdkResult, api_url, get_envelope, get_pages


class MarketObservation(BaseModel):
    """One observed market price point published by a reporting venue.

    Attributes:
        observation_id: Unique identifier of the observation.
        market_venue: Venue or exchange that published the price.
        product: Product identifier (e.g., gas day or month-ahead).
        price: Observed price in ``currency`` per ``unit``.
        unit: Volume unit the price applies to (e.g., MWh).
        currency: ISO currency code of ``price``.
        period_start_utc: Delivery/valuation period start (ISO 8601).
        period_end_utc: Delivery/valuation period end (ISO 8601).
        observed_at_utc: Observation instant recorded by the backend; its basis
            (for example publication time or response receipt) is declared in
            ``metadata_json`` rather than assumed to be publication time. None
            when unknown.
        source_system: Originating system name; None when unknown.
        source_reference: External reference for the source record.
        source_record_id: Identifier of the record in the source system.
        freshness: Source-certified freshness status; None when not assessed.
        quality_score: Data quality score in [0, 1]; None when not assessed.
        research_only: Whether the observation is restricted to research use.
        metadata_json: Free-form metadata carried from the source payload.
        revision: Read ``as_of`` only: the revision current at that instant (None when the
            store holds no revision history for the figure).
        revision_basis: Read ``as_of`` only: ``market_event`` or ``stored_row``.
        published_at_utc: Read ``as_of`` only: when the source published that revision.
        known_from_utc: Read ``as_of`` only: when this store first held that revision.
        as_of_utc: Read ``as_of`` only: the instant asked.
    """

    observation_id: str
    market_venue: str
    product: str
    price: float
    unit: str
    currency: str
    period_start_utc: str
    period_end_utc: str
    observed_at_utc: str | None = None
    source_system: str | None = None
    source_reference: str | None = None
    source_record_id: str | None = None
    freshness: str | None = None
    quality_score: float | None = None
    research_only: bool = True
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    revision: int | None = None
    revision_basis: str | None = None
    published_at_utc: str | None = None
    known_from_utc: str | None = None
    as_of_utc: str | None = None


class FxRate(BaseModel):
    """One foreign-exchange rate observation used for price conversion.

    Attributes:
        pair: Currency pair identifier (e.g., ``GBP/EUR``).
        base_currency: ISO code of the base currency; None when implied by pair.
        quote_currency: ISO code of the quote currency; None when implied by pair.
        rate: Exchange rate of ``base_currency`` in ``quote_currency``.
        rate_type: Type of rate (e.g., spot, reference); None when unknown.
        value_date: Date the rate applies to; None when not applicable.
        observed_at_utc: Publication time of the rate (ISO 8601).
        source_system: Originating system name; None when unknown.
        source_reference: External reference for the source record.
        freshness: Source-certified freshness status; None when not assessed.
        revision: Read ``as_of`` only: the revision current at that instant.
        revision_basis: Read ``as_of`` only: ``market_event`` or ``stored_row``.
        published_at_utc: Read ``as_of`` only: when the source published that revision.
        known_from_utc: Read ``as_of`` only: when this store first held that revision.
        as_of_utc: Read ``as_of`` only: the instant asked.
    """

    pair: str
    base_currency: str | None = None
    quote_currency: str | None = None
    rate: float
    rate_type: str | None = None
    value_date: str | None = None
    observed_at_utc: str
    source_system: str | None = None
    source_reference: str | None = None
    freshness: str | None = None
    revision: int | None = None
    revision_basis: str | None = None
    published_at_utc: str | None = None
    known_from_utc: str | None = None
    as_of_utc: str | None = None


class MarketQuote(BaseModel):
    """One bid/ask quote captured from a trading venue.

    Attributes:
        quote_id: Unique identifier of the quote.
        source_system: Originating system name.
        source_record_id: Identifier of the record in the source system.
        venue: Venue that published the quote.
        instrument_id: Traded instrument identifier on the venue.
        hub: Delivery hub the quote refers to.
        product: Product identifier (e.g., day-ahead, month-ahead).
        delivery_start_utc: Delivery period start (ISO 8601).
        delivery_end_utc: Delivery period end (ISO 8601).
        bid_price: Best bid price; None when no bid exists.
        ask_price: Best ask price; None when no ask exists.
        last_price: Last traded price; None when not available.
        bid_quantity_mwh: Volume available at the bid; None when unknown.
        ask_quantity_mwh: Volume available at the ask; None when unknown.
        currency: ISO currency code of the prices.
        unit: Volume unit of the prices and quantities (e.g., MWh).
        observed_at_utc: Venue-side observation time (ISO 8601).
        received_at_utc: Time the quote was received by the platform (ISO 8601).
        source_reference: External reference for the source record.
        freshness: Source-certified freshness status.
        quality_score: Data quality score in [0, 1].
        simulated: Whether the quote is simulated rather than live.
        metadata_json: Free-form metadata carried from the source payload.
    """

    quote_id: str
    source_system: str
    source_record_id: str | None = None
    venue: str
    instrument_id: str
    hub: str
    product: str
    delivery_start_utc: str
    delivery_end_utc: str
    bid_price: float | None = None
    ask_price: float | None = None
    last_price: float | None = None
    bid_quantity_mwh: float | None = None
    ask_quantity_mwh: float | None = None
    currency: str
    unit: str
    observed_at_utc: str
    received_at_utc: str
    source_reference: str
    freshness: str
    quality_score: float
    simulated: bool
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class IntradayOpportunity(BaseModel):
    """One detected intraday arbitrage opportunity between two venues.

    Decision-support output: carries assumptions, missing inputs, and
    warnings alongside the economics so reviewers can judge the detection.

    Attributes:
        opportunity_id: Unique identifier of the opportunity.
        scan_id: Identifier of the scan run that detected it.
        opportunity_type: Type of opportunity (e.g., venue arbitrage).
        status: Lifecycle status of the opportunity.
        buy_quote_id: Quote id used for the buy side.
        sell_quote_id: Quote id used for the sell side.
        route_id: Identifier of the transport route between the venues.
        route_name: Human-readable name of the route.
        buy_venue: Venue of the buy side.
        sell_venue: Venue of the sell side.
        buy_hub: Delivery hub of the buy side.
        sell_hub: Delivery hub of the sell side.
        product: Product identifier traded on both sides.
        delivery_start_utc: Delivery period start (ISO 8601).
        delivery_end_utc: Delivery period end (ISO 8601).
        comparison_currency: Currency used for the spread comparison.
        comparison_unit: Volume unit used for the spread comparison.
        buy_ask: Ask price on the buy side.
        sell_bid: Bid price on the sell side.
        gross_spread: Raw spread before costs (sell_bid minus buy_ask).
        route_cost: Estimated transport cost per unit; None when unavailable.
        trading_cost: Estimated trading cost per unit.
        risk_buffer: Risk margin subtracted from the gross spread.
        net_margin: Net margin after all costs; None when not computed.
        max_quantity_mwh: Maximum executable volume; None when unknown.
        indicative_net_value: Indicative total value of the opportunity; None
            when not computable.
        quote_age_seconds: Age of the underlying quotes in seconds.
        confidence_score: Confidence of the detection in [0, 1].
        cost_components: Breakdown of the cost estimates.
        source_refs: References to the underlying source records.
        assumptions: Assumptions the detection relies on.
        missing_inputs: Inputs that were missing during detection.
        warnings: Non-blocking warnings about the opportunity.
        detected_at_utc: Detection time (ISO 8601).
        valid_until_utc: Time until which the opportunity is considered valid.
        simulated: Whether the opportunity comes from a simulation.
        human_review_required: Whether the opportunity needs human review.
    """

    opportunity_id: str
    scan_id: str
    opportunity_type: str
    status: str
    buy_quote_id: str
    sell_quote_id: str
    route_id: str
    route_name: str
    buy_venue: str
    sell_venue: str
    buy_hub: str
    sell_hub: str
    product: str
    delivery_start_utc: str
    delivery_end_utc: str
    comparison_currency: str
    comparison_unit: str
    buy_ask: float
    sell_bid: float
    gross_spread: float
    route_cost: float | None = None
    trading_cost: float
    risk_buffer: float
    net_margin: float | None = None
    max_quantity_mwh: float | None = None
    indicative_net_value: float | None = None
    quote_age_seconds: float
    confidence_score: float
    cost_components: list[dict] = Field(default_factory=list)
    source_refs: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    detected_at_utc: str
    valid_until_utc: str
    simulated: bool
    human_review_required: bool


class MarketSpread(BaseModel):
    """One derived price spread between two hubs.

    Attributes:
        spread_id: Unique identifier of the spread.
        name: Human-readable name of the spread.
        from_venue: Venue of the from side.
        to_venue: Venue of the to side.
        from_hub: Hub of the from side.
        to_hub: Hub of the to side.
        spread_eur_mwh: Spread value in EUR per MWh.
        period: Period the spread refers to (e.g., gas day).
    """

    spread_id: str
    name: str
    from_venue: str
    to_venue: str
    from_hub: str
    to_hub: str
    spread_eur_mwh: float
    period: str


class NormalizedMarketObservation(BaseModel):
    """A market observation normalized to a common hub/tenor schema.

    Attributes:
        observation_id: Unique identifier of the observation.
        market_venue: Venue or exchange that published the price.
        product: Product identifier in the original schema.
        price: Observed price in ``currency`` per ``unit``.
        unit: Volume unit of ``price``.
        currency: ISO currency code of ``price``.
        period_start_utc: Delivery/valuation period start (ISO 8601).
        period_end_utc: Delivery/valuation period end (ISO 8601).
        observed_at_utc: Observation instant recorded by the backend; its basis
            (for example publication time or response receipt) is declared in
            ``metadata_json`` rather than assumed to be publication time. None
            when unknown.
        source_system: Originating system name; None when unknown.
        source_reference: External reference for the source record.
        source_record_id: Identifier of the record in the source system.
        freshness: Source-certified freshness status; None when not assessed.
        quality_score: Data quality score in [0, 1]; None when not assessed.
        research_only: Whether the observation is restricted to research use.
        metadata_json: Free-form metadata carried from the source payload,
            including any declared observation-time/publication basis and
            receipt availability.
        hub: Canonical hub the observation is mapped to.
        tenor: Canonical delivery tenor (e.g., day-ahead).
        is_gas_price: Whether the observation is a gas price rather than
            another product type.
        price_gbp_mwh: Price converted to GBP per MWh; None when conversion
            is not available.
        price_gbp_mwh_exact: Exact GBP/MWh decimal text only when the backend
            performed no approximate FX conversion; None for a float-FX
            approximation or an unavailable conversion.
        price_gbp_mwh_provenance: Backend description of how ``price_gbp_mwh``
            was derived; a float-FX conversion is explicitly approximate.
        price_name: Backend canonical price name, or the source-declared
            ``price_name`` when present.
        source_price_status: Backend exact-source status (``exact``,
            ``legacy_float``, ``missing`` or ``invalid``).
        source_price_exact: Exact source price decimal text, verbatim.
        source_price_raw: Raw source price text, verbatim.
        source_price_volume_mwh_exact: Exact source volume decimal text,
            verbatim.
        source_price_volume_raw: Raw source volume text, verbatim.
        source_price_volume_status: Backend volume-evidence status.
        source_price_provenance: Backend source-price provenance description.
        source_price_issue: Stable backend refusal/missing code, or None.
        source_price_issue_detail: Backend refusal/missing detail, or None.
        source_price_source_system: Source system checked by the backend.
        source_price_source_reference: Source reference checked by the backend.
        source_price_source_dataset: Source dataset checked by the backend.
        price_float_provenance: How the canonical float relates to the exact
            source decimal or legacy float path.
        price_semantics: Backend source semantics (for example, a reference
            index rather than an executable quote).
        executable_quote: Whether the source value is executable; None when
            the backend did not classify it.
    """

    observation_id: str
    market_venue: str
    product: str
    price: float
    unit: str
    currency: str
    period_start_utc: str
    period_end_utc: str
    observed_at_utc: str | None = None
    source_system: str | None = None
    source_reference: str | None = None
    source_record_id: str | None = None
    freshness: str | None = None
    quality_score: float | None = None
    research_only: bool = True
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    hub: str
    tenor: str
    is_gas_price: bool
    price_gbp_mwh: float | None = None
    price_gbp_mwh_exact: StrictStr | None = None
    price_gbp_mwh_provenance: str | None = None
    price_name: str | None = None
    source_price_status: str | None = None
    source_price_exact: StrictStr | None = None
    source_price_raw: StrictStr | None = None
    source_price_volume_mwh_exact: StrictStr | None = None
    source_price_volume_raw: StrictStr | None = None
    source_price_volume_status: str | None = None
    source_price_provenance: str | None = None
    source_price_issue: str | None = None
    source_price_issue_detail: str | None = None
    source_price_source_system: str | None = None
    source_price_source_reference: str | None = None
    source_price_source_dataset: str | None = None
    price_float_provenance: str | None = None
    price_semantics: str | None = None
    executable_quote: StrictBool | None = None


def fetch_market_observations(
    base_url: str,
    *,
    from_utc: str | None = None,
    to_utc: str | None = None,
    product: str | None = None,
) -> list[MarketObservation]:
    """Fetch market observations, returning only the payload data.

    Args:
        base_url: Operator-provided server root URL.
        from_utc: Optional inclusive lower bound on observation time (ISO 8601
            with offset).
        to_utc: Optional inclusive upper bound on observation time (ISO 8601
            with offset).
        product: Optional product name or hub code (e.g. ``TTF``) to filter by.

    Returns:
        The observation list; response metadata (source references, warnings)
        is dropped.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    # 薄封装只取 .data：meta 里的来源引用与警告大多数调用方用不到，
    # 需要溯源/审计时改用 fetch_market_observations_result。
    return fetch_market_observations_result(
        base_url, from_utc=from_utc, to_utc=to_utc, product=product
    ).data


def fetch_market_observations_result(
    base_url: str,
    *,
    as_of: str | None = None,
    from_utc: str | None = None,
    to_utc: str | None = None,
    product: str | None = None,
    page_size: int = 1000,
    max_pages: int = 100,
) -> SdkResult[list[MarketObservation]]:
    """Fetch market observations together with backend response metadata.

    Args:
        base_url: Operator-provided server root URL.
        as_of: ISO 8601 UTC instant; read each figure as known then, with its revision
            (DATA-1). None: the current read.
        from_utc: Inclusive lower bound on observation instant (ISO 8601 with
            offset), or None.
        to_utc: Inclusive upper bound on observation instant (ISO 8601 with
            offset), or None.
        product: A product, or a hub code for all its products (``TTF``).
        page_size: Number of observations requested per keyset page.
        max_pages: Maximum pages to fetch before raising ``SdkPageLimitError``.

    Returns:
        An SdkResult whose data holds the observations and whose meta carries
        the backend envelope (source references, warnings, research-only and
        human-review flags).

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    params = {
        key: value
        for key, value in {
            "as_of": as_of, "from_utc": from_utc, "to_utc": to_utc, "product": product,
            "limit": page_size,
        }.items()
        if value
    }
    data, meta = get_pages(
        api_url(base_url, "market/observations"), params=params, max_pages=max_pages
    )
    # 同时保留 data 与 meta：meta 携带 source_references/warnings 等审计与
    # 人工复核所需信息；只要结果数据的调用方请使用不带 _result 的变体。
    return SdkResult([MarketObservation.model_validate(row) for row in data], meta)


def fetch_fx_rates(base_url: str) -> list[FxRate]:
    """Fetch foreign-exchange rates, returning only the payload data.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        The rate list; response metadata is dropped.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    return fetch_fx_rates_result(base_url).data


def fetch_fx_rates_result(base_url: str, *, as_of: str | None = None) -> SdkResult[list[FxRate]]:
    """Fetch foreign-exchange rates together with backend response metadata.

    Args:
        base_url: Operator-provided server root URL.
        as_of: ISO 8601 UTC instant; read the fixings as known then (DATA-1).

    Returns:
        An SdkResult whose data holds the rates and whose meta carries the
        backend envelope.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    params = {"as_of": as_of} if as_of else {}
    # Paged like the observations (``meta.continuation``); every page is read.
    data, meta = get_pages(api_url(base_url, "market/fx"), params=params)
    return SdkResult([FxRate.model_validate(row) for row in data], meta)


def fetch_market_quotes(base_url: str) -> list[MarketQuote]:
    """Fetch market quotes, returning only the payload data.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        The quote list; response metadata is dropped.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    return fetch_market_quotes_result(base_url).data


def fetch_market_quotes_result(base_url: str) -> SdkResult[list[MarketQuote]]:
    """Fetch market quotes together with backend response metadata.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        An SdkResult whose data holds the quotes and whose meta carries the
        backend envelope.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    data, meta = get_envelope(api_url(base_url, "market/quotes"))
    return SdkResult([MarketQuote.model_validate(row) for row in data], meta)


def fetch_intraday_opportunities(base_url: str) -> list[IntradayOpportunity]:
    """Fetch intraday opportunities, returning only the payload data.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        The opportunity list; response metadata is dropped.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    return fetch_intraday_opportunities_result(base_url).data


def fetch_intraday_opportunities_result(
    base_url: str,
) -> SdkResult[list[IntradayOpportunity]]:
    """Fetch intraday opportunities together with backend response metadata.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        An SdkResult whose data holds the opportunities and whose meta carries
        the backend envelope.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    data, meta = get_envelope(api_url(base_url, "market/opportunities"))
    return SdkResult([IntradayOpportunity.model_validate(row) for row in data], meta)


def fetch_spreads(base_url: str) -> list[MarketSpread]:
    """Fetch market spreads, returning only the payload data.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        The spread list; response metadata is dropped.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    return fetch_spreads_result(base_url).data


def fetch_spreads_result(base_url: str) -> SdkResult[list[MarketSpread]]:
    """Fetch market spreads together with backend response metadata.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        An SdkResult whose data holds the spreads and whose meta carries the
        backend envelope.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    data, meta = get_envelope(api_url(base_url, "market/spreads"))
    return SdkResult([MarketSpread.model_validate(row) for row in data], meta)


def fetch_normalized_market_observations(
    base_url: str,
) -> list[NormalizedMarketObservation]:
    """Fetch normalized market observations, returning only the payload data.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        The normalized observation list; response metadata is dropped.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    return fetch_normalized_market_observations_result(base_url).data


def fetch_normalized_market_observations_result(
    base_url: str,
) -> SdkResult[list[NormalizedMarketObservation]]:
    """Fetch normalized observations together with backend response metadata.

    Args:
        base_url: Operator-provided server root URL.

    Returns:
        An SdkResult whose data holds the normalized observations and whose
        meta carries the backend envelope.

    Raises:
        httpx.HTTPStatusError: If the backend responds with a non-2xx status.
    """
    data, meta = get_envelope(api_url(base_url, "market/normalized"))
    return SdkResult(
        [NormalizedMarketObservation.model_validate(row) for row in data], meta
    )


class GasProduct(BaseModel):
    """One resolved gas product from ``GET /api/market/products``.

    Attributes:
        code: Requested code (``DA``, ``M+1``, ``Sum-27``...).
        label: Absolute desk label (``Nov-26``, ``Q1-27``...).
        kind: Product kind (``day_ahead``, ``month``, ``season``...).
        first_gas_day: First delivered gas day (ISO date).
        last_gas_day: Last delivered gas day (ISO date, inclusive).
        gas_days: Number of delivered gas days.
        delivery_start_utc: UTC start of delivery.
        delivery_end_utc: UTC end of delivery (exclusive).
        hours: DST-true delivery hours (MWh of a 1 MW flat position).
        calendar: Gas-day calendar version.
    """

    code: str
    label: str
    kind: str
    first_gas_day: str
    last_gas_day: str
    gas_days: int
    delivery_start_utc: str
    delivery_end_utc: str
    hours: float
    calendar: str


def fetch_gas_products_result(
    base_url: str,
    *,
    trade_date: str | None = None,
    codes: list[str] | None = None,
) -> SdkResult[list[GasProduct]]:
    """Resolve gas product codes (or the standard strip) to delivery periods.

    Args:
        base_url: Operator-provided server root URL.
        trade_date: ISO trade date anchoring relative codes; server today when None.
        codes: Product codes; the standard desk strip when None.

    Returns:
        An SdkResult whose data holds the resolved products.

    Raises:
        httpx.HTTPStatusError: 422 for an unknown or fully delivered code.
    """
    params: dict[str, Any] = {}
    if trade_date:
        params["trade_date"] = trade_date
    if codes:
        params["code"] = list(codes)
    data, meta = get_envelope(api_url(base_url, "market/products"), params=params)
    return SdkResult([GasProduct.model_validate(row) for row in data["products"]], meta)


def convert_gas_price_result(
    base_url: str,
    *,
    value: float,
    from_unit: str,
    to_unit: str | None = None,
    fx_source: str = "ECB",
    fx_fixing: str | None = None,
    fx_date: str | None = None,
    fx_average_from: str | None = None,
    fx_average_to: str | None = None,
    gbp_per_eur: float | None = None,
    usd_per_eur: float | None = None,
) -> SdkResult[dict[str, Any]]:
    """Convert a gas price between EUR/MWh, GBp/th, USD/MMBtu and related units.

    Args:
        base_url: Operator-provided server root URL.
        value: Price in ``from_unit``.
        from_unit: Source quotation.
        to_unit: Target quotation; every supported quotation when None.
        fx_source: ``ECB`` (default), ``WMR`` (WM/Reuters) or ``BFIX`` (Bloomberg);
            licensed fixes need the matching data-scope grant.
        fx_fixing: Specific fixing id (e.g. ``WMR_1600_LDN``); source default when None.
        fx_date: ISO value date of the fix; latest when None.
        fx_average_from: ISO start of an averaging window (LNG pricing period).
        fx_average_to: ISO end of the averaging window (inclusive).
        gbp_per_eur: Explicit FX override; latest ECB rate when None.
        usd_per_eur: Explicit FX override; latest ECB rate when None.

    Returns:
        An SdkResult whose data holds ``converted`` values and the ``fx`` used.

    Raises:
        httpx.HTTPStatusError: 422 for an unsupported unit or missing FX rate.
    """
    params: dict[str, Any] = {"value": value, "from_unit": from_unit, "fx_source": fx_source}
    for key, item in (
        ("to_unit", to_unit),
        ("fx_fixing", fx_fixing),
        ("fx_date", fx_date),
        ("fx_average_from", fx_average_from),
        ("fx_average_to", fx_average_to),
        ("gbp_per_eur", gbp_per_eur),
        ("usd_per_eur", usd_per_eur),
    ):
        if item is not None:
            params[key] = item
    data, meta = get_envelope(api_url(base_url, "market/price-conversion"), params=params)
    return SdkResult(dict(data), meta)


def fetch_interest_rates_result(
    base_url: str,
    *,
    benchmark: str | None = None,
    limit: int = 30,
) -> SdkResult[dict[str, Any]]:
    """Fetch overnight benchmark fixings (SONIA, €STR, SOFR) and the benchmark catalogue.

    Args:
        base_url: Operator-provided server root URL.
        benchmark: ``SONIA``, ``ESTR`` or ``SOFR``; every benchmark when None.
        limit: Fixings per benchmark, newest first.

    Returns:
        An SdkResult whose data holds ``benchmarks`` and ``fixings``.

    Raises:
        httpx.HTTPStatusError: 422 for an unknown benchmark.
    """
    params: dict[str, Any] = {"limit": limit}
    if benchmark:
        params["benchmark"] = benchmark
    data, meta = get_envelope(api_url(base_url, "market/interest-rates"), params=params)
    return SdkResult(dict(data), meta)


def resolve_financing_rate_result(
    base_url: str,
    *,
    benchmark: str,
    spread_bps: float = 0.0,
    as_of: str | None = None,
) -> SdkResult[dict[str, Any]]:
    """Resolve a contract financing rate (benchmark fixing on/before ``as_of`` + spread).

    Args:
        base_url: Operator-provided server root URL.
        benchmark: ``SONIA``, ``ESTR`` or ``SOFR``.
        spread_bps: Contract spread in basis points.
        as_of: ISO observation date; server today when None.

    Returns:
        An SdkResult with the all-in rate, its ACT/365F restatement and the fixing used.

    Raises:
        httpx.HTTPStatusError: 422 ``financing_rate_unavailable`` for no or stale fixing.
    """
    params: dict[str, Any] = {"benchmark": benchmark, "spread_bps": spread_bps}
    if as_of:
        params["as_of"] = as_of
    data, meta = get_envelope(api_url(base_url, "market/financing-rate"), params=params)
    return SdkResult(dict(data), meta)


class PriceStripRow(BaseModel):
    """One hub and delivery month of the price strip (``GET /api/market/prices``, DATA-1).

    Attributes:
        hub: Hub code.
        month: Delivery month ``YYYY-MM``.
        period_start: First gas day of the month (ISO date).
        period_end: First gas day after the month (ISO date).
        side: ``mid``, ``bid`` or ``ask``.
        value: Price in the hub's own quotation; None when no price is held.
        unit: The hub's quotation unit (``EUR/MWh``, ``GBp/th``).
        value_mwh: The same price per MWh.
        unit_mwh: Per-MWh unit.
        kind: ``live_tick``, ``settlement``, ``firm_mark`` or ``derived``.
        source_system: Where the price came from.
        price_as_of_utc: When the price was observed.
        state: ``current``, ``late`` or ``stale``.
        simulated: Whether the price is a demo price.
        basis: Why this price was chosen.
        reference: The stored row the price is.
        revision: The revision current at the instant read (None: no history held).
        revision_basis: ``market_event``, ``stored_row``, ``tick``, ``firm_mark_entry`` or
            ``capture_pending``.
        published_at_utc: When the source published that revision.
        known_from_utc: When this store first held that revision.
        as_of_utc: The instant the strip was read at.
    """

    hub: str
    month: str
    period_start: str
    period_end: str
    side: str
    value: float | None = None
    unit: str | None = None
    value_mwh: float | None = None
    unit_mwh: str | None = None
    kind: str | None = None
    source_system: str | None = None
    price_as_of_utc: str | None = None
    state: str | None = None
    simulated: bool | None = None
    basis: str | None = None
    reference: str | None = None
    revision: int | None = None
    revision_basis: str | None = None
    published_at_utc: str | None = None
    known_from_utc: str | None = None
    as_of_utc: str | None = None


def fetch_price_strip_result(
    base_url: str,
    *,
    hubs: list[str],
    start: str | None = None,
    months: int = 12,
    side: str = "mid",
    include_simulated: bool = False,
    as_of: str | None = None,
) -> SdkResult[list[PriceStripRow]]:
    """Fetch the monthly price strip (curve) of some hubs, live or as known at an instant.

    Args:
        base_url: Operator-provided server root URL.
        hubs: Hub codes (``TTF``, ``NBP``...).
        start: First delivery month ``YYYY-MM``; the current month when None.
        months: Number of months, 1 to 36.
        side: ``mid``, ``bid`` or ``ask``.
        include_simulated: Include demo prices (marked ``simulated``).
        as_of: ISO 8601 UTC instant; the strip as known then. None: live.

    Returns:
        An SdkResult with one row per hub and month (empty price fields where none is held).

    Raises:
        httpx.HTTPStatusError: 422 for an unknown hub, a bad month or an unusable ``as_of``.
    """
    params: dict[str, Any] = {
        "hub": list(hubs),
        "months": months,
        "side": side,
        "include_simulated": str(bool(include_simulated)).lower(),
    }
    if start:
        params["start"] = start
    if as_of:
        params["as_of"] = as_of
    data, meta = get_envelope(api_url(base_url, "market/prices"), params=params)
    return SdkResult([PriceStripRow.model_validate(row) for row in data], meta)


class MarketChange(BaseModel):
    """One change in the market event feed (``GET /api/market/changes``, DATA-1).

    A digest, never the value: read the figure through the entitled read it belongs to.

    Attributes:
        cursor: The feed position just after this change.
        event_id: The event revision's id.
        event_key: The identity every revision of the event shares.
        event_type: ``price.updated``, ``fx.updated``, ``cargo.changed``...
        operation: ``insert`` for revision 1, ``update`` for a later revision.
        revision: The revision number.
        supersedes_event_id: The revision this one replaces, if any.
        subject_key: What changed (``hub:TTF:2027-01``, ``fx:EURGBP``, ``cargo:<id>``).
        source_id: The source or writer.
        input_class: The valuation input class it changes, if any.
        dependency_keys: The snapshot input keys the change touches.
        content_hash: Digest of what the event says.
        market_time_utc: When the fact applies.
        published_at_utc: When the source published it.
        ingested_at_utc: When this platform recorded it.
    """

    cursor: str
    event_id: str
    event_key: str
    event_type: str
    operation: str
    revision: int
    supersedes_event_id: str | None = None
    subject_key: str
    source_id: str
    input_class: str | None = None
    dependency_keys: list[str] = Field(default_factory=list)
    content_hash: str
    market_time_utc: str | None = None
    published_at_utc: str | None = None
    ingested_at_utc: str


def fetch_market_changes_result(
    base_url: str,
    *,
    after: str | None = None,
    kinds: list[str] | None = None,
    subject: str | None = None,
    limit: int = 200,
) -> SdkResult[list[MarketChange]]:
    """Fetch one page of what changed since a cursor (oldest first).

    Args:
        base_url: Operator-provided server root URL.
        after: ``meta.next_cursor`` of the previous page; None from the first event;
            ``"latest"`` for no events and the cursor of the newest one.
        kinds: Event types to include; every type when None.
        subject: Subject key prefix (``hub:TTF``, ``cargo:``); every subject when None.
        limit: Changes per page, 1 to 1000.

    Returns:
        An SdkResult whose meta carries ``next_cursor`` (store it) and ``has_more``.

    Raises:
        httpx.HTTPStatusError: 422 for an unknown cursor or event type.
    """
    params: dict[str, Any] = {"limit": limit}
    if after:
        params["after"] = after
    if kinds:
        params["kinds"] = list(kinds)
    if subject:
        params["subject"] = subject
    data, meta = get_envelope(api_url(base_url, "market/changes"), params=params)
    return SdkResult([MarketChange.model_validate(row) for row in data], meta)


def sync_market_changes(
    base_url: str,
    *,
    after: str | None = None,
    kinds: list[str] | None = None,
    subject: str | None = None,
    page_size: int = 500,
    max_pages: int = 20,
) -> tuple[list[MarketChange], str | None]:
    """Read every change since ``after`` (up to ``max_pages`` pages) and the cursor to keep.

    Args:
        base_url: Operator-provided server root URL.
        after: The cursor kept from the last sync; None from the first event.
        kinds: Event types to include; every type when None.
        subject: Subject key prefix; every subject when None.
        page_size: Changes per request, 1 to 1000.
        max_pages: Requests at most; call again with the returned cursor for the rest.

    Returns:
        The changes, oldest first, and the cursor to pass next time.

    Raises:
        httpx.HTTPStatusError: 422 for an unknown cursor or event type.
    """
    changes: list[MarketChange] = []
    cursor = after
    for _ in range(max(1, max_pages)):
        page = fetch_market_changes_result(
            base_url, after=cursor, kinds=kinds, subject=subject, limit=page_size
        )
        changes.extend(page.data)
        cursor = getattr(page.meta, "next_cursor", None) or cursor
        if not getattr(page.meta, "has_more", False):
            break
    return changes, cursor
