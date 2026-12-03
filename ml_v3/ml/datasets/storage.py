from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Generic, TypeVar
from tempfile import NamedTemporaryFile
from pydantic import BaseModel

T = TypeVar('T', bound=BaseModel)


class JsonlStorage(Generic[T]):
    def __init__(self, path: Path, model: type[T]) -> None:
        self.path = path
        self.model = model

    def read(self) -> Iterator[T]:
        with self.path.open(encoding='utf-8') as file:
            for i, line in enumerate(file, 1):
                if line.strip():
                    try:
                        yield self.model.model_validate_json(line)
                    except ValueError as exc:
                        raise ValueError(f'{self.path}:{i}: invalid record') from exc

    def write(self, records: Iterable[T]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = None
        try:
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent, delete=False) as file:
                temp = Path(file.name)
                for record in records:
                    file.write(record.model_dump_json() + '\n')
            temp.replace(self.path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    def append(self, record: T) -> None:
        self.append_many([record])

    def append_many(self, records: Iterable[T]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open('a', encoding='utf-8') as file:
            for record in records:
                file.write(record.model_dump_json() + '\n')

    def exists(self) -> bool:
        return self.path.is_file()
