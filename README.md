# HR Helper

Веб-приложение для работы с кандидатами, тестами, результатами и картами офиса.

## Запуск в Windows

Из корня репозитория в PowerShell выполните

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.\START.cmd
```

Откройте http://127.0.0.1:5781/. При первом запуске создаётся локальная база SQLite. Данные первого администратора находятся в закрытом файле `instance/admin.txt`. Не публикуйте содержимое папки `instance`.

## Проверки

Установите зависимости из `requirements-test.txt`. Для браузерного сценария нужен Microsoft Edge. Команды проверок приведены в [API.md](API.md).

Для Postman запустите `START-LAB.cmd`, импортируйте `VKR.postman_collection.json` и выполните папку HR Helper JSON E2E целиком. Этот стенд использует временную базу на порту 5782.

## Структура

- `backend/` и `routes.py` реализуют JSON API. [Описание OpenAPI](openapi.json).
- `frontend/` содержит страницы, стили и клиентскую логику.
- `gateway.py` обслуживает страницы и направляет запросы в API.
- `wsgi.py` предназначен для размещения за HTTPS. При локальном запуске используйте `start.py`.

[70 отдельных запросов Postman и сценарий найма](AutoTests/README.md). Логин системного администратора — `admin`.
