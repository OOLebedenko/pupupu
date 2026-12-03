"""Чтение локальных размеченных корпусов и унификация меток."""

import ast
import gzip
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

from ..generation.models import DatasetSample, GeneratedText


class SourceSpec(BaseModel):
    """Описание одного файла или каталога готового корпуса."""

    model_config = ConfigDict(extra="forbid")
    # Источники с одинаковым именем могут иметь отдельные готовые сплиты.
    name: str = Field(min_length=1, description="Название корпуса")
    path: Path = Field(description="Путь относительно data или абсолютный путь")
    format: Literal["phrases", "bio", "spans", "conll", "brat"] = Field(description="Формат аннотаций")
    enabled: bool = Field(True, description="Подключать источник")
    split: Literal["auto", "train", "valid", "test"] = Field("auto", description="Исходная выборка")
    origin: Literal["real", "demo", "synthetic"] = Field("real", description="Происхождение данных")
    complete_annotations: bool = Field(description="Размечены ли все целевые термины по правилам проекта")
    # Отбор типов позволяет исключать известные нерелевантные категории.
    include_types: list[str] | None = Field(None, description="Целевые типы или все типы при null")
    topic: str = Field("unknown", description="Тема по умолчанию")
    style: str = Field("unknown", description="Стиль по умолчанию")


    @model_validator(mode="after")
    def validate_format(self) -> Self:
        """Исключить фильтр типов для нетипизированных фраз."""
        if self.format == "phrases" and self.include_types is not None:
            raise ValueError("Формат phrases не содержит типов сущностей")
        return self


class Mention(BaseModel):
    """Символьный интервал отдельного упоминания."""

    # Координаты относятся к исходной строке Python, конец не включён.
    start: int = Field(ge=0, description="Начало")
    end: int = Field(gt=0, description="Конец")
    type: str = Field("TERM", min_length=1, description="Исходный тип")
    text: str | None = Field(None, description="Контрольный текст упоминания")

    @model_validator(mode="after")
    def validate_interval(self) -> Self:
        """Проверить непустой интервал."""
        if self.end <= self.start:
            raise ValueError("Пустой или обратный интервал")
        return self


class ExternalRecord(BaseModel):
    """Единая входная запись для локальных форматов."""

    # Разные форматы используют разные поля; лишние метаданные не нужны для BIO.
    text: str | None = Field(None, description="Исходный текст")
    entity: list[str] | None = Field(None, description="Точные фразы")
    tokens: list[str] | None = Field(None, description="Исходные токены")
    labels: list[str] | None = Field(None, description="Исходные метки BIO")
    entities: list[Mention] | None = Field(None, description="Символьные интервалы")
    topic: str | None = Field(None, description="Тема записи")
    style: str | None = Field(None, description="Стиль записи")
    group: str | None = Field(None, description="Идентификатор документа")

    @field_validator("entity", mode="before")
    @classmethod
    def parse_legacy_entity(cls, value: Any) -> Any:
        """Прочитать прежний строковый список без исполнения кода."""
        if isinstance(value, str):
            try:
                return ast.literal_eval(value)
            except (ValueError, SyntaxError) as error:
                raise ValueError("Некорректный строковый список entity") from error
        return value

    def to_bio(self, spec: SourceSpec) -> DatasetSample:
        """Привести фразы, интервалы или типизированные метки к общему BIO.

        :param spec: Правила подключения источника.
        :return: Проверенный пример.
        """
        topic: str = self.topic or spec.topic
        style: str = self.style or spec.style
        # Фразы обрабатываются тем же алгоритмом, что и синтетические записи.
        if spec.format == "phrases":
            if self.text is None or self.entity is None:
                raise ValueError("Для phrases требуются text и entity")
            result: DatasetSample = GeneratedText(text=self.text, entity=self.entity, topic=topic, style=style, keywords=[]).to_bio()
            return DatasetSample(**(result.model_dump() | {"source": spec.name, "origin": spec.origin, "group": self.group}))
        text: str = self.text or ""
        mentions: list[Mention] = []
        if spec.format in ("bio", "conll"):
            if not self.tokens or self.labels is None or len(self.tokens) != len(self.labels):
                raise ValueError("Требуются непустые tokens и labels одинаковой длины")
            # Если исходной строки нет, восстанавливаем её с пробелами.
            text = self.text if self.text is not None else " ".join(self.tokens)
            offset: int = 0
            active: Mention | None = None
            for token, label in zip(self.tokens, self.labels, strict=True):
                if not token or any(c.isspace() for c in token):
                    raise ValueError("Пустой токен или пробел внутри токена")
                # Последовательное сопоставление не позволяет пропустить часть текста.
                while offset < len(text) and text[offset].isspace():
                    offset += 1
                if not text.startswith(token, offset):
                    raise ValueError(f"Токен {token!r} не совпадает с исходным текстом")
                end: int = offset + len(token)
                if label == "O":
                    active = None
                else:
                    prefix, separator, kind = label.partition("-")
                    if not separator or prefix not in ("B", "I") or not kind:
                        raise ValueError(f"Неподдерживаемая BIO-метка: {label}")
                    if prefix == "B":
                        active = Mention(start=offset, end=end, type=kind)
                        mentions.append(active)
                    elif active is None or active.type != kind:
                        raise ValueError(f"Некорректное продолжение BIO: {label}")
                    else:
                        active.end = end
                offset = end
            if text[offset:].strip():
                raise ValueError("Не все символы исходного текста покрыты токенами")
        else:
            if self.text is None or self.entities is None:
                raise ValueError("Для spans/brat требуются text и entities")
            mentions = self.entities
        # Приводим все корпуса к одной токенизации и сохраняем точные границы.
        matches: list[re.Match[str]] = list(re.finditer(r"\w+|[^\w\s]", text))
        starts: dict[int, int] = {m.start(): i for i, m in enumerate(matches)}
        ends: dict[int, int] = {m.end(): i + 1 for i, m in enumerate(matches)}
        labels: list[Literal["O", "B-TERM", "I-TERM"]] = ["O"] * len(matches)
        intervals: set[tuple[int, int]] = set()
        for mention in mentions:
            if spec.include_types is not None and mention.type not in spec.include_types:
                continue
            if mention.end > len(text) or (mention.text is not None and text[mention.start:mention.end] != mention.text):
                raise ValueError("Символьная аннотация не совпадает с исходной строкой")
            if mention.start not in starts or mention.end not in ends:
                raise ValueError("Граница сущности проходит внутри токена или пробела")
            intervals.add((starts[mention.start], ends[mention.end]))
        # Вложенные или пересекающиеся интервалы требуют отдельной политики разметки.
        for start, end in sorted(intervals):
            if any(label != "O" for label in labels[start:end]):
                raise ValueError("Пересекающиеся сущности нельзя представить плоским BIO")
            labels[start] = "B-TERM"
            for i in range(start + 1, end):
                labels[i] = "I-TERM"
        return DatasetSample(text=text, topic=topic, style=style, source=spec.name, origin=spec.origin, group=self.group, tokens=[m.group() for m in matches], labels=labels)


