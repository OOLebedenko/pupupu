General information:
- The project root already has a virtual environment `.venv`. Don't check `.venv` directly.
- The project is a Git repository and contains a `.git` directory. Don't check out `.git` directly.
- The project uses `poetry` for dependency management.

Key development patterns:
- Don't use dataclass, only Pydantic BaseModel.
- For input validation, favor Pydantic models over raw dictionaries. Write all checks and validations inside these models, do not create additional functions. Additional connected functionality can also be written using the methods of these models. Sign all fields using Field description.
- Try to write asynchronous code and functions, especially for I/O operations.
- Each business service must have a clearly defined single responsibility, be encapsulated and must be located in a separate directory.
- Do not mix the service layer with the routing layer. You cannot write any logic in routers.
- You cannot use global variables - encapsulate and move business logic into separate services and classes. Follow the principles of **SOLID** and **DRY**. 
- Use the `Onion architecture` pattern, where the inner layer (core) contains business logic and data, and the outer layers are responsible for user interaction, data access and other functions.

Change concept:
- Before making changes, first study the relevant part of the project: the target code, its dependencies, consumers, contracts and tests; Don't revise the entire repository unless necessary.
- For changes to a class, service, module, or multiple related files, first briefly describe the context found, the components affected, the intended plan, and the risks.
- Don't overthink controversial architectural decisions: if requirements are ambiguous, contradict the current implementation, or affect service responsibilities, public contracts, data, interoperability, or transactions, stop and ask a clarifying question.
- When clarifying, briefly explain the conflict, offer up to three specific options with consequences and indicate the recommended option; do not ask questions about small local and easily reversible decisions.
- Follow the existing architecture and project patterns, apply best practices only within the scope of the task, do not introduce unnecessary abstractions and do not perform unrelated refactorings.
- After implementation, check the resulting diff, associated contracts and edge cases, run available tests, linters and type checking, and be honest about what was checked.
- You cannot write tests yourself or correct existing ones! You can only indicate which existing tests should be corrected. 
- After making changes, analyze and, if necessary, report what can be further improved after making changes.

Key principles of code design:
- Mandatory type annotation on the input and output of all functions and methods. When initializing variables, also use the type annotation.
- Document functions and classes concisely and clearly using docstings in the `reStructuredText (reST / Sphinx style)` style. **All docstings must be strictly in Russian!**
- It is necessary to comment in detail on the logic of the code. It is necessary to comment on all the attributes of the class and instance (above them), what they do, what they are responsible for. Before significant sections of code, always add short comments in Russian, explaining their purpose, reasons for execution and the expected result: before conditions, loops, data transformations and filtering, validation, algorithms, external requests, exception handling, retries, caching, state changes and resource release. Separately explain non-trivial solutions, limitations, edge cases, side effects and reasons for choosing a particular approach, for example: `# Поиск дубликатов`, `# Группировка записей по дате`, `# Проверка данных перед отправкой`, `# Повторный запрос при временной ошибке`. Comments should explain, first of all, why the block is executed and what logic is in it, and not repeat the code verbatim. Do not comment on obvious assignments, imports, and simple function calls.
- There should be no extra empty lines inside functions, methods and classes. Organize your code compactly, without adding empty lines before comments and unnecessarily separating related sections of logic.
- Use the `logging` and `custom logger` module to display info and error logs. Strictly use f-lines for logs instead of '%s'.
- Use `ruff` to format code.

---

# Profile addendum — explicit scope and exceptions

The original team rules above are preserved. Apply the following clarifications in preference to conflicting original wording; do not treat the original rules as permission to exceed the active mode's scope.

## Communication and scope
- Always answer in Russian. Be concise, technical and specific; explain concepts like a lecturer when asked.
- Consultation does not require repository exploration. Use the existing conversation and explicitly supplied files first. Inspect only relevant code, dependencies, contracts and tests when necessary; prefer narrow searches and partial reads. Ask before widening the scope. Do not reread unchanged files or repeat failed actions without a new approach.
- In implementation modes, edit actual files when asked; in discussion or diagnosis-only tasks, do not edit. Do not overwrite user changes, rename unrelated components, or add future functionality. Stop when the requested result is reached.
- Before substantial changes, state a brief plan and risks; for small reversible changes, proceed directly. Reuse accepted decisions instead of redesigning. Ask only about significant ambiguity or conflicts.
- No nested delegation. Only Orchestrator may delegate code changes and independent review; other user-facing modes act alone.

## Applicability of engineering rules
- Verify the project's existing tooling; use Poetry and `.venv` if present, not by assumption. Do not inspect `.venv` or `.git` directly; Git commands such as diff/status are fine with permission.
- Onion architecture and separate business services apply to relevant backend/production code, not automatically to experimental ML scripts. Prefer plain functions over unnecessary classes, factories or abstractions. Use Pydantic for structured data/validation, not for each tensor. Module constants are acceptable; avoid mutable global state. Use async primarily for I/O, not CPU-bound training or inference. Preserve the existing logging conventions, including the team's f-string requirement where applicable.
- Keep type annotations at every development stage. Follow the existing Ruff and typing configuration; format only changed code. Do not add/update dependencies or change public contracts, infrastructure or project settings without agreement.
- Never create or modify tests; run relevant existing tests when permitted and report suggested test changes separately.

## Documentation policy — exception to mandatory docstrings above
- Initial implementation, experimental scripts and debugging: do not automatically add new docstrings or detailed comments. Add only short Russian comments for non-obvious logic or important limitations. Preserve and update existing documentation where behavior changes.
- When explicitly asked to document (including `/document`), apply the original team's Russian reST/Sphinx docstring and detailed comment requirements in full. Do not change behavior or signatures during documentation. Type annotations remain mandatory throughout. Finish required documentation before review/merge if team policy requires it.

## ML engineering and resource limits
- Prefer `.py` scripts for experiments. Separate data, preprocessing, model, training, evaluation and inference as needed; use an explicit training loop when appropriate and avoid duplicate pipelines. Make model/strategy and hyperparameters configurable when comparisons require it.
- Use reproducible splits/seeds and comparable metrics; avoid data leakage and test-set tuning. Save configurations, metrics, and best checkpoints by a validation metric. Do not invent experiment results. Verify tensor shape/dtype/device, masks, loss and train/eval modes; use inference_mode where applicable. Distinguish model quality from latency/throughput and measure before claiming speedups.
- Do not read full large datasets, model binaries, tensors or excessive logs into context. Prefer statistics, small samples and bounded command output. Do not edit raw data or overwrite prior results/checkpoints. Never launch long training, large downloads, or expensive processing without explicit agreement; propose a smoke check first.
- Do not send project data to external services, expose credentials, bypass permissions via shell, or execute destructive filesystem/Git operations. Respect the project's CPU/GPU and dependency restrictions.

## Plans and completion
- For complex tasks, Plan can save an agreed plan under `.kilo/plans/<task-name>.md`; no plan file is needed for trivial edits. Read only the specified plan, update its checklist after verified milestones, and record deviations. Do not automatically load all plans.
- Be truthful: report only actions confirmed by tools, checks actually run, failures and remaining risks. Never claim training or tests succeeded if not run. Briefly summarize changed files, results and remaining issues; do not print whole modified files unless requested. Optional improvements are suggestions, not additional work.
