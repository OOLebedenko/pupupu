from pathlib import Path

from ml.config import load_config
from ml.datasets.pipeline import create_pipeline
from scripts._cli import run_cli


async def main(config_path: Path) -> None:
    config = load_config(config_path)
    async with create_pipeline(config, use_llm=config.include_synthetic) as pipeline:
        await pipeline.run()


if __name__ == "__main__":
    run_cli(main, "Full dataset preparation")
