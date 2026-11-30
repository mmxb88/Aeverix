import importlib.metadata
import json
import pathlib
import sys

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

binary = str(pathlib.Path(sys.argv[1]).resolve())
tools = {"aevrix_workflow", "aevrix_dataflow", "aevrix_typedflow", "aevrix_recordflow"}
typed = [
    {"id": "source", "code": "emit 9007199254740993;", "fuel": 100,
     "depends_on": [], "output_type": "int", "bindings": []},
    {"id": "sink", "code": "emit input_x + 1;", "fuel": 100,
     "depends_on": ["source"], "output_type": "int",
     "bindings": [{"name": "input_x", "from": "source"}]},
]
async def probe(allow):
    args = ["--workers=2", "--fuel=200", "--output-bytes=100", "--bound-cache"]
    if allow:
        args.append("--allow-emit")
    async with stdio_client(StdioServerParameters(command=binary, args=args)) as (read, write):
        async with ClientSession(read, write) as session:
            hello = await session.initialize()
            assert {t.name for t in (await session.list_tools()).tools} == tools
            result = await session.call_tool("aevrix_typedflow", {"tasks": typed})
            assert bool(result.isError) is not allow
            if allow:
                assert result.structuredContent["values"]["sink"] == {"type": "int", "int": "9007199254740994"}
            else:
                assert result.structuredContent is None
            return hello.protocolVersion
async def main():
    with anyio.fail_after(25):
        print(json.dumps({"status":"pass","sdk":importlib.metadata.version("mcp"),
              "positive_protocol":await probe(True),"negative_protocol":await probe(False),
              "checks":["four named tools","64-bit precision","default denied/no partial result"]}))
anyio.run(main)
