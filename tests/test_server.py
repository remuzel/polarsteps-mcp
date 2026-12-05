"""Drive the server through a real MCP client session."""

import asyncio
from unittest.mock import Mock

from mcp import Client
from polarsteps_api import PolarstepsClient
from polarsteps_api.models import Trip, User

from polarsteps_mcp.server import create_server
from polarsteps_mcp.tools import PolarstepsTool

TRIPS = [Trip(id=1, uuid="t", name="Japan", summary="Two weeks in Japan")]


def call(response: Mock, name: str, arguments: dict):
    polarsteps = Mock(spec=PolarstepsClient)
    polarsteps.get_user_by_username.return_value = response

    async def run():
        async with Client(create_server(polarsteps)) as client:
            return await client.call_tool(name, arguments)

    return asyncio.run(run())


def test_list_tools():
    async def run():
        async with Client(create_server(Mock(spec=PolarstepsClient))) as client:
            return await client.list_tools()

    tools = asyncio.run(run()).tools
    assert {t.name for t in tools} == {t.value for t in PolarstepsTool}


def test_search_is_case_insensitive_without_duplicates():
    user = User(id=1, uuid="u", username="jane", alltrips=TRIPS)
    result = call(
        Mock(status_code=200, user=user),
        "search_trips",
        {"username": "jane", "name_query": "japan"},
    )
    assert not result.is_error
    assert [c.text for c in result.content] == ['{"id":1,"name":"Japan"}']


def test_unknown_user():
    for tool in ("get_user_profile", "get_user_stats", "get_trips"):
        result = call(Mock(status_code=404, user=None), tool, {"username": "x"})
        assert "User not found" in result.content[0].text


def test_errors_are_reported():
    expired = Mock(status_code=401, user=None)
    result = call(expired, "get_user_profile", {"username": "x"})
    assert result.is_error and "expired" in result.content[0].text

    assert call(expired, "get_user_profile", {}).is_error
    assert call(expired, "nope", {}).is_error
