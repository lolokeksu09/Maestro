# Maestro — карта репозитория

Фреймворк UI-тестирования и удалённый QA-адаптер. Карта охватывает основные точки входа ветки `main`.

## Где искать по задаче

| Задача | С чего начать |
|---|---|
| CLI и тест команд | [maestro-cli/](maestro-cli) → [CommandRunNameTest.kt](maestro-cli/src/test/kotlin/maestro/cli/CommandRunNameTest.kt) |
| Модель сценария и исполнение | [maestro-orchestra-models/](maestro-orchestra-models) → [maestro-orchestra/](maestro-orchestra) → [maestro-client/](maestro-client) |
| Драйверы платформ | [maestro-android/](maestro-android) → [maestro-ios/](maestro-ios) → [maestro-web/](maestro-web) |
| Удалённый QA-адаптер | [README.md](deploy/chatgpt-qa/README.md) → [bridge.py](deploy/chatgpt-qa/bridge.py) → [test_bridge.py](deploy/chatgpt-qa/test_bridge.py) → [native_smoke.py](deploy/chatgpt-qa/native_smoke.py) |

## Дерево ключевых файлов

- [.github/workflows/](.github/workflows)
- [CLAUDE.md](CLAUDE.md)
- [deploy/chatgpt-qa/](deploy/chatgpt-qa)
  - [bridge.py](deploy/chatgpt-qa/bridge.py)
  - [native_smoke.py](deploy/chatgpt-qa/native_smoke.py)
  - [README.md](deploy/chatgpt-qa/README.md)
  - [test_bridge.py](deploy/chatgpt-qa/test_bridge.py)
- [maestro-android/](maestro-android)
- [maestro-cli/](maestro-cli)
  - [src/test/kotlin/maestro/cli/CommandRunNameTest.kt](maestro-cli/src/test/kotlin/maestro/cli/CommandRunNameTest.kt)
- [maestro-client/](maestro-client)
- [maestro-ios/](maestro-ios)
- [maestro-orchestra/](maestro-orchestra)
- [maestro-orchestra-models/](maestro-orchestra-models)
- [maestro-web/](maestro-web)
- [README.md](README.md)

## Как продолжить работу

Чтобы посмотреть остальные отслеживаемые файлы выбранной части проекта, выполните из корня:

```sh
git ls-files -- maestro-cli
```

Структура сверена с коммитом `f351cdad4037`. Чтобы найти добавленные, перенесённые и удалённые файлы после этой ревизии:

```sh
git diff --name-status --diff-filter=ADR -M f351cdad4037 HEAD
```

При переносе указанного файла или появлении нового основного модуля обновите его маршрут в карте вместе с изменением.
