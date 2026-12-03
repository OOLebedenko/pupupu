import argparse
import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path


def run_cli(main: Callable[[Path], Awaitable[None]], description: str) -> None:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--config", type=Path, default=Path("configs/dataset.toml"))
    args = parser.parse_args()
    import logging
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    asyncio.run(main(args.config))
