# Keyword extraction — подготовка датасета

Реализация каркаса `keyword_pipeline_skeleton`: генерация → разметка → BIO → сборка → train/validation/test. Обучение и инференс энкодеров в этой версии отсутствуют. Python 3.12+, единственная обязательная сторонняя зависимость — Pydantic 2. Для основного backend нужна установленная у вас библиотека `llmclient` (не устанавливается автоматически: точный пакет/версия неизвестны).

## Быстрый запуск без модели

Из корня проекта в активированном окружении:

```bash
pip install -e '.[dev]'
python -m pytest -q
python -m scripts.prepare_dataset --config configs/demo.toml
```

Демонстрационный клиент имитирует ответы LLM, формируя 20 искусственных однотипных примеров. Это проверка инфраструктуры, **не обучающий корпус**. Результат: `data/demo/processed/{train,validation,test}.jsonl`, `labels.json` (16/2/2).

Повторный запуск полного пайплайна защищён от перезаписи исходных текстов. Для повторного demo можно удалить только `data/demo/` или задать в начале `configs/demo.toml` `overwrite_generated = true`. Разметка продолжает работу по уже сохранённым ID.

## Реальная LLM

В `configs/dataset.toml` измените адрес, имя модели, число примеров и остальные параметры. Текущий backend — `llmclient`.

### Вариант 1: установленный у вас AsyncLLMClient

В `ml/llm/provider.py` используется именно `from llmclient import AsyncLLMClient`. По одному имени импорта невозможно надёжно определить конструктор, метод запроса, формат ответа и закрытие клиента. Поэтому адаптер реализован, но конкретные вызовы вашего SDK вынесены в подключаемый Python-модуль. Напишите `my_llm_binding.py` в корне проекта (или другом импортируемом пакете) и укажите:

```toml
[llm]
backend = "llmclient"
binding_module = "my_llm_binding"
base_url = "http://localhost:8000/v1"
model = "your-model"
```

Три обязательных функции этого модуля:

```python
from llmclient import AsyncLLMClient
from ml.config import LLMConfig


def create_client(config: LLMConfig, client_class: type[AsyncLLMClient]) -> AsyncLLMClient:
    # Вызвать реальный конструктор client_class с нужными параметрами.
    ...


async def request(client: AsyncLLMClient, prompt: str) -> str:
    # Вызвать реальный асинхронный API; вернуть текст ответа, не объект SDK.
    ...


async def close(client: AsyncLLMClient) -> None:
    # Вызвать реальный close/aclose; если закрытие не требуется, return None.
    ...
```

Это интерфейс для интеграции, не готовый binding. API установленной библиотеки можно посмотреть локально:

```bash
python -c 'import inspect; from llmclient import AsyncLLMClient; print(inspect.signature(AsyncLLMClient)); print([x for x in dir(AsyncLLMClient) if not x.startswith("_")])'
```

При использовании binding самостоятельно передайте temperature, model, max_tokens и ключ клиенту (например, из `os.environ`). Адаптер применяет timeout, ограничение конкурентных запросов и retry для TimeoutError/ConnectionError. Специфические сетевые исключения SDK при необходимости преобразуйте в эти типы. Точный интерфейс реального SDK и реальное качество LLM не проверены.

### Вариант 2: OpenAI-совместимый локальный сервер

Если сервер предоставляет `/v1/chat/completions`, можно сразу выбрать `backend = "openai_compatible"` в `configs/dataset.toml`. Встроенный HTTP-клиент использует стандартную библиотеку (`urllib` в `asyncio.to_thread`); SDK OpenAI и `llmclient` для этого режима не нужны. `base_url` должен включать `/v1`, но не `/chat/completions`. При необходимости экспортируйте `LLM_API_KEY`. Автоматической загрузки `.env` нет. Используются только нестриминговые ответы, `choices[0].message.content`; обрезанный ответ отклоняется. Никакой автоматической отправки в публичные сервисы нет: запросы направляются только по заданному base_url.

## Команды

```bash
python -m scripts.prepare_dataset --config configs/dataset.toml
python -m scripts.generate_dataset --config configs/dataset.toml
python -m scripts.annotate_dataset --config configs/dataset.toml
python -m scripts.build_dataset --config configs/dataset.toml
```

Последняя команда не требует LLM. Генерация сохраняет каждый успешный пример, но при сбое не достраивает автоматически остаток заданного объёма. Разметка может быть продолжена без повторной обработки уже сохранённых ID. При смене промпта разметки удалите или переместите старый annotated JSONL. Параметр `overwrite_generated=true` позволяет явно перегенерировать весь исходный файл. При невалидном ответе JSON, несовпадении числа примеров/ID или ошибке BIO процесс останавливается, не скрывая дефект. Автоматический retry применён к временным сетевым ошибкам, не к содержанию ответов. Запускайте один процесс записи на набор файлов; межпроцессная блокировка не реализована.

