from __future__ import annotations

from contextlib import AsyncExitStack
from pathlib import Path

from cryptography.fernet import Fernet
from key_value.aio.protocols.key_value import AsyncKeyValue
from key_value.aio.stores.filetree import (
    FileTreeStore,
    FileTreeV1CollectionSanitizationStrategy,
    FileTreeV1KeySanitizationStrategy,
)
from key_value.aio.stores.memory import MemoryStore
from key_value.aio.wrappers.encryption import FernetEncryptionWrapper

# The memory store evicts entries beyond this. Anyone can register a client, so
# /register is rate limited to slow down attempts to push real clients out.
_MEMORY_MAX_ENTRIES = 10_000


def build_oauth_client_storage(
    *,
    storage_dir: str | Path,
    encryption_key: str,
    resources: AsyncExitStack | None = None,
    backend: str = "memory",
    table: str = "",
    region: str = "",
) -> AsyncKeyValue:
    if backend == "memory":
        return MemoryStore(max_entries_per_collection=_MEMORY_MAX_ENTRIES)
    fernet = Fernet(encryption_key)
    if backend == "dynamodb":
        from key_value.aio.stores.dynamodb import DynamoDBStore  # noqa: PLC0415 - load only when selected

        if not table or not region:
            raise ValueError("DynamoDB requires table and region")
        db = DynamoDBStore(table_name=table, region_name=region, auto_create=False)
        if resources is None:
            raise ValueError("DynamoDB requires managed lifecycle")
        resources.push_async_callback(db.close)
        return FernetEncryptionWrapper(key_value=db, fernet=fernet)
    if backend != "file":
        raise ValueError("Unknown OAuth storage backend")
    resolved_dir = Path(storage_dir).expanduser()
    resolved_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    store = FileTreeStore(
        data_directory=resolved_dir,
        key_sanitization_strategy=FileTreeV1KeySanitizationStrategy(resolved_dir),
        collection_sanitization_strategy=FileTreeV1CollectionSanitizationStrategy(resolved_dir),
    )
    return FernetEncryptionWrapper(key_value=store, fernet=fernet)
