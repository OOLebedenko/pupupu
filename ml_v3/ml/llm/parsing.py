import json
import re


def parse_json_array(response: str) -> list:
    value = response.strip()
    match = re.fullmatch(r'```(?:json)?\s*\n?(.*?)\s*```', value, re.S | re.I)
    if match:
        value = match.group(1)
    result = json.loads(value)
    if not isinstance(result, list):
        raise ValueError('Expected JSON array')
    return result
