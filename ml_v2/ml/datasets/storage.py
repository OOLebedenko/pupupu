from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel


T = TypeVar("T", bound=BaseModel)


class JsonlStorage(Generic[T]):
    def __init__(self, path: Path, model: type[T]) -> None:
        raise NotImplementedError

    def read(self) -> Iterator[T]:
        raise NotImplementedError

    def write(self, records: Iterable[T]) -> None:
        raise NotImplementedError

    def append(self, record: T) -> None:
        raise NotImplementedError

    def append_many(self, records: Iterable[T]) -> None:
        raise NotImplementedError

    def exists(self) -> bool:
        raise NotImplementedError
