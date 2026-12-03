import json
import re


class DemoLLMClient:
    """Offline deterministic fixture, not a model or training corpus."""
    def __init__(self):
        self.counter = 0

    async def generate(self, prompt: str) -> str:
        if 'Входные данные:' in prompt:
            examples = json.JSONDecoder().raw_decode(prompt.split('Входные данные:', 1)[1].lstrip())[0]
            return json.dumps([{'id': e['id'], 'keywords': [k for k in ('МГУ', 'SMTP', 'сетевой протокол') if k in e['text']]} for e in examples], ensure_ascii=False)
        count = int(re.search(r'Сгенерируй (\d+)', prompt).group(1))
        result = []
        for _ in range(count):
            self.counter += 1
            result.append({'text': f'МГУ проверяет сетевой протокол SMTP. Тестовый пример {self.counter}.'})
        return json.dumps(result, ensure_ascii=False)
