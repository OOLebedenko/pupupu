import json
from pathlib import Path
from string import Template
from ml.domain.models import TextExample


class PromptBuilder:
    def __init__(self, templates_dir: Path) -> None:
        self._generation = Template((templates_dir / 'generation.txt').read_text(encoding='utf-8'))
        self._annotation = Template((templates_dir / 'annotation.txt').read_text(encoding='utf-8'))

    def generation(self, domain: str, description: str, count: int) -> str:
        return self._generation.substitute(domain=domain, description=description, count=count)

    def annotation(self, examples: list[TextExample]) -> str:
        payload = [{'id': e.id, 'text': e.text} for e in examples]
        return self._annotation.substitute(examples=json.dumps(payload, ensure_ascii=False))
