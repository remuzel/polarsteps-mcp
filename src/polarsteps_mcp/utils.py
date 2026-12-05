import json
from typing import Any, List, Optional, Tuple

from mcp.types import TextContent
from polarsteps_api import PolarstepsClient
from polarsteps_api.models import Trip, User
from pydantic import BaseModel
from rapidfuzz import fuzz, process
from rapidfuzz import utils as fuzz_utils


class PolarstepsError(Exception):
    """Polarsteps could not answer, as opposed to what we asked for not existing."""

    def __init__(self, status_code: int):
        match status_code:
            case 0:
                reason = "could not connect"
            case 401 | 403:
                reason = "access denied, POLARSTEPS_REMEMBER_TOKEN may have expired"
            case 429:
                reason = "rate limited, try again in a few minutes"
            case _ if status_code < 400:
                reason = "unexpected response format, its API may have changed"
            case _:
                reason = "request failed"
        super().__init__(f"Polarsteps error (HTTP {status_code}): {reason}")


def single_text_content(
    input: str | list[Any] | dict[Any, Any] | BaseModel,
) -> list[TextContent]:
    match input:
        case BaseModel():
            text = input.model_dump_json(exclude_none=True)
        case dict():
            filtered_input = {k: v for k, v in input.items() if v is not None}
            text = json.dumps(filtered_input, ensure_ascii=False)
        case list():
            text = json.dumps(input, ensure_ascii=False)
        case _:
            text = str(input)
    return [TextContent(type="text", text=text)]


def fuzzy_search_items(
    items: List[Any],
    query: str,
    field_name: str = "name",
    threshold: int = 60,
    limit: Optional[int] = None,
) -> List[Tuple[Any, float]]:
    """
    Fuzzy search items by a specific field.

    Args:
        items: List of objects/dicts to search through
        query: Search query string
        field_name: Field to search in (default: "name")
        threshold: Minimum similarity score (0-100)
        limit: Maximum number of results to return

    Returns:
        List of tuples (item, score) sorted by relevance
    """
    if not items or not query.strip():
        return []

    # Extract field values for searching
    field_values = []
    for item in items:
        if hasattr(item, field_name):
            field_values.append(getattr(item, field_name))
        elif isinstance(item, dict) and field_name in item:
            field_values.append(item[field_name])
        else:
            field_values.append("")

    # Perform fuzzy matching
    matches = process.extract(
        query,
        field_values,
        scorer=fuzz.partial_ratio,
        processor=fuzz_utils.default_process,  # ignore case & punctuation
        score_cutoff=threshold,
        limit=limit,
    )

    return [(items[index], score) for _match_text, score, index in matches]


def _get_user(polarsteps_client: PolarstepsClient, username: str) -> User:
    api_response = polarsteps_client.get_user_by_username(username)
    if api_response.user is None:
        if api_response.status_code != 404:
            raise PolarstepsError(api_response.status_code)
        return User(
            id=-1, uuid="00000000-0000-4000-8000-000000000000", username="unknown"
        )
    return api_response.user


def _get_trip(polarsteps_client: PolarstepsClient, trip_id: int) -> Trip:
    api_response = polarsteps_client.get_trip(str(trip_id))
    if api_response.trip is None:
        if api_response.status_code != 404:
            raise PolarstepsError(api_response.status_code)
        return Trip(id=-1, uuid="00000000-0000-4000-8000-000000000000")
    return api_response.trip
