# Keyword Pipeline — интерфейсный каркас

Проект подготовки данных для извлечения ключевых слов и терминов из русскоязычных текстов. Это **не рабочий пайплайн**: алгоритмы, I/O и интеграция с LLM намеренно оставлены в виде `NotImplementedError`.

## Установка и проверка каркаса

Python 3.12+. Из корня проекта:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
python -m scripts.prepare_dataset --help
```

`llmclient` — существующая библиотека из вашей среды. Ее источник и версия неизвестны, поэтому она не добавлена в публичные pip-зависимости автоматически. Подключите реальную библиотеку перед реализацией LLM-слоя. Импорт `from llmclient import AsyncLLMClient` предусмотрен в `ml/llm/provider.py`, адаптер использует этот тип. Конструктор, метод запроса и способ закрытия клиента не выдуманы. Загрузка `.env` не реализована: при необходимости экспортируйте переменные окружения.

## Планируемые команды (после реализации)

```bash
python -m scripts.prepare_dataset --config configs/dataset.toml
python -m scripts.generate_dataset --config configs/dataset.toml
python -m scripts.annotate_dataset --config configs/dataset.toml
python -m scripts.build_dataset --config configs/dataset.toml
```

Сейчас все четыре CLI поддерживают `--help`, но обычный запуск ожидаемо останавливается на заглушке `create_pipeline`. Пути конфигурации относительны корню проекта. `include_synthetic = false` предусмотрен для сборки только из внешних источников, без LLM.

## Поток данных

1. `GenerationService` → `TextExample` → `data/raw/synthetic/generated.jsonl`.
2. `AnnotationService` → `AnnotationSample` → `data/annotated/synthetic.jsonl`.
3. `BIOEncoder` → `DatasetSample`; внешние источники реализуют `DatasetSource`.
4. `DatasetAssemblyService` → валидация, дедупликация, `DatasetSplitter`.
5. `DatasetPipeline.build()` → `data/processed/{train,validation,test}.jsonl` и `labels.json`.

Итоговый пример (в JSONL — одна строка):

```json
{"id":"001","text":"МГУ использует сетевой протокол.","keywords":["МГУ","сетевой протокол"],"tokens":["МГУ","использует","сетевой","протокол","."],"kw_tags":[1,0,1,2,0],"metadata":{"source":"synthetic","document_id":"001","domain":"networking","language":"ru","source_split":null}}
```

Метки: `O=0`, `B-TERM=1`, `I-TERM=2`. Итоговые `keywords` восстанавливаются из BIO; оригинальные ответы LLM сохраняются в промежуточном файле. Токенизация на уровне слов не зависит от энкодера. First Subword Labeling относится к будущему обучению.

## Ответственность модулей

- `ml/domain`: схемы данных, метки, структурные протоколы.
- `ml/config.py`: типизированная TOML-конфигурация.
- `ml/llm`: адаптер, создание клиента, промпты.
- `ml/datasets/generation`, `annotation`: сервисы LLM и парсеры.
- `ml/datasets/preprocessing`: токенизация, BIO и проверка данных.
- `ml/datasets/sources`: адаптеры CoNLL и канонического JSONL.
- `ml/datasets/assembly`: объединение, дедупликация, разбиение.
- `ml/datasets/storage.py`: типизированное JSONL-хранилище.
- `ml/datasets/pipeline.py`: оркестратор и composition root.
- `scripts`: CLI без бизнес-логики.

## Что реализовать следующим

1. Уточнить API AsyncLLMClient, затем реализовать provider и adapter.
2. Реализовать шаблонизацию, парсеры и сервисы генерации/разметки.
3. Утвердить правила word-токенизации, повторных вхождений и пересечений span. При отсутствии точного термина strict-режим должен выдавать ошибку, а не создавать ложные O-метки. Проверить неоднозначные повторные вхождения.
4. Реализовать валидацию и хранилище. Для BIO использовать полуоткрытые offsets; внешние токены не перетокенизировать без переноса меток. CoNLL IOB1 при необходимости преобразовывать в BIO2 до сведения типов к TERM.
5. Реализовать источники и сборку. Частично размеченный NER не считать полным gold: `fully_annotated=false` по умолчанию, исключать такие источники из текущего 3-классового датасета до дополнительной разметки. Сохранять существующие split и группировать по `(source, document_id)`; одинаковые тексты из разных источников проверять до разбиения. Конфликт фиксированных split или разметок — ошибка, а не случайный выбор.
6. Реализовать composition root и запись результатов. Определить политику resume/overwrite и обработки ошибок; асинхронные записи централизовать в пайплайне.

Пока реализованы только контракты Pydantic, загрузка/проверка конфигурации, CLI и порядок этапов `run()`. Тесты `test_contracts.py` проверяют каркас, остальные тестовые модули — места для будущих тестов. Обучение и инференс не входят в сборку.
