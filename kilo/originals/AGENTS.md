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
