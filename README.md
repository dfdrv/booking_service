# Booking Service

Сервис бронирования переговорных комнат в коворкинге. 
Приложение написано на
FastAPI, использует SQLAlchemy ORM, PostgreSQL, JWT-аутентификацию и Alembic
для миграций схемы.

## Возможности

- регистрация и вход пользователей
- JWT-аутентификация через `Authorization: Bearer <token>`
- роли пользователей: `employee` и `admin`
- просмотр комнат и временных слотов
- создание, отмена и просмотр своих бронирований
- проверка доступности слотов на выбранную дату
- администрирование комнат и слотов
- защита от двойного активного бронирования на уровне БД

Публичная регистрация создаёт только обычного сотрудника. Администратор
создаётся через dev seed или через переменные окружения `INITIAL_ADMIN_USERNAME`
и `INITIAL_ADMIN_PASSWORD`.

## Стек

- Python 3.11
- FastAPI
- SQLAlchemy 2.x
- Alembic
- PostgreSQL
- Poetry
- Docker Compose
- Pytest

## Быстрый запуск через Docker Compose

```powershell
docker compose up --build
```

Compose поднимает PostgreSQL, применяет миграции Alembic и запускает API на
`http://localhost:8000`.

В dev-режиме включены демо-данные:

- администратор: `admin` / `admin123`
- сотрудник: `employee` / `emp123`
- две переговорные комнаты с готовыми временными слотами

Swagger UI доступен по адресу:

```text
http://localhost:8000/docs
```

Проверка состояния:

```powershell
curl.exe http://localhost:8000/health
```

Ожидаемый ответ:

```json
{"status":"ok"}
```

## Запуск через docker run

Соберите image приложения:

```powershell
docker build -t booking-service .
```

Создайте Docker-сеть и запустите PostgreSQL:

```powershell
docker network create booking-net

docker run -d --name booking-db --network booking-net `
  -e POSTGRES_USER=postgres `
  -e POSTGRES_PASSWORD=postgres `
  -e POSTGRES_DB=booking_db `
  -p 5432:5432 `
  postgres:16-alpine
```

Запустите приложение:

```powershell
docker run --rm --name booking-app --network booking-net `
  -p 8000:8000 `
  -e DATABASE_URL=postgresql://postgres:postgres@booking-db:5432/booking_db `
  -e SECRET_KEY=local-dev-secret-key-change-before-production `
  -e ALGORITHM=HS256 `
  -e ACCESS_TOKEN_EXPIRE_MINUTES=30 `
  -e ENVIRONMENT=development `
  -e AUTO_CREATE_TABLES=false `
  -e SEED_DEMO_DATA=true `
  booking-service
```

Контейнер приложения перед стартом ждёт готовности БД, применяет миграции Alembic
и затем запускает FastAPI на `http://localhost:8000`.

## Локальный запуск без контейнера приложения

Установите зависимости:

```powershell
poetry install
```

Поднимите только PostgreSQL:

```powershell
docker compose up -d db
```

Создайте `.env` на основе `.env.example`. Если приложение запускается с хоста,
используйте `localhost`:

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/booking_db
SECRET_KEY=local-dev-secret-key-change-before-production
ACCESS_TOKEN_EXPIRE_MINUTES=30
ALGORITHM=HS256
ENVIRONMENT=development
AUTO_CREATE_TABLES=false
SEED_DEMO_DATA=true
```

Примените миграции:

```powershell
poetry run alembic upgrade head
```

Запустите приложение:

```powershell
poetry run uvicorn app.main:app --reload
```

## Продакшн настройки

В продакшене приложение не должно создавать таблицы и демо-пользователей на
старте. Для изменения схемы используйте миграции:

```powershell
poetry run alembic upgrade head
```

Минимальный набор production-переменных:

```env
DATABASE_URL=postgresql://user:password@host:5432/booking_db
SECRET_KEY=<случайная строка минимум 32 символа>
ACCESS_TOKEN_EXPIRE_MINUTES=30
ALGORITHM=HS256
ENVIRONMENT=production
AUTO_CREATE_TABLES=false
SEED_DEMO_DATA=false
```

Опционально можно создать первого администратора при старте приложения:

```env
INITIAL_ADMIN_USERNAME=admin@example.com
INITIAL_ADMIN_PASSWORD=<надёжный пароль минимум 12 символов>
```

Если в production включить `AUTO_CREATE_TABLES`, `SEED_DEMO_DATA` или оставить
короткий/демонстрационный `SECRET_KEY`,то приложение завершит старт с ошибкой.

## Примеры работы API


### Получить токен администратора

```powershell
$adminToken = (
  curl.exe -s -X POST "http://localhost:8000/api/v1/auth/login" `
    -H "Content-Type: application/x-www-form-urlencoded" `
    -d "username=admin&password=admin123" | ConvertFrom-Json
).access_token
```

### Зарегистрировать сотрудника

```powershell
curl.exe -X POST "http://localhost:8000/api/v1/auth/register" `
  -H "Content-Type: application/json" `
  -d "{\"username\":\"ivan\",\"password\":\"secret123\"}"
