# HR Helper · API v1

Базовый адрес — http://127.0.0.1:5781/api/v1. Таблица составлена из реестра серверных маршрутов.
Старые обработчики удалены. GET страниц обслуживает статический клиент. После входа он проверяет сеанс через GET /auth/me.

## Как проверить вход

1. Откройте http://127.0.0.1:5781/ и вкладку Network в инструментах разработчика. Включите Preserve log и фильтр Fetch/XHR.
2. Выполните вход. Первый запрос — POST /api/v1/auth/login. В JSON передаются email и password. Сервер возвращает объект user, success и request_id. Храните cookie session между запросами одного пользователя. Для разных ролей используйте отдельные контексты.
3. Кабинет администратора вызывает GET /api/v1/dashboard. HR начинает с GET /api/v1/candidates, кандидат с GET /api/v1/candidate/assignments.
4. Выберите разделы «Мои кандидаты», «Тесты» и «Результаты». Адрес страницы меняется через #, элемент sidebar сохраняется. Для перехода по ссылке на редактор открывается отдельная страница.
5. POST /api/v1/auth/logout с телом {} завершает сеанс. GET /api/v1/auth/me затем вернёт 401.

## Формат

Обычный запрос возвращает JSON. Атрибут success указывает на успех, request_id совпадает с X-Request-ID. Дополнительные поля находятся на верхнем уровне. Списки без имени помещаются в items. Все ответы API возвращаются в JSON. Вложения передаются в file с полями name, mime и base64. Для просмотра отчёта используется report.document_base64.

Пример ошибки входа

    {"success":false,"error":"Неверный email или пароль","code":"UNAUTHORIZED","request_id":"..."}

Проверяйте статус и code. 400 означает ошибку параметров, 401 — отсутствие действующего сеанса или неверный пароль, 403 — ограничение прав, 404 — отсутствие ресурса, 405 — неверный метод, 409 — конфликт или повторную отправку, 413 — превышение размера файла, 415 — неподходящий тип данных, 422 — ошибку регистрации, 500 — внутреннюю ошибку.

## Адреса и права

public — вход не требуется. user — любая вошедшая роль. Для своих записей сервер дополнительно проверяет владельца. Идентификаторы User, HR и Candidate различаются. Для назначения теста нужен candidates[].id из GET /candidates. Для сравнения анкет используются идентификаторы User.

