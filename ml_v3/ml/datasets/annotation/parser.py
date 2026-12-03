from ml.llm.parsing import parse_json_array


def parse_annotation_response(response: str) -> dict[str, list[str]]:
    result = {}
    for item in parse_json_array(response):
        if not isinstance(item, dict) or not isinstance(item.get('id'), str):
            raise ValueError('Missing string ID')
        key = item['id']
        keywords = item.get('keywords')
        if not isinstance(keywords, list) or not all(isinstance(k, str) and k.strip() for k in keywords):
            raise ValueError('Expected list of non-empty keywords')
        if key in result:
            raise ValueError(f'Duplicate response ID: {key}')
        result[key] = list(dict.fromkeys(k.strip() for k in keywords))
    return result
