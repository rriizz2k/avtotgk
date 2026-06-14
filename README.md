# автоТГК — Telegram-бот для автоматизации новостных каналов

Бот собирает финансовые новости из крупных мировых изданий, обрабатывает их через **DeepSeek AI** и генерирует готовые посты для Telegram-каналов. Всё автоматически, без ручной работы.

Примеры постов — в канале [@Rublyovochka](https://t.me/Rublyovochka)

---

## Что умеет бот

- Получает до 40 актуальных финансовых новостей (Reuters, Bloomberg, FT, WSJ, CNBC и др.)
- Генерирует готовый пост через **DeepSeek API** — с заголовком, смыслом и форматированием под Telegram
- Настраиваемый промпт: можешь задать свой стиль подачи
- Фильтрация по категориям и ключевым словам
- База данных пользователей (SQLite) — каждый настраивает бота под себя
- Кнопки навигации, пагинация новостей

---

## Стек

- Python 3.10+
- python-telegram-bot 20.7
- DeepSeek API — генерация постов
- NewsAPI — источник новостей
- SQLite — хранение настроек пользователей
- python-dotenv

---

## Установка и запуск

### 1. Клонировать репозиторий

```bash
git clone https://github.com/rriizz2k/avtotgk.git
cd avtotgk
```

### 2. Установить зависимости

```bash
pip install -r requirements.txt
```

### 3. Создать `.env` файл

```bash
cp .env.example .env
```

Заполнить значения:

```env
TELEGRAM_BOT_TOKEN=токен от @BotFather
NEWS_API_KEY=ключ с newsapi.org
DEEPSEEK_API_KEY=ключ с platform.deepseek.com
```

### 4. Запустить

```bash
python main_bot.py
```

---

## Структура проекта

```
avtotgk/
├── main_bot.py          # Точка входа, логика бота и хендлеры
├── ai_processor.py      # Генерация постов через DeepSeek API
├── news_manager.py      # Получение новостей через NewsAPI
├── database.py          # Работа с SQLite (настройки пользователей)
├── advanced_filters.py  # Фильтрация и обработка новостей
├── .env.example         # Шаблон переменных окружения
└── requirements.txt
```

---

## Автор

Руслан · [@mirzoevXO](https://t.me/mirzoevXO)
