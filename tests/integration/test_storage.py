import importlib.util
from contextlib import AsyncExitStack, asynccontextmanager
from unittest.mock import AsyncMock

import pytest
from cryptography.fernet import Fernet

from mcp_entra_id.storage.oauth import build_oauth_client_storage


@pytest.mark.parametrize("backend", ["memory", "file"])
async def test_persistence(tmp_path, backend):
    def storage():
        return build_oauth_client_storage(storage_dir=tmp_path, backend=backend, encryption_key=key)

    key = Fernet.generate_key().decode()
    store = storage()
    value = {"marker": "private-test-data"}
    await store.put("example", value, collection="one")
    assert await store.get("example", collection="one") == value
    assert await store.get("example", collection="two") is None
    assert await storage().get("example", collection="one") == (
        value if backend == "file" else None
    )
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert b"private-test-data" not in path.read_bytes()
    await store.delete("example", collection="one")
    assert await store.get("example", collection="one") is None


@pytest.mark.skipif(not importlib.util.find_spec("aiobotocore"), reason="optional AWS profile")
async def test_aws_adapter(tmp_path, monkeypatch):
    from aiobotocore.client import AioBaseClient

    client = AsyncMock(spec=AioBaseClient)
    client.describe_table = AsyncMock()
    client.describe_time_to_live = AsyncMock()
    client.create_table = AsyncMock()
    client.put_item = AsyncMock()
    client.get_item = AsyncMock()
    client.describe_time_to_live.return_value = {
        "TimeToLiveDescription": {"TimeToLiveStatus": "ENABLED"}
    }

    @asynccontextmanager
    async def fake_client(**kwargs):
        assert kwargs["region_name"] == "us-east-1"
        try:
            yield client
        finally:
            await client.close()

    monkeypatch.setattr(
        "key_value.aio.stores.dynamodb.store._create_dynamodb_client_context", fake_client
    )
    async with AsyncExitStack() as resources:
        with pytest.warns(UserWarning, match="A configured store is unstable"):
            store = build_oauth_client_storage(
                storage_dir=tmp_path,
                backend="dynamodb",
                table="example",
                region="us-east-1",
                encryption_key=Fernet.generate_key().decode(),
                resources=resources,
            )
        await store.put("code", {"data": "private-test-data"}, collection="test", ttl=60)
        item = client.put_item.await_args.kwargs["Item"]
        assert "private-test-data" not in str(item)
        assert "ttl" in item
        client.get_item.return_value = {"Item": item}
        assert await store.get("code", collection="test") == {"data": "private-test-data"}
        item["ttl"] = {"N": "1"}
        assert await store.get("code", collection="test") is None
        client.create_table.assert_not_called()
    client.close.assert_awaited_once()
