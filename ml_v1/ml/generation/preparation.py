"""Загрузка словаря и выбор размеченных примеров."""

import random
from pathlib import Path
from typing import Self

from pydantic import Field, RootModel, model_validator

from .config import Config
from .models import AnnotatedText, GenerationTask


class TopicBank(RootModel[dict[str, list[str]]]):
    """Словарь сущностей по предметным областям."""

    # Исходный формат словаря не меняется.
    root: dict[str, list[str]] = Field(description="Темы и сущности")

    @model_validator(mode="after")
    def validate_topics(self) -> Self:
        """Проверить названия и убрать повторяющиеся сущности."""
        if not self.root or any(not name.strip() for name in self.root):
            raise ValueError("Необходимо указать непустые темы")
        # Пустые элементы словаря не должны становиться требованиями.
        for topic, words in self.root.items():
            self.root[topic] = list(dict.fromkeys(w.strip() for w in words if w.strip()))
        return self


class ExampleBank(RootModel[dict[str, list[AnnotatedText]]]):
    """Размеченные примеры отдельных стилей."""

    # Названия используются при сохранении файлов.
    root: dict[str, list[AnnotatedText]] = Field(description="Стили и примеры")

    @model_validator(mode="after")
    def validate_styles(self) -> Self:
        """Проверить наличие примеров и допустимость имён файлов."""
        if not self.root:
            raise ValueError("Банк примеров пуст")
        for style, examples in self.root.items():
            if not style or any(not (c.isalnum() or c in "_-") for c in style) or not examples:
                raise ValueError(f"Некорректный или пустой стиль: {style!r}")
        return self


def load_inputs(data_dir: Path) -> tuple[TopicBank, ExampleBank]:
    """Загрузить и проверить два входных JSON-файла."""
    return (
        TopicBank.model_validate_json((data_dir / "topics.json").read_text(encoding="utf-8")),
        ExampleBank.model_validate_json((data_dir / "examples.json").read_text(encoding="utf-8")),
    )


def select_examples(bank: list[AnnotatedText], count: int, rng: random.Random) -> list[AnnotatedText]:
    """Подобрать положительные и отрицательные образцы одного стиля."""
    positive: list[AnnotatedText] = [s for s in bank if s.entity]
    negative: list[AnnotatedText] = [s for s in bank if not s.entity]
    selected: list[AnnotatedText] = []
    # Показываем правила выделения и, если возможно, контрастный пример.
    if positive:
        selected.append(rng.choice(positive))
    if negative and len(selected) < count:
        selected.append(rng.choice(negative))
    remaining: list[AnnotatedText] = [s for s in bank if s not in selected]
    selected.extend(rng.sample(remaining, min(count - len(selected), len(remaining))))
    rng.shuffle(selected)
    return selected


def build_tasks(config: Config, topics: TopicBank, examples: ExampleBank) -> list[GenerationTask]:
    """Запланировать генерацию по каждой комбинации темы и стиля."""
    rng: random.Random = random.Random(config.seed)
    tasks: list[GenerationTask] = []
    hints: list[str] = ["Опиши обычную ситуацию.", "Используй новый контекст.", "Варьируй синтаксис."]
    # Группировка позволяет планировать покрытие словаря без случайных пропусков.
    for style, bank in examples.root.items():
        for topic, pool in topics.root.items():
            words: list[str] = list(pool)
            rng.shuffle(words)
            size: int = config.keywords_per_sample
            groups: list[list[str]] = [words[i:i + size] for i in range(0, len(words), size)] if size and config.cover_all else []
            for index in range(max(config.samples_per_combination, len(groups))):
                keywords: list[str] = groups[index] if index < len(groups) else rng.sample(words, min(size, len(words)))
                tasks.append(GenerationTask(topic=topic, style=style, keywords=keywords, examples=select_examples(bank, config.few_shot_count, rng), hint=rng.choice(hints)))
    return tasks
