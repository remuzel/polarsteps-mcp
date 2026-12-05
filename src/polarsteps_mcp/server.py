import asyncio
import logging

from mcp.server import Server
from mcp.server.context import ServerRequestContext
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolRequestParams,
    CallToolResult,
    ListToolsResult,
    PaginatedRequestParams,
    Tool,
)
from polarsteps_api import PolarstepsClient
from pydantic import ValidationError

from polarsteps_mcp.tools import PolarstepsTool
from polarsteps_mcp.utils import PolarstepsError, single_text_content

logger = logging.getLogger(__name__)


def create_server(client: PolarstepsClient) -> Server:
    async def list_tools(
        ctx: ServerRequestContext, params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(
            tools=[
                Tool(
                    name=tool.value,
                    description=tool.description,
                    input_schema=tool.schema,
                )
                for tool in PolarstepsTool
            ]
        )

    async def call_tool(
        ctx: ServerRequestContext, params: CallToolRequestParams
    ) -> CallToolResult:
        try:
            tool = PolarstepsTool(params.name)
        except ValueError:
            return _error(f"Unknown tool: {params.name}")

        try:
            input = tool.model(**(params.arguments or {}))
            # The client is synchronous, keep it off the event loop
            content = await asyncio.to_thread(tool.handler, client, input)
        except ValidationError as e:
            return _error(f"Invalid arguments: {e}")
        except PolarstepsError as e:
            return _error(str(e))
        except Exception as e:
            logger.exception("Tool %s failed", tool.value)
            return _error(f"Unexpected error: {e}")
        return CallToolResult(content=[*content])

    return Server("polarsteps-mcp", on_list_tools=list_tools, on_call_tool=call_tool)


def _error(message: str) -> CallToolResult:
    return CallToolResult(content=[*single_text_content(message)], is_error=True)


async def serve() -> None:
    server = create_server(PolarstepsClient())
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream, write_stream, server.create_initialization_options()
        )


def main() -> None:
    """Entry point for the MCP server."""
    asyncio.run(serve())
