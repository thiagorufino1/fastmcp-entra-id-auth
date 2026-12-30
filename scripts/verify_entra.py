"""Interactive smoke test for the temporary single-tenant localhost app."""

import asyncio
from pathlib import Path
from uuid import UUID

import msal
from dotenv import dotenv_values
from fastmcp import Client

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
EXPECTED = {"soma": 8, "subtracao": 4, "multiplicacao": 12, "divisao": 3}


async def check() -> None:
    env = dotenv_values(ENV_FILE)
    tenant = UUID(env["AZURE_TENANT_ID"] or "")
    client_id = UUID(env["AZURE_CLIENT_ID"] or "")
    if env.get("AUTH_MODE") != "jwt" or env.get("MCP_BASE_URL") != "http://localhost:8000":
        raise SystemExit("This test requires the local JWT profile on port 8000.")
    application = msal.PublicClientApplication(
        str(client_id), authority=f"https://login.microsoftonline.com/{tenant}"
    )
    result = await asyncio.to_thread(
        application.acquire_token_interactive, scopes=[f"{client_id}/access_as_user"], timeout=150
    )
    if "access_token" not in result:
        raise SystemExit(f"Entra sign-in failed: {result.get('error_codes', [])}")
    async with Client("http://localhost:8000/mcp", auth=result["access_token"]) as client:
        tools = await client.list_tools()
        if {tool.name for tool in tools} != set(EXPECTED):
            raise SystemExit("Unexpected tool inventory")
        for name, expected in EXPECTED.items():
            reply = await client.call_tool(name, {"a": 6, "b": 2})
            if (
                not reply.structured_content
                or reply.structured_content.get("resultado") != expected
            ):
                raise SystemExit(f"Unexpected result from {name}")
            print(f"{name} OK")


if __name__ == "__main__":
    asyncio.run(check())
