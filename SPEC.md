# Auth Service – техническое задание

Документ описывает требования к микросервису аутентификации и базовой авторизации на FastAPI + SQLAlchemy. Формат предназначен для передачи напарнику или публикации в репозитории.

## 1. Назначение
- Регистрация пользователей.
- Логин по email + password.
- Выдача JWT access token + refresh token.
- Обновление access-токена по refresh-токену.
- Получение информации о текущем пользователе (`/me`).
- Опционально: роли `USER` / `ADMIN`.

## 2. Технологический стек
- Python 3.11+
- FastAPI
- SQLAlchemy 2.x (Declarative)
- Alembic
- PostgreSQL 14+
- JWT (PyJWT или аналог)
- Хеширование паролей: passlib[bcrypt] или argon2
- Тесты: pytest + httpx/TestClient

## 3. Архитектура и структура каталогов
Рекомендуемая структура (можно варьировать при сохранении слоёв):
```
app/
  main.py              # точка входа FastAPI
  config.py            # загрузка настроек из env
  db.py                # создание engine и sessionmaker
  models/
    user.py
    token.py
  schemas/             # Pydantic-схемы (request/response)
    auth.py
    user.py
  api/
    v1/
      auth.py          # /auth/* эндпоинты
      users.py         # /users/* (опционально)
  services/
    auth_service.py    # бизнес-логика регистрации/логина
    token_service.py   # генерация/валидация токенов
  security/
    password.py        # хеширование/проверка паролей
    jwt.py             # работа с jwt
  middleware/
    auth_middleware.py # зависимости для current_user
  alembic/             # миграции
tests/
  unit/
  integration/
```

## 4. Модель данных
### 4.1 Таблица `users`
- `id` UUID (PK)
- `email` varchar, уникальный, индекс
- `password_hash` varchar
- `is_active` bool, default `true`
- `is_email_verified` bool, default `false` (можно не использовать)
- `role` varchar, default `"USER"`
- `created_at` timestamptz
- `updated_at` timestamptz

### 4.2 Таблица `refresh_tokens`
- `id` UUID (PK)
- `user_id` UUID FK → `users.id`
- `token` varchar (UUID4/secure random)
- `user_agent` varchar (опционально)
- `ip` varchar (опционально)
- `expires_at` timestamptz
- `created_at` timestamptz
- `revoked` bool, default `false`

### 4.3 Индексы и ограничения
- Уникальный индекс по `users.email`.
- Индекс по `refresh_tokens.user_id`, `refresh_tokens.token`, `refresh_tokens.expires_at`.
- Внешний ключ `refresh_tokens.user_id` с каскадным удалением/сет-нулл на ваше усмотрение (обычно `ON DELETE CASCADE`).

