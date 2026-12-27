"""Exercise the actual MCP transport and native report without touching user state."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class BaoMCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_saved_guide_and_missing_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp, "path-of-bao")
            root.mkdir()
            params = StdioServerParameters(
                command=sys.executable,
                args=[str(Path(__file__).with_name("bao_mcp.py"))],
                env={
                    "XDG_STATE_HOME": tmp,
                    "XDG_CACHE_HOME": tmp,
                    "PATH": os.environ["PATH"],
                },
            )
            async with (
                stdio_client(params) as streams,
                ClientSession(*streams) as client,
            ):
                await client.initialize()
                tools = (await client.list_tools()).tools
                self.assertEqual(len(tools), 4)
                self.assertTrue((await client.call_tool("next_steps", {})).isError)
                source = '{"name":"Plan","skills":["Arc"],"inventory_slots":[{"inventory_id":"Boots","additional_text":"Life"}]}'
                digest = hashlib.sha256(source.encode()).hexdigest()
                (root / f"{digest}.guide").write_text(source)
                state = json.dumps(
                    {
                        "character": "PrivateHero",
                        "profiles": {"PrivateHero": {"level": 27, "selected": digest}},
                        "library": {digest: "Plan"},
                        "loadouts": {
                            "PrivateHero": {"label": "PoB", "stats": {"Life": "532"}}
                        },
                    }
                )
                (root / "state.json").write_text(state)
                for tool in tools:
                    result = await client.call_tool(tool.name, {})
                    self.assertFalse(result.isError, result)
                    self.assertNotIn("PrivateHero", str(result))
                    self.assertIn("Plan", str(result))
                    if tool.name == "character_stats":
                        self.assertIn("532", str(result))
                    if tool.name == "next_steps":
                        self.assertIn("Arc", str(result))
                self.assertEqual((root / "state.json").read_text(), state)
                self.assertTrue((await client.get_prompt("review_build")).messages)


if __name__ == "__main__":
    unittest.main()
