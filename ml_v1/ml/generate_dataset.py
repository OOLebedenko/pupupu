"""Точка входа генерации синтетического корпуса."""

import asyncio
import json
import logging
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel

from .generation.client import open_client
from .generation.config import Config
from .generation.generator import generate_batch
from .generation.models import GeneratedText, GenerationTask
from .generation.preparation import ExampleBank, TopicBank, build_tasks, load_inputs


def save_json(path: Path, records: Sequence[BaseModel]) -> None:
    """Сохранить JSON атомарной заменой файла."""
    temporary: Path = path.with_suffix(".tmp")
    temporary.write_text(json.dumps([r.model_dump() for r in records], ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


async def main() -> None:
    """Загрузить входные данные и создать размеченный корпус."""
    config: Config = Config()
    config.check_generation()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger: logging.Logger = logging.getLogger(__name__)
    topics: TopicBank
    examples: ExampleBank
    topics, examples = load_inputs(config.data_dir)
    tasks: list[GenerationTask] = build_tasks(config, topics, examples)
    output: Path = config.data_dir / "generated"
    output.mkdir(parents=True, exist_ok=True)
    # Не перезаписываем результаты предыдущего запуска.
    if any(output.iterdir()):
        raise FileExistsError(f"Каталог результатов не пуст: {output}")
    # Клиент должен выполнять независимые запросы без общей истории.
    async with open_client(config) as client:
        unique: dict[str, GeneratedText] = {}
        failed: list[GenerationTask] = []
        seeds: set[str] = {" ".join(s.text.casefold().split()) for bank in examples.root.values() for s in bank}
        # Сохраняем каждый стиль отдельно и общий корпус без дубликатов.
        for style in examples.root:
            style_tasks: list[GenerationTask] = [t for t in tasks if t.style == style]
            results: list[GeneratedText | None] = await generate_batch(client, style_tasks, config, logger)
            accepted: list[GeneratedText] = []
            for task, sample in zip(style_tasks, results, strict=True):
                if sample is None:
                    failed.append(task)
                    continue
                key: str = " ".join(sample.text.casefold().split())
                # Не включаем few-shot образцы и повторные тексты в синтетический корпус.
                if key in seeds or key in unique:
                    failed.append(task)
                    continue
                unique[key] = sample
                accepted.append(sample)
            save_json(output / f"{style}_generated.json", accepted)
            logger.info(f"{style}: сохранено {len(accepted)} из {len(style_tasks)}")
    save_json(output / "generated.json", list(unique.values()))
    save_json(output / "failed.json", failed)
    logger.info(f"Итог: {len(unique)} записей; отклонено: {len(failed)}")


if __name__ == "__main__":
    asyncio.run(main())
