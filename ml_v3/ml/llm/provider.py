from __future__ import annotations
import asyncio
import importlib
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from ml.config import LLMConfig
from ml.domain.protocols import LLMClient
from ml.llm.base import AsyncLLMClientAdapter
if TYPE_CHECKING:
    from llmclient import AsyncLLMClient


def _binding(config: LLMConfig):
    if not config.binding_module:
        raise RuntimeError('Set llm.binding_module to a module implementing create_client(config, client_class) and async request(client, prompt). See README.')
    return importlib.import_module(config.binding_module)


def create_native_client(config: LLMConfig) -> AsyncLLMClient:
    from llmclient import AsyncLLMClient
    return _binding(config).create_client(config, AsyncLLMClient)


class OpenAICompatibleClient:
    def __init__(self, config: LLMConfig):
        self.config = config
        self.semaphore = asyncio.Semaphore(config.concurrency)

    def _request(self, prompt: str) -> str:
        cfg = self.config
        headers = {'Content-Type': 'application/json'}
        if key := os.getenv('LLM_API_KEY'):
            headers['Authorization'] = f'Bearer {key}'
        data = json.dumps({'model': cfg.model, 'messages': [{'role': 'user', 'content': prompt}],
            'temperature': cfg.temperature, 'max_tokens': cfg.max_tokens}).encode()
        request = Request(cfg.base_url.rstrip('/') + '/chat/completions', data=data, headers=headers)
        try:
            with urlopen(request, timeout=cfg.timeout) as response:
                result = json.load(response)
        except HTTPError as exc:
            if exc.code in (408, 429, 500, 502, 503, 504):
                raise ConnectionError(f'HTTP {exc.code}') from exc
            raise
        except URLError as exc:
            raise ConnectionError(str(exc.reason)) from exc
        choice = result['choices'][0]
        if choice.get('finish_reason') == 'length':
            raise ValueError('LLM response truncated; increase max_tokens or reduce batch_size')
        content = choice['message']['content']
        if not isinstance(content, str) or not content.strip():
            raise ValueError('LLM response has no content')
        return content

    async def generate(self, prompt: str) -> str:
        for attempt in range(self.config.retries+1):
            try:
                async with self.semaphore:
                    return await asyncio.to_thread(self._request, prompt)
            except (ConnectionError, TimeoutError):
                if attempt == self.config.retries:
                    raise
                await asyncio.sleep(min(2**attempt, 10))
        raise RuntimeError('Unreachable')


@asynccontextmanager
async def create_llm_client(config: LLMConfig) -> AsyncIterator[LLMClient]:
    if config.backend == 'demo':
        from ml.llm.demo import DemoLLMClient
        yield DemoLLMClient()
    elif config.backend == 'openai_compatible':
        yield OpenAICompatibleClient(config)
    else:
        binding = _binding(config)
        native = create_native_client(config)
        async def request_completion(client, prompt):
            return await asyncio.wait_for(binding.request(client, prompt), config.timeout)
        try:
            yield AsyncLLMClientAdapter(native, request_completion, config.concurrency, config.retries)
        finally:
            # The binding owns exact library lifecycle (close, aclose, etc.).
            await binding.close(native)
