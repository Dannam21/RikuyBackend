import asyncio
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Protocol, TypeVar

from app.core.errors import api_error

if TYPE_CHECKING:
    from google.cloud.firestore_v1 import AsyncClient, AsyncTransaction

Document = dict[str, Any]
Result = TypeVar("Result")


class Reader(Protocol):
    async def get(self, path: str) -> Document | None: ...

    async def list(
        self, path: str, filters: dict[str, str], limit: int, after: str | None
    ) -> list[Document]: ...


class Transaction(Reader, Protocol):
    def set(self, path: str, data: Document) -> None: ...

    def delete(self, path: str) -> None: ...


class Repository(Reader, Protocol):
    async def atomic(self, operation: Callable[[Transaction], Awaitable[Result]]) -> Result: ...


class FirestoreReader:
    def __init__(
        self, client: "AsyncClient", timeout: float, transaction: "AsyncTransaction | None" = None
    ) -> None:
        self.client = client
        self.timeout = timeout
        self.transaction = transaction

    async def get(self, path: str) -> Document | None:
        async def read() -> Document | None:
            snapshot = await self.client.document(path).get(
                transaction=self.transaction, retry=None, timeout=self.timeout
            )
            return snapshot.to_dict()

        return await self._run(read)

    async def list(
        self, path: str, filters: dict[str, str], limit: int, after: str | None
    ) -> list[Document]:
        from google.cloud.firestore_v1 import FieldFilter

        async def read() -> list[Document]:
            collection = self.client.collection(path)
            query = collection.order_by("__name__")
            for field, value in filters.items():
                query = query.where(filter=FieldFilter(field, "==", value))
            if after:
                query = query.start_after({"__name__": collection.document(after)})
            snapshots = await query.limit(limit).get(
                transaction=self.transaction, retry=None, timeout=self.timeout
            )
            return [snapshot.to_dict() for snapshot in snapshots]

        return await self._run(read)

    async def _run(self, operation: Callable[[], Awaitable[Result]]) -> Result:
        from google.api_core.exceptions import GoogleAPICallError, RetryError
        from google.auth.exceptions import GoogleAuthError

        try:
            async with asyncio.timeout(self.timeout):
                return await operation()
        except (GoogleAPICallError, RetryError, GoogleAuthError, TimeoutError):
            raise api_error(503, "firestore_unavailable") from None


class FirestoreTransaction(FirestoreReader):
    def __init__(self, client: "AsyncClient", timeout: float, transaction: "AsyncTransaction") -> None:
        super().__init__(client, timeout, transaction)
        self._writer = transaction

    def set(self, path: str, data: Document) -> None:
        self._writer.set(self.client.document(path), data)

    def delete(self, path: str) -> None:
        self._writer.delete(self.client.document(path))


class FirestoreRepository(FirestoreReader):
    async def atomic(self, operation: Callable[[Transaction], Awaitable[Result]]) -> Result:
        from google.cloud.firestore_v1 import async_transactional

        @async_transactional
        async def run(transaction: "AsyncTransaction") -> Result:
            return await operation(FirestoreTransaction(self.client, self.timeout, transaction))

        async def execute() -> Result:
            try:
                return await run(self.client.transaction(max_attempts=3))
            except ValueError:
                # The SDK raises ValueError when contention exhausts the attempts.
                raise api_error(503, "firestore_unavailable") from None

        return await self._run(execute)
