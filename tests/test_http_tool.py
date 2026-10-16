# Tests for the HTTP tool. The network test is marked and skipped by
# default so the suite runs offline. Enable with `-m network`.

import pytest                                         # Framework.
from agentcore.tools_http import HttpTool             # The tool.


@pytest.mark.asyncio
async def test_construction():
    # The tool can be built without touching the network.
    tool = HttpTool(rps=100)
    assert tool is not None
    await tool.aclose()


@pytest.mark.asyncio
@pytest.mark.network
async def test_request_ok():
    # Live network test. Only runs with `pytest -m network`.
    tool = HttpTool(rps=100)
    try:
        r = await tool.request("GET", "https://example.com")
        assert r["status"] == 200
        assert "example" in str(r["body"]).lower()
    finally:
        await tool.aclose()


@pytest.mark.asyncio
async def test_schema_shape():
    # The planner-facing schema must have the expected shape.
    from agentcore.tools_http import HTTP_SCHEMA
    assert HTTP_SCHEMA["type"] == "object"
    assert "method" in HTTP_SCHEMA["properties"]
    assert "url" in HTTP_SCHEMA["properties"]
    assert set(HTTP_SCHEMA["required"]) == {"method", "url"}
