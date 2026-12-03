from pathlib import Path

from ml.domain.models import TextExample


class PromptBuilder:
    def __init__(self, templates_dir: Path) -> None:
        raise NotImplementedError

    def generation(self, domain: str, description: str, count: int) -> str:
        raise NotImplementedError

    def annotation(self, examples: list[TextExample]) -> str:
        raise NotImplementedError
