"""Настройки подготовки синтетического корпуса."""

from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Config(BaseModel):
    """Параметры генерации и формирования выборок."""

    # Проверяем значения, заданные непосредственно в коде.
    model_config = ConfigDict(validate_default=True, extra="forbid")
    # Подключение к серверу.
    llm_url: str = Field("http://127.0.0.1:8000/v1", description="Адрес API")
    model_name: str = Field("CHANGE_ME", description="Имя модели vLLM")
    api_key_env: str = Field("VLLM_API_KEY", description="Переменная ключа API")
    # Пути не зависят от текущей рабочей директории.
    data_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[1] / "data", description="Каталог данных")
    # Управление составом корпуса.
    keywords_per_sample: int = Field(2, ge=0, description="Сущностей на текст")
    samples_per_combination: int = Field(5, ge=1, description="Минимум текстов на тему и стиль")
    few_shot_count: int = Field(3, ge=1, description="Примеров в запросе")
    cover_all: bool = Field(False, description="Планировать покрытие словаря")
    # Ограничения запросов и воспроизводимость выбора.
    max_concurrent_requests: int = Field(8, ge=1, description="Параллельных запросов")
    max_retries: int = Field(3, ge=1, description="Попыток сетевого запроса")
    validation_attempts: int = Field(3, ge=1, description="Попыток исправления разметки")
    temperature: float = Field(0.7, ge=0, le=2, description="Температура генерации")
    seed: int = Field(42, description="Зерно выбора и разбиения")

    # Встроенный клиент не требует внутренней библиотеки проекта.
    client_backend: Literal["httpx", "project"] = Field("httpx", description="Адаптер vLLM")
    timeout: float = Field(120, gt=0, description="Таймаут запроса")
    max_tokens: int = Field(2048, ge=1, description="Лимит токенов ответа")
    enable_thinking: bool | None = Field(None, description="Параметр шаблона vLLM для моделей с reasoning; null не передаёт параметр")
    # Подготовка корпуса не требует подключения к модели.
    include_generated: bool = Field(True, description="Включать синтетический корпус, если он существует")
    include_examples: bool = Field(False, description="Включать few-shot примеры только в train")
    evaluation_mode: Literal["auto", "mixed", "real_only"] = Field("auto", description="Режим формирования оценочных выборок")
    allow_partial_annotations: bool = Field(False, description="Разрешить заведомо неполную разметку")
    valid_ratio: float = Field(0.1, gt=0, lt=1, description="Доля валидации для неразделённых данных")
    test_ratio: float = Field(0.1, gt=0, lt=1, description="Доля теста для неразделённых данных")

    @model_validator(mode="after")
    def validate_ratios(self) -> Self:
        """Оставить положительную долю обучающей выборки."""
        if self.valid_ratio + self.test_ratio >= 1:
            raise ValueError("Сумма valid_ratio и test_ratio должна быть меньше 1")
        if self.cover_all and not self.keywords_per_sample:
            raise ValueError("Для cover_all требуется хотя бы одна сущность на текст")
        return self

    def check_generation(self) -> None:
        """Проверить настройки, необходимые только при генерации."""
        if not self.llm_url.strip() or self.model_name.strip() in ("", "CHANGE_ME"):
            raise ValueError("Укажите llm_url и model_name в config.py")
