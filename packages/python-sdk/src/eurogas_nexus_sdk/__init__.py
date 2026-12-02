"""Eurogas Nexus Python SDK: typed sync & async API clients for /api.

Recommended entrypoints::

    from eurogas_nexus_sdk import NexusClient, AsyncNexusClient

    with NexusClient("http://127.0.0.1:8000", api_token="...") as client:
        quotes = client.market.quotes(hub="TTF")
        records = quotes.to_records()

Standalone functional submodules remain fully supported for backward compatibility::

    from eurogas_nexus_sdk.reference_network import fetch_nodes, NodeDTO
    from eurogas_nexus_sdk.research import compute_route_cost, RouteCostResult
"""

from eurogas_nexus_sdk._http import EtagCache, NexusAPIError, RetryPolicy, close_default_client
from eurogas_nexus_sdk._transport import (
    ResponseMeta,
    SdkPageLimitError,
    SdkProtocolError,
    SdkResult,
    iter_pages,
    post_envelope,
)
from eurogas_nexus_sdk.client import AsyncNexusClient, NexusClient
from eurogas_nexus_sdk.health_client import HealthPayload, fetch_health  # noqa: F401

__all__ = [
    "AsyncNexusClient",
    "EtagCache",
    "HealthPayload",
    "NexusAPIError",
    "NexusClient",
    "ResponseMeta",
    "RetryPolicy",
    "SdkPageLimitError",
    "SdkProtocolError",
    "SdkResult",
    "close_default_client",
    "fetch_health",
    "iter_pages",
    "post_envelope",
]
