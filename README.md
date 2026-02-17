# Earthquake Realtime Monitor

Проект для мониторинга землетрясений на Земле:
- база данных событий,
- автоматическая загрузка данных из внешнего источника (USGS),
- API для извлечения данных,
- визуализация на карте в реальном времени.

## Стек
- `FastAPI` + `SQLAlchemy`
- `PostgreSQL`
- `APScheduler` (авто-синхронизация)
- `Leaflet` + `OpenStreetMap` (карта)
- `WebSocket` (realtime)

## Запуск
```bash
docker compose up -d
cp .env.example .env

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --env-file .env
```

Открыть в браузере:
- `http://127.0.0.1:8000` - карта
- `http://127.0.0.1:8000/docs` - Swagger UI

## Источник данных
- USGS feed (последний месяц):
  - `https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_month.geojson`
- USGS feed (последний час, realtime обновления):
  - `https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson`

## API
- `GET /api/health` - проверка сервиса
- `GET /api/earthquakes` - список землетрясений
  - параметры: `min_magnitude`, `start_time`, `end_time`, `limit`
- `GET /api/earthquakes/latest` - последнее событие
- `POST /api/sync` - ручная синхронизация с USGS
- `GET /api/time` - UTC время сервера
- `WS /ws` - поток realtime событий (`earthquake.new`)

## Примечания
- Авто-синхронизация запускается каждые 60 секунд.
- На старте приложения загружается история землетрясений за последние 30 дней.
- Подключение к БД берется из `DATABASE_URL` (файл `.env` или переменные окружения).
- В интерфейсе карты доступен слайдер даты: выбор интервала от указанной даты до текущей.
