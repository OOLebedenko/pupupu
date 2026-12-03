import asyncio
from pathlib import Path

import pytest
from pydantic import ValidationError

from ml.config import SplitConfig, load_config
from ml.datasets.pipeline import create_pipeline
from ml.domain.labels import ID2LABEL, LABEL2ID
from ml.domain.models import DatasetSample


ROOT = Path(__file__).resolve().parents[1]


def test_config():
    config = load_config(ROOT / "configs/dataset.toml")
    assert config.generation.tasks
    assert config.include_synthetic


def test_label_contract():
    assert LABEL2ID == {"O": 0, "B-TERM": 1, "I-TERM": 2}
    assert ID2LABEL[2] == "I-TERM"
    sample = DatasetSample.model_validate({
        "id": "001", "text": "МГУ использует сетевой протокол.",
        "keywords": ["МГУ", "сетевой протокол"],
        "tokens": ["МГУ", "использует", "сетевой", "протокол", "."],
        "kw_tags": [1, 0, 1, 2, 0],
        "metadata": {"source": "synthetic", "document_id": "001"},
    })
    assert sample.model_dump(mode="json")["kw_tags"] == [1, 0, 1, 2, 0]


def test_invalid_split_ratios():
    with pytest.raises(ValidationError):
        SplitConfig(train=0.9, validation=0.1, test=0.1)


def test_factory_is_intentionally_unimplemented():
    async def run():
        config = load_config(ROOT / "configs/dataset.toml")
        async with create_pipeline(config, use_llm=False):
            pytest.fail("Scaffold must not pretend to run a real pipeline")

    with pytest.raises(NotImplementedError):
        asyncio.run(run())