def load_manifest(path: Path) -> list[SourceSpec]:
    """Прочитать список локальных источников.

    :param path: Путь к JSON-списку.
    :return: Включённые источники.
    """
    if not path.exists():
        return []
    return [s for s in TypeAdapter(list[SourceSpec]).validate_json(path.read_text(encoding="utf-8")) if s.enabled]


def read_conll(path: Path) -> Iterator[ExternalRecord]:
    """Прочитать двухколоночный CoNLL, включая gzip.

    :param path: Файл с токенами и метками.
    :return: Записи с идентификатором документа при наличии DOCSTART.
    """
    content: str
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as file:
            content = file.read()
    else:
        content = path.read_text(encoding="utf-8")
    tokens: list[str] = []
    labels: list[str] = []
    document: int = 0
    group: str | None = None
    # Пустые строки отделяют предложения, DOCSTART — документы.
    for line in content.splitlines() + [""]:
        if not line.strip() or line.startswith("<DOCSTART>") or line.startswith("-DOCSTART-"):
            if tokens:
                yield ExternalRecord(tokens=tokens, labels=labels, group=group)
                tokens, labels = [], []
            if line.strip():
                document += 1
                group = f"{path.resolve()}:{document}"
            continue
        columns: list[str] = line.split()
        if len(columns) != 2:
            raise ValueError(f"Ожидаются две колонки CoNLL: {line!r}")
        tokens.append(columns[0])
        labels.append(columns[1])


def read_brat(path: Path, spec: SourceSpec) -> Iterator[ExternalRecord]:
    """Прочитать пары BRAT .txt/.ann с непрерывными упоминаниями.

    :param path: Каталог корпуса.
    :param spec: Настройки отбора типов.
    :return: Документы с аннотациями.
    """
    files: list[Path] = sorted(path.rglob("*.txt"))
    if not files:
        raise ValueError(f"Нет файлов .txt в {path}")
    for file in files:
        # Сохраняем исходные переводы строк для точности координат BRAT.
        text: str = file.read_bytes().decode("utf-8")
        ann: Path = file.with_suffix(".ann")
        mentions: list[Mention] = []
        for line in ann.read_text(encoding="utf-8").splitlines():
            # Связи, атрибуты и комментарии не являются упоминаниями.
            if not line.startswith("T"):
                continue
            _, metadata, surface = line.split("\t", maxsplit=2)
            kind, coordinates = metadata.split(maxsplit=1)
            if spec.include_types is not None and kind not in spec.include_types:
                continue
            if ";" in coordinates:
                raise ValueError(f"Разрывная аннотация не поддерживается: {ann}: {line}")
            start, end = coordinates.split()
            mentions.append(Mention(start=int(start), end=int(end), type=kind, text=surface))
        yield ExternalRecord(text=text, entities=mentions, group=str(file.resolve()))


def load_source(spec: SourceSpec, data_dir: Path) -> list[DatasetSample]:
    """Загрузить локальный корпус без сетевых запросов.

    :param spec: Описание источника.
    :param data_dir: Базовый каталог путей.
    :return: Примеры в унифицированном BIO.
    """
    path: Path = data_dir / spec.path
    records: Iterator[ExternalRecord]
    if spec.format == "conll":
        records = read_conll(path)
    elif spec.format == "brat":
        records = read_brat(path, spec)
    elif path.suffix == ".jsonl":
        records = (ExternalRecord.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    else:
        records = iter(TypeAdapter(list[ExternalRecord]).validate_json(path.read_text(encoding="utf-8")))
    result: list[DatasetSample] = []
    # Ошибка останавливает сборку: неполный корпус не должен появляться незаметно.
    try:
        for record in records:
            result.append(record.to_bio(spec))
    except (ValueError, OSError) as error:
        raise ValueError(f"Источник {spec.name}, путь {path}, запись около {len(result) + 1}: {error}") from error
    if not result:
        raise ValueError(f"Источник {spec.name} пуст: {path}")
    return result
