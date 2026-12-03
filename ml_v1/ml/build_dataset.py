"""Объединение готовых и синтетических корпусов, разметка BIO и разбиение."""

import argparse
import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from .datasets.sources import SourceSpec, load_manifest, load_source
from .datasets.splitting import CorpusRecord, split_corpus, text_key
from .generation.config import Config
from .generation.models import DatasetSample, GeneratedText
from .generation.preparation import ExampleBank


def save_jsonl(path: Path, samples: list[DatasetSample]) -> None:
    """Записать по одному примеру на строку с атомарной заменой."""
    temporary: Path = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as file:
        for sample in samples:
            file.write(sample.model_dump_json() + "\n")
    temporary.replace(path)


def main() -> None:
    """Собрать корпус из настроенных локальных источников."""
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Сборка BIO-корпуса")
    parser.add_argument("--demo", action="store_true", help="Использовать только демонстрационный корпус")
    parser.add_argument("--output", type=Path, help="Отдельный каталог выборок")
    args: argparse.Namespace = parser.parse_args()
    config: Config = Config()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logger: logging.Logger = logging.getLogger(__name__)
    records: list[CorpusRecord] = []
    # Демонстрационный режим не требует модели или пользовательских данных.
    specs: list[SourceSpec] = [SourceSpec(name="demo", path=Path("demo/annotated.json"), format="phrases", origin="demo", complete_annotations=True)] if args.demo else load_manifest(config.data_dir / "sources.json")
    for spec in specs:
        if not spec.complete_annotations:
            if not config.allow_partial_annotations:
                raise ValueError(f"Источник {spec.name} имеет неполную разметку; подтвердите допустимость в config.py или исключите источник")
            logger.warning(f"Неполная разметка {spec.name}: неразмеченные термины могут получить O")
        samples: list[DatasetSample] = load_source(spec, config.data_dir)
        records.extend(CorpusRecord(sample=s, split=spec.split) for s in samples)
        logger.info(f"{spec.name}: загружено {len(samples)} записей")
    generated: Path = config.data_dir / "generated/generated.json"
    if not args.demo and config.include_generated and generated.exists():
        synthetic: list[GeneratedText] = TypeAdapter(list[GeneratedText]).validate_json(generated.read_text(encoding="utf-8"))
        records.extend(CorpusRecord(sample=s.to_bio()) for s in synthetic)
        logger.info(f"Синтетический корпус: {len(synthetic)} записей")
    # Few-shot примеры уже известны генератору, поэтому не допускаем их в оценку.
    seed_keys: set[tuple[str, ...]] = set()
    examples_path: Path = config.data_dir / "examples.json"
    if not args.demo and examples_path.exists():
        bank: ExampleBank = ExampleBank.model_validate_json(examples_path.read_text(encoding="utf-8"))
        for style, examples in bank.root.items():
            for example in examples:
                seed_keys.add(tuple(t.casefold() for t in re.findall(r"\w+|[^\w\s]", example.text)))
                if config.include_examples:
                    sample = GeneratedText(text=example.text, entity=example.entity, topic="unknown", style=style, keywords=[]).to_bio()
                    sample = DatasetSample(**(sample.model_dump() | {"source": "few_shot", "origin": "real"}))
                    records.append(CorpusRecord(sample=sample, split="train"))
    for record in records:
        if text_key(record.sample) in seed_keys:
            if record.split in ("valid", "test"):
                raise ValueError("Few-shot пример присутствует в заданной оценочной выборке")
            record.split = "train"
    if not records:
        raise ValueError("Нет данных: подключите sources.json, сгенерируйте корпус или используйте --demo")
    if args.demo:
        config.evaluation_mode = "mixed"
    actual_mode: str = "real_only" if config.evaluation_mode == "real_only" or (config.evaluation_mode == "auto" and any(r.sample.origin == "real" for r in records)) else "mixed"
    splits: dict[str, list[DatasetSample]] = split_corpus(records, config, logger)
    output: Path = args.output or config.data_dir / ("demo_splits" if args.demo else "splits")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError(f"Каталог выборок не пуст: {output}")
    # Проверяем наличие положительных примеров и сохраняем статистику по источникам.
    report: dict[str, Any] = {"seed": config.seed, "valid_ratio": config.valid_ratio, "test_ratio": config.test_ratio, "evaluation_mode": actual_mode, "splits": {}}
    for name, split in splits.items():
        counts: Counter[str] = Counter(label for sample in split for label in sample.labels)
        if not counts["B-TERM"]:
            logger.warning(f"В {name} нет положительных примеров")
        report["splits"][name] = {"records": len(split), "labels": {label: counts[label] for label in ("O", "B-TERM", "I-TERM")}, "sources": dict(Counter(s.source for s in split)), "origins": dict(Counter(s.origin for s in split))}
        save_jsonl(output / f"{name}.jsonl", split)
        logger.info(f"{name}: {len(split)} текстов, {counts['B-TERM']} упоминаний")
    (output / "stats.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "labels.json").write_text(json.dumps({"O": 0, "B-TERM": 1, "I-TERM": 2}, indent=2), encoding="utf-8")
    logger.info(f"Выборки сохранены в {output}")


if __name__ == "__main__":
    main()