## 5. Токены
### 5.1 Access token (JWT)
- Алгоритм: HS256.
- Ключ: `JWT_SECRET` из env.
- TTL: 10–15 минут (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- Payload:
```json
{
  "sub": "user-uuid",
  "email": "user@example.com",
  "role": "USER",
  "iat": 1712345678,
  "exp": 1712349278
}
```

### 5.2 Refresh token
- Непрозрачная строка (UUID4 / 256-bit random).
- Хранится в таблице `refresh_tokens` (для простоты можно не хэшировать).
- TTL: 7–30 дней (`REFRESH_TOKEN_EXPIRE_DAYS`).
- При обновлении access-токена старый refresh помечается `revoked = true` или удаляется.

## 6. API-спецификация
Базовый префикс: `/api/v1`.

### 6.1 POST `/api/v1/auth/register`
- Назначение: регистрация пользователя.
- Request JSON:
```json
{ "email": "user@example.com", "password": "StrongPass123", "role": "USER" }
```
- Response 201:
```json
{
  "user": {
    "id": "uuid",
    "email": "user@example.com",
    "role": "USER",
    "is_active": true,
    "is_email_verified": false,
    "created_at": "2025-12-05T12:34:56Z"
  },
  "access_token": "<jwt>",
  "refresh_token": "<refresh-token>",
  "token_type": "bearer"
}
```
- Ошибки: `400` (невалидные данные), `409` (email уже существует).

### 6.2 POST `/api/v1/auth/login`
- Назначение: логин по email + password.
- Request JSON:
```json
{ "email": "user@example.com", "password": "StrongPass123" }
```
- Response 200:
```json
{ "access_token": "<jwt>", "refresh_token": "<refresh-token>", "token_type": "bearer" }
```
- Ошибки: `401` (неверный email/пароль), `403` (пользователь заблокирован).

### 6.3 POST `/api/v1/auth/refresh`
- Назначение: получить новый access по refresh.
- Request JSON:
```json
{ "refresh_token": "<refresh-token>" }
```
- Response 200:
```json
{ "access_token": "<new-jwt>", "refresh_token": "<new-refresh-token>", "token_type": "bearer" }
```
- Поведение: старый refresh помечается `revoked=true` или удаляется.
- Ошибки: `401` (недействительный/просроченный/отозванный refresh).

### 6.4 POST `/api/v1/auth/logout`
- Назначение: инвалидировать refresh-токен.
- Вариант A (только текущая сессия):
```json
{ "refresh_token": "<refresh-token>" }
```
- Response 200: `{ "detail": "Logged out" }`
- Поведение: токен помечается `revoked=true` или удаляется.
- Вариант B: дополнительный `/logout_all` для отзыва всех refresh-токенов пользователя.

### 6.5 GET `/api/v1/auth/me`
- Назначение: получить текущего пользователя.
- Требуется `Authorization: Bearer <access_token>`.
- Response 200:
```json
{
  "id": "uuid",
  "email": "user@example.com",
  "role": "USER",
  "is_active": true,
  "is_email_verified": false,
  "created_at": "2025-12-05T12:34:56Z"
}
```
- Ошибки: `401` (нет токена или невалиден).

### 6.6 (опционально) GET `/api/v1/auth/introspect`
- Назначение: проверка токена другими сервисами.
- Request:
```json
{ "token": "<access-or-refresh>" }
```
- Response 200:
```json
{ "active": true, "sub": "user-uuid", "email": "user@example.com", "role": "USER", "exp": 1712349278 }
```

### 6.7 Общие правила ошибок
- Ответы в формате JSON:
```json
{ "detail": "message" }
```
- Валидационные ошибки стандартные для FastAPI/Pydantic.

## 7. Безопасность
- Пароли: хеширование bcrypt/argon2; сравнение через `verify`.
- JWT: секрет из `JWT_SECRET`; обязательный `exp`; проверять алгоритм и подпись.
- Брутфорс: минимум задержка/счётчик попыток на IP/логин (in-memory или простая защита).
- CORS: разрешённые origins из конфигурации.
- Логи: не логировать пароли и полные токены; можно логировать `user_id`/`email`.
- Refresh-токены: при logout/refresh помечать `revoked` или удалять; учитывать срок годности.

## 8. Конфигурация
Все настройки через переменные окружения (поддержка `.env` локально):
- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`
- `JWT_SECRET`
- `ACCESS_TOKEN_EXPIRE_MINUTES` (default 15)
- `REFRESH_TOKEN_EXPIRE_DAYS` (default 7)
- `APP_PORT` (default 8000)
- `APP_ENV` (`dev`/`prod`)
- `CORS_ORIGINS` (список через запятую, опционально)

## 9. Инициализация БД и миграции
- Alembic конфиг в `app/alembic`.
- Стартовая миграция создаёт таблицы `users` и `refresh_tokens`.
- В миграции закладывать индексы/уникальные ограничения.

## 10. Docker и запуск
### 10.1 Dockerfile
- Собирает приложение с зависимостями.
- Запуск: `uvicorn app.main:app --host 0.0.0.0 --port $APP_PORT`.

### 10.2 docker-compose
Минимальная связка для локальной разработки:
```yaml
services:
  auth-service:
    build: ./auth-service
    env_file:
      - ./auth-service/.env
    depends_on:
      - auth-postgres
    ports:
      - "8080:8000"

  auth-postgres:
    image: postgres:16
    environment:
      - POSTGRES_USER=auth_user
      - POSTGRES_PASSWORD=auth_password
      - POSTGRES_DB=auth_db
    volumes:
      - auth_pgdata:/var/lib/postgresql/data

volumes:
  auth_pgdata:
```

## 11. Тестирование
- Unit-тесты:
  - хеширование пароля (hash/verify).
  - создание/проверка JWT (корректный payload/exp, отказ на неверном ключе).
- Интеграционные тесты (FastAPI TestClient):
  - `register` → `login` → `me`.
  - неверный пароль.
  - refresh-flow (старый refresh становится revoked/удаляется).

## 12. Нефункциональные требования
- Кодстайл: PEP8, форматирование black/ruff (опционально).
- Логирование через стандартный `logging`, уровень INFO/ERROR; без чувствительных данных.
- Обработка ошибок: понятные сообщения, корректные статусы HTTP.
- Производительность: базовая оптимизация — индексы на email и refresh токенах, ленивые отношения.
- Набор зависимостей фиксировать в `requirements.txt` или `poetry.lock`.

## 13. Потоки данных (кратко)
- Register: validate → хеш пароля → create user → create refresh → issue access → ответ.
- Login: найти пользователя → verify пароль → проверка is_active → создать refresh → issue access → ответ.
- Refresh: найти refresh-токен → проверка revoked/expired → выдать новый access и refresh → старый revoke/delete.
- Me: dependency декодирует access, достаёт пользователя, проверяет `is_active`.
- Logout: пометить refresh как `revoked` или удалить; опционально удалить все refresh-токены пользователя.

## 14. Роли и авторизация (простая модель)
- Роли: `USER`, `ADMIN` (по умолчанию `USER`).
- Проверки авторизации в зависимостях/декораторах:
  - `current_user` — валидный активный пользователь.
  - `admin_required` — роль `ADMIN`.
- Расширение модели ролей допустимо, но на базовом уровне достаточно поля `role` в `users`.

