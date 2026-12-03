"""Дедупликация и воспроизводимое разбиение по документам."""

import logging
import random
from collections import Counter
from typing import Literal

from pydantic import BaseModel, Field

from ..generation.config import Config
from ..generation.models import DatasetSample


class CorpusRecord(BaseModel):
    """Запись с ограничением на принадлежность к выборке."""

    # Сохраняем исходную разметку и установленный владельцем корпуса сплит.
    sample: DatasetSample = Field(description="Пример BIO")
    split: Literal["auto", "train", "valid", "test"] = Field("auto", description="Исходная выборка")


def text_key(sample: DatasetSample) -> tuple[str, ...]:
    """Получить ключ без учёта регистра и пробелов между токенами."""
    return tuple(token.casefold() for token in sample.tokens)


def split_corpus(records: list[CorpusRecord], config: Config, logger: logging.Logger) -> dict[str, list[DatasetSample]]:
    """Разделить корпус, сохранив документы и исходные выборки.

    :param records: Исходные записи с ограничениями.
    :param config: Настройки разбиения.
    :param logger: Логгер приложения.
    :return: Три непересекающиеся выборки.
    """
    # Объединяем записи одного документа и дубликаты в общие компоненты.
    parents: list[int] = list(range(len(records)))

    def root(index: int) -> int:
        """Найти корень группы со сжатием пути."""
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(a: int, b: int) -> None:
        """Связать записи, которые нельзя разнести по выборкам."""
        parents[root(b)] = root(a)

    seen: dict[tuple[str, ...], int] = {}
    documents: dict[tuple[str, str], int] = {}
    for i, record in enumerate(records):
        sample: DatasetSample = record.sample
        key: tuple[str, ...] = text_key(sample)
        if key in seen:
            union(i, seen[key])
        else:
            seen[key] = i
        if sample.group is not None:
            document: tuple[str, str] = (sample.source, sample.group)
            if document in documents:
                union(i, documents[document])
            else:
                documents[document] = i
    components: dict[int, list[CorpusRecord]] = {}
    for i, record in enumerate(records):
        components.setdefault(root(i), []).append(record)
    real_only: bool = config.evaluation_mode == "real_only" or (
        config.evaluation_mode == "auto" and any(r.sample.origin == "real" for r in records)
    )
    logger.info(f"Режим оценки: {'real_only' if real_only else 'mixed'}")
    splits: dict[str, list[DatasetSample]] = {"train": [], "valid": [], "test": []}
    pending: list[list[DatasetSample]] = []
    # Для real_only синтетические записи не входят в базу расчёта долей.
    eligible_counts: Counter[str] = Counter()
    for component in components.values():
        fixed: set[str] = {r.split for r in component if r.split != "auto"}
        if len(fixed) > 1:
            raise ValueError(f"Документ или дубликаты пересекают заданные выборки: {sorted(fixed)}")
        assigned: str | None = next(iter(fixed), None)
        unique: dict[tuple[str, ...], DatasetSample] = {}
        # Реальная разметка имеет приоритет над синтетической при одинаковом тексте.
        for record in sorted(component, key=lambda r: (r.sample.origin != "real", r.split == "auto")):
            sample = record.sample
            key = text_key(sample)
            if key in unique:
                old: DatasetSample = unique[key]
                if old.labels != sample.labels:
                    if old.origin == sample.origin == "real":
                        raise ValueError(f"Конфликт разметки реальных дубликатов: {sample.source}")
                    logger.warning(f"Конфликт разметки дубликата; оставлен источник {old.source}")
                continue
            unique[key] = sample
        group: list[DatasetSample] = list(unique.values())
        # Группа с синтетическими записями целиком остаётся в train.
        if real_only and any(s.origin != "real" for s in group):
            if assigned in ("valid", "test"):
                raise ValueError("В real_only нельзя помещать синтетический документ в оценочную выборку")
            splits["train"].extend(group)
            eligible_counts["train"] += sum(s.origin == "real" for s in group)
            continue
        if assigned is None:
            pending.append(group)
        else:
            splits[assigned].extend(group)
            eligible_counts[assigned] += len(group)
    # Сначала гарантируем непустые выборки, затем приближаем целевые доли.
    rng: random.Random = random.Random(config.seed)
    rng.shuffle(pending)
    total: int = sum(eligible_counts.values()) + sum(map(len, pending))
    targets: dict[str, float] = {
        "train": total * (1 - config.valid_ratio - config.test_ratio),
        "valid": total * config.valid_ratio,
        "test": total * config.test_ratio,
    }
    for name in ("valid", "test", "train"):
        if not splits[name] and pending:
            # Малые документы позволяют сохранить более точные пропорции.
            index: int = min(range(len(pending)), key=lambda i: abs(len(pending[i]) - targets[name]))
            group = pending.pop(index)
            splits[name].extend(group)
            eligible_counts[name] += len(group)
    for group in pending:
        name = max(targets, key=lambda split: targets[split] - eligible_counts[split])
        splits[name].extend(group)
        eligible_counts[name] += len(group)
    if any(not items for items in splits.values()):
        raise ValueError("Недостаточно независимых документов для трёх выборок. Добавьте данные или измените настройки оценки.")
    for items in splits.values():
        rng.shuffle(items)
    logger.info(f"Удалено дубликатов: {len(records) - sum(map(len, splits.values()))}")
    return splits