| Было | Стало | Успех | Роли |
|---|---|---|---|
| /health | `GET /api/v1/health` | 200 | public |
| POST /login | `POST /api/v1/auth/login` | 200 | public |
| GET /logout | `POST /api/v1/auth/logout` | 200 | user |
| POST /register | `POST /api/v1/auth/register` | 201 | public |
| сессия | `GET /api/v1/auth/me` | 200 | user |
| /admin | `GET /api/v1/dashboard` | 200 | admin |
| /admin → пользователи | `GET /api/v1/admin/users` | 200 | admin |
| /admin → HR и кандидаты | `GET /api/v1/admin/teams` | 200 | admin |
| /admin → тесты и резюме | `GET /api/v1/admin/assessments` | 200 | admin |
| /admin/get_all_data | `GET /api/v1/admin/export` | 200 | admin |
| POST /admin/check_password | `GET /api/v1/admin/users/{user_id}/password` | 200 | admin |
| POST /admin/change_password | `PUT /api/v1/admin/users/{user_id}/password` | 200 | admin |
| POST /admin/delete_user/{user_id} | `DELETE /api/v1/admin/users/{user_id}` | 200 | admin |
| /admin/search_hr?term= | `GET /api/v1/admin/recruiters` | 200 | admin |
| POST /admin/reassign_candidate | `PATCH /api/v1/admin/candidates/{candidate_id}/recruiter` | 200 | admin |
| /hr#candidates | `GET /api/v1/candidates` | 200 | hr admin |
| /hr#resumes | `GET /api/v1/candidates/resumes` | 200 | hr admin |
| /api/hr_candidates | `GET /api/v1/candidates/options` | 200 | hr |
| /hire_candidate/{user_id} | `POST /api/v1/candidates/{candidate_id}/hire` | 200 | hr |
| /reject_candidate/{user_id} | `POST /api/v1/candidates/{candidate_id}/reject` | 200 | hr |
| /download_resume и /download_candidate_resume | `GET /api/v1/candidates/{candidate_id}/resume` | 200 | candidate hr admin |
| /candidates/{id}/upload_resume | `PUT /api/v1/candidates/{candidate_id}/resume` | 200 | candidate |
| /hr/compare_candidates_data | `GET /api/v1/comparisons` | 200 | hr |
| POST /hr/compare_candidates | `POST /api/v1/comparisons` | 200 | hr |
| /get_employees | `GET /api/v1/employees` | 200 | hr |
| /employee | `GET /api/v1/employee/profile` | 200 | employee |
| /candidate#resume | `GET /api/v1/candidate/profile` | 200 | candidate |
| /candidate#contacts | `GET /api/v1/candidate/recruiter` | 200 | candidate |
| /candidate#tests | `GET /api/v1/candidate/assignments` | 200 | candidate |
| /hr#tests | `GET /api/v1/tests` | 200 | hr admin |
| POST /create_test | `POST /api/v1/tests/drafts` | 201 | hr admin |
| GET /edit_test?test_id= | `GET /api/v1/tests/{test_id}` | 200 | hr admin |
| POST /edit_test | `PUT /api/v1/tests/{test_id}` | 200 | hr admin |
| /hr/delete_test/{id} | `DELETE /api/v1/tests/{test_id}` | 200 | hr admin |
| /assign_test | `POST /api/v1/assignments` | 201 | hr admin |
| GET /take_test/{id} | `GET /api/v1/assignments/{assignment_id}` | 200 | candidate |
| POST /take_test/{id} | `POST /api/v1/assignments/{assignment_id}/answers` | 201 | candidate |
| /hr#results | `GET /api/v1/results` | 200 | hr admin |
| /test_result и /hr/test_results | `GET /api/v1/results/{result_id}` | 200 | candidate hr admin |
| POST /hr/test_results и /hr/edit_test_result | `PATCH /api/v1/results/{result_id}` | 200 | hr admin |
| /maps и /get_maps | `GET /api/v1/maps` | 200 | user |
| POST /create_map | `POST /api/v1/maps` | 201 | hr admin |
| /upload_map | `POST /api/v1/maps/uploads` | 201 | hr admin |
| /view_map и /edit_map | `GET /api/v1/maps/{map_id}` | 200 | user |
| /update_map/{id} | `PUT /api/v1/maps/{map_id}` | 200 | hr admin |
| /delete_map/{id} | `DELETE /api/v1/maps/{map_id}` | 200 | hr |
| GET /map_access/{id} | `GET /api/v1/maps/{map_id}/access` | 200 | hr |
| /get_map_access/{id} | `GET /api/v1/maps/{map_id}/members` | 200 | hr |
| POST /map_access/{id} | `PUT /api/v1/maps/{map_id}/access` | 200 | hr |
| /hr#reports | `GET /api/v1/reports` | 200 | hr |
| /api/save_report | `POST /api/v1/reports` | 201 | hr |
| /upload_report | `POST /api/v1/reports/uploads` | 201 | hr |
| /reports/{id} | `GET /api/v1/reports/{report_id}` | 200 | hr |
| /delete_report/{id} | `DELETE /api/v1/reports/{report_id}` | 200 | hr |
| /reports/{id}/download | `GET /api/v1/reports/{report_id}/file` | 200 | hr |
| /reports/{id}/export/{format} | `GET /api/v1/reports/{report_id}/export/{format}` | 200 | hr |
| /hr/get_note | `GET /api/v1/notes/current` | 200 | hr |
| /hr/save_note | `PUT /api/v1/notes/current` | 200 | hr |
| /hr/delete_note | `DELETE /api/v1/notes/current` | 200 | hr |
| GET /hr/notes | `GET /api/v1/notes` | 200 | hr |
| POST /hr/notes | `POST /api/v1/notes` | 201 | hr |
| PUT /hr/notes/{id} | `PUT /api/v1/notes/{note_id}` | 200 | hr |
| DELETE /hr/notes/{id} | `DELETE /api/v1/notes/{note_id}` | 200 | hr |
| GET /hr/compare_candidates | `GET /api/v1/comparisons/options` | 200 | hr |

## Пример сценария оценки