## Структура

```text
ml/
  config.py                      # Pydantic + TOML
  domain/{models,labels,protocols}.py
  llm/
    base.py                      # AsyncLLMClientAdapter
    provider.py                  # backend и управление жизненным циклом
    demo.py                      # offline fixture
    prompts.py, parsing.py, templates/
  datasets/
    generation/{service,parser}.py
    annotation/{service,parser}.py
    preprocessing/{tokenizer,bio,validation}.py
    sources/{conll,jsonl}.py
    assembly/{service,splitter}.py
    storage.py                   # Generic JsonlStorage
    pipeline.py                  # DatasetPipeline, create_pipeline
scripts/                         # 4 команды, общая CLI
configs/                         # dataset.toml, demo.toml
data/                            # входные и выходные данные
tests/                           # unit + интеграционные тесты
```

Сервисы зависят от протокола `LLMClient.generate(prompt)`; composition root — `create_pipeline`. Сервисы асинхронны, базовая реализация обрабатывает батчи последовательно; concurrency ограничивает одновременные обращения к адаптеру, но не распараллеливает сами батчи. Это сознательно простой baseline.

## Формат данных

`data/raw/synthetic/generated.jsonl`: `TextExample` (`id`, `text`, `metadata`). `data/annotated/synthetic.jsonl`: `AnnotationSample` (+ `keywords` от LLM). `data/processed/*.jsonl`: `DatasetSample` (+ `tokens`, `kw_tags`, восстановленные из BIO `keywords`). Каждый JSON-объект занимает одну строку.

```json
{"id":"001","text":"МГУ использует сетевой протокол.","keywords":["МГУ","сетевой протокол"],"tokens":["МГУ","использует","сетевой","протокол","."],"kw_tags":[1,0,1,2,0],"metadata":{"source":"synthetic","document_id":"001","language":"ru"}}
```

`O=0`, `B-TERM=1`, `I-TERM=2`. Токенизация независима от Transformer: слова и знаки препинания отдельно (включая дефис, точку и слеш), offsets используются внутри BIO. Все точные вхождения ключевой фразы размечаются с учётом границ слов; без изменения регистра или лемматизации. При пересечении предпочтение более длинной фразе, при равенстве — более ранней. Strict=true отклоняет отсутствующие/невыровненные ключи, strict=false пропускает их с предупреждением. Исходные ответы остаются в annotated. Финальный список keywords уникален в порядке первого появления. Одноимённые вхождения разного значения и вложенные термины простая BIO-схема различать не умеет. First Subword Labeling будет на этапе обучения, не здесь.

## Импорт готовых датасетов

Для внешнего корпуса удалите строку `sources = []` и добавьте в `configs/dataset.toml`, например:

```toml
[[sources]]
name = "external_terms"
format = "conll"
path = "data/raw/external/terms.conll"
fully_annotated = true
# source_split = "train" # для уже заданной выборки
# token_column = 0
# label_column = -1
[sources.label_mapping]
"B-KEY" = "B-TERM"
"I-KEY" = "I-TERM"
"O" = "O"
```

`fully_annotated=true` означает, что вы подтвердили полноту разметки **именно для нашей задачи**, а не просто NER. Частичная NER-разметка отвергается. Для импорта только готовых данных поставьте `include_synthetic=false` и запустите build_dataset. `format="jsonl"` читает уже унифицированные `DatasetSample`. CoNLL: пустые строки отделяют последовательности, `-DOCSTART-` объединяет их по документу, без маркеров каждую последовательность считаем отдельным документом. IOB1 преобразуется в BIO2; неизвестные метки отклоняются. Оригинальные пробелы из CoNLL без исходного текста недоступны, текст восстанавливается через `' '.join(tokens)` с сохранением границ токенов. Нормализация внешних токенов под regex не выполняется. Пути разрешаются относительно текущей рабочей директории.

## Разбиение и ограничения

Разбиение воспроизводимо при одинаковых данных/ID и seed; исходные fixed splits сохраняются. Одинаковые нормализованные тексты удаляются, конфликтующие разметки/выборки вызывают ошибку. Группы документов, связанные дубликатами, объединяются для разбиения (`metadata.split_group`). При отсутствии реальных document_id из источника гарантия отсутствия утечки между фрагментами одного документа невозможна. Балансировка приблизительная по числу примеров; доменная стратификация и поиск близких дубликатов пока не реализованы. При маленьком корпусе или больших группах часть выборок может быть пустой. Все записи при сборке держатся в памяти, поэтому для очень больших корпусов понадобится другой подход. Проверки качества синтетической разметки и ручная валидация необходимы до обучения.
