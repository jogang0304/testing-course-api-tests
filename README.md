# API-тесты сервиса доставки пиццы

Набор проверяет 12 бизнес-эндпоинтов: 6 операций `/orders` и 6 операций `/seminar/workflow/orders`. Тесты отправляют HTTP-запросы через `requests` и проверяют ответы обычными `assert` в pytest. (эндпоинты для тестов нашёл в сваггере (`http://localhost:8080/swagger-ui/index.html#/`))

Тесты проверяют цены, зоны доставки, валидацию адресов и позиций, формат JSON-ошибок, правила отмены и удаления заказов. Сквозные сценарии проверяют путь до `DELIVERED` через workflow и при чередовании workflow с `PATCH`, а также согласованность карточки заказа, списка и доски.

## Структура проекта

- [`api_client.py`](api_client.py) — HTTP-клиент для заказов и workflow.
- [`config.py`](config.py) — базовый URL и таймаут запросов.
- [`tests/data.py`](tests/data.py) — общие тестовые данные.
- [`tests/test_order_creation.py`](tests/test_order_creation.py) и [`tests/test_order_validation.py`](tests/test_order_validation.py) — создание заказа и валидация входных данных.
- [`tests/test_order_lifecycle.py`](tests/test_order_lifecycle.py) и [`tests/test_order_removal.py`](tests/test_order_removal.py) — жизненный цикл, отмена и удаление.
- [`tests/test_orders.py`](tests/test_orders.py), [`tests/test_workflow.py`](tests/test_workflow.py) и [`tests/test_workflow_e2e.py`](tests/test_workflow_e2e.py) — операции с заказами, команды, доска и сквозные сценарии workflow.

## Запуск

Если сервер ещё не запущен, из корня java-проекта можно поднять отдельный экземпляр на порту `18080` и временный PostgreSQL:

```sh
docker build -t pizza-api-tests-local .
docker network create pizza-api-tests
docker run -d --name pizza-api-tests-db --network pizza-api-tests \
  --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_USER=pizza -e POSTGRES_PASSWORD=pizza \
  -e POSTGRES_DB=pizza_api_tests postgres:16
docker run -d --name pizza-api-tests-app --network pizza-api-tests \
  -p 127.0.0.1:18080:8080 -e DB_HOST=pizza-api-tests-db \
  -e DB_NAME=pizza_api_tests pizza-api-tests-local
```

На новой бд `GET /orders` должен вернуть `[]`:

```sh
curl http://127.0.0.1:18080/orders
```

## Прогон тестов

Для генерации отчёта нужны java, node.js и npm. Из этого репозитория:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
run_id=$(date +%Y%m%d-%H%M%S)
API_BASE_URL=http://127.0.0.1:18080 python -m pytest \
  --alluredir="allure-results/$run_id"
```

Без `API_BASE_URL` используется `http://localhost:8080`. Для полного прогона используйте отдельную БД: тесты создают заказы, а проверка отклонённого заказа сравнивает набор ID до и после запроса.

## Отчёт allure

В том же терминале можно собрать отчёт, даже если pytest завершился с ошибками:

```sh
npx --yes allure-commandline@2.46.2 generate --single-file \
  --name 'Pizza Delivery API' -o "allure-report/$run_id" "allure-results/$run_id"
```

Сгенерируется файл `allure-report/$run_id/index.html`, его можно открыть в браузере

### Уборка

После прогона можно удалить созданные контейнеры и сеть. Данные временной бд исчезнут:

```sh
docker stop pizza-api-tests-app pizza-api-tests-db
docker rm pizza-api-tests-app pizza-api-tests-db
docker network rm pizza-api-tests
```

## Результат локального прогона

**120 тестов: 110 прошло, 10 упало, пропусков нет**.

| Сценарий                                                                                          | Ожидается | Сервер вернул                          |
| ------------------------------------------------------------------------------------------------- | --------- | -------------------------------------- |
| Битый JSON в `POST /orders` и `POST /seminar/workflow/orders` (2 теста)                           | `400`     | `500`                                  |
| `PATCH /orders/{id}/status` с `{"status": null}` (1 тест)                                         | `400`     | `500`                                  |
| Команды workflow в неподходящем статусе, в том числе повтор команды и команда после отмены (7 тестов) | `409` | `500`; заказ и доска не изменились |

![Отчёт allure](docs/allure-overview.png)

![Упавшие тесты](docs/allure-behaviors.png)
