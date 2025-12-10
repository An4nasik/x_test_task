# 📄 Image to PDF Conversion Service

Микросервисная система для конвертации изображений в PDF с асинхронной обработкой, кешированием и масштабируемостью.

## 🚀 Быстрый старт

### Требования
- Docker & Docker Compose
- Python 3.12+ (для локальной разработки)

### Запуск
```bash
docker-compose up -d
```

Сервис будет доступен на `http://localhost:8000`

## 📋 API Endpoints

### 1. Получить токен сессии
```bash
curl -X POST http://localhost:8000/auth/token
```
Ответ:
```json
{"token": "uuid-token"}
```

### 2. Загрузить файл (PNG, JPG, GIF)
```bash
curl -X POST http://localhost:8000/files/upload \
  -H "X-Session-ID: <token>" \
  -F "file=@image.png"
```
Ответ:
```json
{
  "file_id": "uuid",
  "status": "pending",
  "message": "File uploaded successfully"
}
```

### 3. Список загруженных файлов
```bash
curl -X GET http://localhost:8000/files \
  -H "X-Session-ID: <token>"
```

### 4. Скачать PDF
```bash
curl -X GET http://localhost:8000/files/<file-id>/pdf \
  -H "X-Session-ID: <token>" \
  -o output.pdf
```

### 5. Скачать оригинальный файл
```bash
curl -X GET http://localhost:8000/files/<file-id>/original \
  -H "X-Session-ID: <token>" \
  -o original.png
```

## 🏗️ Архитектура

```
┌─────────────┐
│   Клиент    │
└──────┬──────┘
       │
       ↓
┌─────────────────────────┐
│   API (FastAPI)         │  ← Обработка запросов
│   :8000                 │
└────────┬────────────────┘
         │
    ┌────┴────┐
    ↓         ↓
┌──────────┐ ┌──────────┐
│PostgreSQL│ │  Redis   │ ← Кеш (1 час)
└──────────┘ └──────────┘
    ↑
    │ (задачи)
┌─────────────────────────┐
│   RabbitMQ              │  ← Message Broker
└────────┬────────────────┘
         │
         ↓
┌─────────────────────────┐
│   Worker (FastStream)   │  ← Обработка конвертации
│                         │
│ • Получить задачу       │
│ • Конвертировать        │
│ • Кешировать результат  │
│ • Обновить статус       │
└─────────────────────────┘
```

## 🔧 Технический стек

| Компонент | Технология |
|-----------|-----------|
| API | FastAPI |
| Broker | RabbitMQ |
| Worker | FastStream |
| БД | PostgreSQL + SQLAlchemy |
| Кеш | Redis |
| Логирование | Structlog |
| Контейнеризация | Docker |

## 📁 Структура проекта

```
.
├── api/              # API сервис (FastAPI)
│   ├── app/
│   │   ├── routers/  # Endpoints
│   │   ├── services/ # Бизнес-логика
│   │   └── models/   # DB модели
│   └── tests/
├── worker/           # Worker сервис (FastStream)
│   └── app/
│       ├── consumer.py      # RabbitMQ consumer
│       ├── converter.py     # Конвертация изображений
│       └── cache.py         # Redis кеширование
├── shared/           # Общие модели
├── docker-compose.yml
└── pyproject.toml
```

## ⚙️ Переменные окружения

Создайте `.env` файл (скопируйте из `.env.example`):

```
# PostgreSQL
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=file_converter
DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/file_converter

# RabbitMQ
RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/
RABBITMQ_USER=guest
RABBITMQ_PASSWORD=guest

# Redis
REDIS_URL=redis://redis:6379/0

# API
JWT_SECRET_KEY=your-secret-key-change-in-production

# Логирование
LOG_LEVEL=INFO
LOG_FORMAT=json
```

## 🧪 Тестирование

### Unit тесты
```bash
pytest api/tests/ -v
```

### Integration тесты (требует Docker)
```bash
docker-compose up -d
python integration_test.py
```

## 📊 Статусы файлов

| Статус | Значение |
|--------|----------|
| `pending` | Ожидание обработки |
| `processing` | Выполняется конвертация |
| `completed` | Успешно конвертирован |
| `failed` | Ошибка при обработке |

## 🔍 Как это работает

1. **Клиент** отправляет изображение на API
2. **API** сохраняет файл в PostgreSQL и отправляет задачу в RabbitMQ
3. **Worker** получает задачу из RabbitMQ и конвертирует изображение в PDF
4. **Результат** кешируется в Redis (1 час) для быстрого доступа
5. **Статус** обновляется в PostgreSQL
6. **Клиент** может скачать готовый PDF

## 📝 Лицензия

MIT