```

Ответ:

```json
{
  "id": 3,
  "username": "ivan",
  "role": "employee"
}
```

### Получить токен сотрудника

```powershell
$employeeToken = (
  curl.exe -s -X POST "http://localhost:8000/api/v1/auth/login" `
    -H "Content-Type: application/x-www-form-urlencoded" `
    -d "username=ivan&password=secret123" | ConvertFrom-Json
).access_token
```

### Посмотреть комнаты

```powershell
curl.exe "http://localhost:8000/api/v1/rooms" `
  -H "Authorization: Bearer $employeeToken"
```

Пример ответа:

```json
[
  {
    "id": 1,
    "name": "Переговорная А",
    "description": "Комната на 6 человек",
    "slots": [
      {"id": 1, "start_time": "09:00:00", "end_time": "11:00:00"}
    ]
  }
]
```

### Проверить доступность всех комнат

```powershell
$date = (Get-Date).AddDays(7).ToString("yyyy-MM-dd")

curl.exe "http://localhost:8000/api/v1/rooms/availability?date=$date" `
  -H "Authorization: Bearer $employeeToken"
```

Ответ содержит все комнаты, их слоты и признак доступности каждого слота:

```json
[
  {
    "room_id": 1,
    "room_name": "Переговорная А",
    "room_description": "Комната на 6 человек",
    "slots": [
      {
        "slot": {"id": 1, "start_time": "09:00:00", "end_time": "11:00:00"},
        "is_available": true
      }
    ]
  }
]
```

Если нужна доступность конкретной комнаты:

```powershell
curl.exe "http://localhost:8000/api/v1/bookings/availability?room_id=1&date=$date" `
  -H "Authorization: Bearer $employeeToken"
```

### Создать бронирование

```powershell
$bookingBody = @{ room_id = 1; slot_id = 1; date = $date } | ConvertTo-Json

curl.exe -X POST "http://localhost:8000/api/v1/bookings" `
  -H "Authorization: Bearer $employeeToken" `
  -H "Content-Type: application/json" `
  -d $bookingBody
```

Пример ответа:

```json
{
  "id": 1,
  "room_id": 1,
  "slot_id": 1,
  "date": "2026-07-06",
  "status": "active",
  "user_id": 3,
  "slot": {"id": 1, "start_time": "09:00:00", "end_time": "11:00:00"}
}
```

Повторная активная бронь того же слота на ту же дату вернёт `409 Conflict`.

### Посмотреть свои бронирования

```powershell
curl.exe "http://localhost:8000/api/v1/bookings/my" `
  -H "Authorization: Bearer $employeeToken"
```

### Отменить бронирование

```powershell
curl.exe -X DELETE "http://localhost:8000/api/v1/bookings/1" `
  -H "Authorization: Bearer $employeeToken"
```

После отмены слот снова считается доступным, и его можно забронировать заново.

### Создать комнату от имени администратора

```powershell
$roomBody = @{
  name = "Переговорная В"
  description = "Комната на 8 человек"
  slots = @(
    @{ start_time = "10:00:00"; end_time = "12:00:00" },
    @{ start_time = "13:00:00"; end_time = "15:00:00" }
  )
} | ConvertTo-Json -Depth 4

curl.exe -X POST "http://localhost:8000/api/v1/rooms" `
  -H "Authorization: Bearer $adminToken" `
  -H "Content-Type: application/json" `
  -d $roomBody
```

## Важные правила

- Один слот не может иметь две активные брони на одну дату
- Отменённая бронь сохраняется в истории, но больше не блокирует слот
- Комнату или слот с историей бронирований нельзя удалить, чтобы не потерять
  аудит и не сломать ссылки в существующих бронях
- Название комнаты должно быть уникальным и проверяется при создании и
  обновлении
- Слот можно забронировать только вместе с комнатой, которой он принадлежит

## Тесты

```powershell
poetry run pytest
```