1. HR создаёт черновик через POST /tests/drafts с num_questions. Затем PUT /tests/{test_id} сохраняет название и questions. При изменении уже назначенного теста используйте новый test_id из ответа. Старые ответы сохраняются.
2. POST /assignments принимает test_id и candidate_id и возвращает assignment_id. Повторное незавершённое назначение возвращает 409.
3. Кандидат открывает GET /assignments/{assignment_id}. Ответ не содержит ключей правильных ответов. POST /assignments/{assignment_id}/answers принимает объект с ID вопросов в виде строковых ключей. Для single значение строковое, для multiple — массив строк, для text — текст.
4. Проверяющий получает GET /results/{result_id} и отправляет PATCH по тому же адресу. Передавайте ID вопросов и целочисленные баллы. Неуказанные баллы сохраняются.

## Автотесты

В каталоге HR_helper-main запускайте каждый файл отдельным процессом. Проверки используют изолированную SQLite. check_browser.py требует Edge и Python-пакет Playwright из requirements-test.txt.

    .venv\Scripts\python.exe check_contract.py
    .venv\Scripts\python.exe check_api.py
    .venv\Scripts\python.exe smoke.py
    .venv\Scripts\python.exe check_browser.py

Селекторы data-testid — login-email, login-password, login-submit, sidebar, nav-candidates, nav-tests, nav-results, section, detail, api-error, logout. Для окончания загрузки ожидайте у section атрибуты data-ready с именем раздела и aria-busy со значением false. Для запросов проверяйте метод и путь вместе.

OpenAPI содержит пути, параметры, примеры тел и общие поля ответов. Подробные поля каждого успешного ответа проверяйте по check_contract.py и фактическому JSON. Секреты и пароли в файлы спецификации не включены.

## Разделение приложения

- В frontend находятся страницы, стили и скрипты. static/script/render.js строит элементы интерфейса, api.js управляет сессией, загрузками и ошибками.
- routes.py собирает API Flask. backend/api.py регистрирует операции, backend/sections.py формирует данные. gateway.py направляет запросы клиента и API в отдельные приложения на одном порту.
- Для локальных проверок запустите START-LAB.cmd и в Postman выберите Run folder для HR Helper JSON E2E. Включите cookies и выполнение по порядку, без окружения. lab.py использует временную базу на 127.0.0.1:5782. После остановки стенда данные не используются повторно.
- Нагрузочная проверка с установленным Locust — python -m locust --headless -u 1 -r 1 -t 5s -H http://127.0.0.1:5782

## Аудит и безопасность

Откройте /admin#audit. Все операции ниже доступны только администратору и используют префикс /api/v1/admin/audit/.

| Метод и путь | Назначение |
|---|---|
| GET accounts | Регистрация, последний успешный вход, роль и блокировка |
| PATCH accounts/{user_id} | Тело `{"blocked":true}` закрывает все сеансы. false снимает блокировку, требуется новый вход. Блокировать администратора нельзя. |
| GET sessions | Активные сеансы, адрес подключения, браузер и ОС |
| DELETE sessions/{session_id} | Отозвать выбранный сеанс. Для текущего используйте выход. |
| GET events | По 50 записей, page начинается с 1. Фильтры kind=login, kind=errors, user_id. Для персонального фильтра используется текущий email. |
| GET stats | Число запросов и ответов с HTTP 400 и выше, среднее время обработки в миллисекундах за 24 часа |

GET /api/v1/dashboard?counts=1 загружает только счётчики. GET /api/v1/admin/users принимает role=candidate, hr или employee. Только выборка кандидатов включает массив results.

При запуске через start.py или wsgi.py создаются три дополнительные таблицы. Для существующих учётных записей неизвестные даты пусты. Старые сеансы требуют повторного входа. Ограничения сеанса составляют 12 часов без активности и 7 суток с момента входа. Отзыв проверяется при следующем запросе. Смена пароля завершает все сеансы пользователя.

Журнал показывает 90 дней, старые записи очищаются периодически при запросах. Время хранится в UTC. Браузер и система определяются по User-Agent, адрес берётся из remote_addr и за прокси может принадлежать прокси. Записываются известный email, метод, шаблон маршрута, числовые идентификаторы, код ответа, время выполнения и идентификатор запроса. Для неизвестных адресов входа пользователь не определён. Тела запросов, пароли и cookie не сохраняются в журнале. Аудит охватывает API приложения, включая чтение и ошибки, и не отслеживает загрузку статических файлов.

Для входа системного администратора в поле email укажите `admin`. Это дополнительный логин существующей записи ADMIN_EMAIL. Пароль проверяется по хешу в базе и сохраняется между перезапусками.
