"""Модели исходной разметки и преобразование в BIO."""

import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DatasetSample(BaseModel):
    """Готовый пример токенной классификации."""

    # Исходный текст и метаданные для анализа корпуса.
    text: str = Field(description="Текст")
    topic: str = Field(description="Тема")
    style: str = Field(description="Стиль")
    # Происхождение и документ используются для анализа и разбиения.
    source: str = Field("generated", description="Название источника")
    origin: Literal["synthetic", "real", "demo"] = Field("synthetic", description="Происхождение текста")
    group: str | None = Field(None, description="Идентификатор исходного документа внутри источника")
    # Каждой позиции соответствует ровно одна метка.
    tokens: list[str] = Field(min_length=1, description="Токены")
    labels: list[Literal["O", "B-TERM", "I-TERM"]] = Field(description="Метки BIO")

    @model_validator(mode="after")
    def validate_labels(self) -> Self:
        """Проверить длину последовательностей и переходы BIO."""
        if self.tokens != re.findall(r"\w+|[^\w\s]", self.text):
            raise ValueError("Токены не соответствуют исходному тексту")
        if len(self.tokens) != len(self.labels):
            raise ValueError("Число токенов и меток различается")
        previous: str = "O"
        # Продолжение допустимо только после начала или продолжения.
        for label in self.labels:
            if label == "I-TERM" and previous == "O":
                raise ValueError("Недопустимый переход O -> I-TERM")
            previous = label
        return self


class AnnotatedText(BaseModel):
    """Эталонный пример или структурированный ответ модели."""

    # Не принимаем незапрошенные поля ответа.
    model_config = ConfigDict(extra="forbid")
    # Сохраняем исходную словоформу и пунктуацию.
    text: str = Field(min_length=1, max_length=4000, description="Текст")
    entity: list[str] = Field(description="Точные фразы из текста")

    def token_matches(self) -> list[re.Match[str]]:
        """Получить слова и знаки пунктуации с их границами."""
        return list(re.finditer(r"\w+|[^\w\s]", self.text))

    def spans(self) -> list[tuple[int, int]]:
        """Получить непересекающиеся интервалы токенов.

        :return: Интервалы с исключённой правой границей.
        """
        tokens: list[re.Match[str]] = self.token_matches()
        starts: dict[int, int] = {m.start(): i for i, m in enumerate(tokens)}
        ends: dict[int, int] = {m.end(): i + 1 for i, m in enumerate(tokens)}
        spans: set[tuple[int, int]] = set()
        # Восстанавливаем все буквальные вхождения на границах токенов.
        for phrase in self.entity:
            if phrase != phrase.strip() or not any(c.isalpha() for c in phrase) or sum(c.isalnum() for c in phrase) < 2:
                raise ValueError(f"Недопустимая сущность: {phrase!r}")
            matches: list[tuple[int, int]] = [
                (starts[m.start()], ends[m.end()])
                for m in re.finditer(re.escape(phrase), self.text)
                if m.start() in starts and m.end() in ends
            ]
            if not matches:
                raise ValueError(f"Фраза отсутствует на границах токенов: {phrase!r}")
            spans.update(matches)
        ordered: list[tuple[int, int]] = sorted(spans)
        # Плоский BIO не позволяет размечать вложенные интервалы.
        for previous, current in zip(ordered, ordered[1:]):
            if current[0] < previous[1]:
                raise ValueError("Пересекающиеся сущности")
        return ordered

    @model_validator(mode="after")
    def validate_annotation(self) -> Self:
        """Проверить текст и возможность построения BIO."""
        if not any(c.isalnum() for c in self.text):
            raise ValueError("Текст не содержит букв или цифр")
        # Повторные строки не нужны: размечаются все их вхождения.
        self.entity = list(dict.fromkeys(self.entity))
        self.spans()
        return self


class GenerationTask(BaseModel):
    """Данные одного запроса к генеративной модели."""

    # Контекст генерации и целевые сущности.
    topic: str = Field(min_length=1, description="Тема")
    style: str = Field(min_length=1, description="Стиль")
    keywords: list[str] = Field(description="Обязательные сущности")
    examples: list[AnnotatedText] = Field(min_length=1, description="Эталонные примеры")
    hint: str = Field(description="Дополнительное условие")

    def check_response(self, sample: AnnotatedText) -> None:
        """Проверить покрытие заданных сущностей.

        :param sample: Ответ генеративной модели.
        """
        # Допускаем другой регистр и включение в более длинный термин.
        missing: list[str] = [
            word for word in self.keywords
            if not any(re.search(rf"(?<!\w){re.escape(word)}(?!\w)", phrase, re.IGNORECASE) for phrase in sample.entity)
        ]
        if missing:
            raise ValueError(f"В разметке отсутствуют сущности: {missing}")
        # Не принимаем буквальное копирование примера из запроса.
        if any(sample.text.casefold().split() == example.text.casefold().split() for example in self.examples):
            raise ValueError("Скопирован эталонный текст")


class GeneratedText(AnnotatedText):
    """Размеченный текст с метаданными генерации."""

    # Сохраняем происхождение примера и исходный запрос.
    topic: str = Field(description="Тема")
    style: str = Field(description="Стиль")
    keywords: list[str] = Field(description="Обязательные сущности")

    def to_bio(self) -> DatasetSample:
        """Построить BIO без обращения к генеративной модели."""
        tokens: list[str] = [m.group() for m in self.token_matches()]
        labels: list[Literal["O", "B-TERM", "I-TERM"]] = ["O"] * len(tokens)
        # Каждый интервал начинается с B, остальные позиции получают I.
        for start, end in self.spans():
            labels[start] = "B-TERM"
            for index in range(start + 1, end):
                labels[index] = "I-TERM"
        return DatasetSample(text=self.text, topic=self.topic, style=self.style, tokens=tokens, labels=labels)
