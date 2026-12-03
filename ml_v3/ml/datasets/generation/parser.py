from ml.llm.parsing import parse_json_array


def parse_generation_response(response: str) -> list[str]:
    result = []
    for item in parse_json_array(response):
        if not isinstance(item, dict) or not isinstance(item.get('text'), str) or not item['text'].strip():
            raise ValueError('Expected non-empty text in each item')
        result.append(item['text'].strip())
    return result
