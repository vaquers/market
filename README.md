# Gadget Market Minsk

Telegram-бот для менеджеров + каталог-сайт для магазина б/у Apple-техники.

## Быстрый старт

### 1. Получить Bot Token

1. Написать [@BotFather](https://t.me/BotFather) → `/newbot`
2. Скопировать токен

### 2. Найти Channel ID

1. Добавить бота **админом** в канал `@GMarketminsk` (права: постинг, редактирование)
2. Переслать любой пост из канала боту [@userinfobot](https://t.me/userinfobot) или
   использовать API: `https://api.telegram.org/bot<TOKEN>/getUpdates`
3. ID канала начинается с `-100...`

### 3. Узнать свой Telegram User ID

Написать [@userinfobot](https://t.me/userinfobot) — он покажет ваш числовой ID.

### 4. Настроить `.env`

```bash
cp .env.example .env
# Заполнить BOT_TOKEN, CHANNEL_ID, INITIAL_ADMIN_IDS
```

### 5. Запустить

```bash
docker-compose up -d
```

Это поднимет: PostgreSQL, Redis, применит миграции, засеет справочник моделей,
запустит бота и веб на порту 8000.

### 6. Первый запуск

1. Написать боту `/start` — он должен ответить (ваш ID в `INITIAL_ADMIN_IDS`)
2. `/summary_init` — создаст и закрепит сводный пост в канале
3. `/add` — добавить первое устройство

## Команды бота

| Команда | Описание |
|---------|----------|
| `/add` | Добавить устройство (пошаговый FSM) |
| `/sold` | Отметить устройство проданным |
| `/list` | Список активных устройств |
| `/drafts` | Незавершённые черновики |
| `/edit` | Изменить поле активного устройства |
| `/stats` | Статистика продаж |
| `/rate` | Текущий курс у.е./BYN |
| `/summary_init` | Создать сводный пост |
| `/managers` | Управление менеджерами (admin) |

## Деплой на VPS

```bash
# На сервере
git clone <repo> && cd gadget_market
cp .env.example .env
# Заполнить .env
docker-compose up -d
```

Для HTTPS — поставить nginx/caddy перед портом 8000.

## Разработка

```bash
pip install -e ".[dev]"
ruff check src/
black src/
pytest
```

## Архитектура

- **Бот** (aiogram 3): единственная точка ввода данных
- **PostgreSQL**: единственный источник правды
- **Сайт** (FastAPI + Jinja2): read-only проекция БД
- **Redis**: хранение FSM-состояний бота
- **Канал**: автоматически обновляемая витрина
