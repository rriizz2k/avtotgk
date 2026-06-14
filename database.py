"""
Модели базы данных для Telegram бота новостей
"""
import sqlite3
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple

class DatabaseManager:
    """Менеджер базы данных для работы с пользователями и настройками"""
    
    def __init__(self, db_path: str = "news_bot.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных и создание таблиц"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER UNIQUE NOT NULL,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица настроек пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    news_category TEXT DEFAULT 'business',
                    news_sources TEXT DEFAULT 'all',
                    language TEXT DEFAULT 'en',
                    country TEXT DEFAULT 'us',
                    custom_prompt TEXT DEFAULT '',
                    max_news_count INTEGER DEFAULT 10,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Таблица истории новостей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS news_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    news_title TEXT NOT NULL,
                    news_url TEXT NOT NULL,
                    news_source TEXT NOT NULL,
                    ai_generated_title TEXT,
                    ai_generated_content TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Таблица категорий новостей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS news_categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    keywords TEXT NOT NULL,
                    description TEXT
                )
            ''')
            
            # Заполняем категории новостей по умолчанию
            self._populate_default_categories(cursor)
            
            conn.commit()
    
    def _populate_default_categories(self, cursor):
        """Заполнение категорий новостей по умолчанию"""
        categories = [
            ('business', 'Бизнес и финансы', 
             'stock,market,trading,invest,finance,crypto,bitcoin,ethereum,currency,dollar,euro,yen,forex,bonds,shares,dividend,IPO,merger,acquisition,bank,fed,interest rate,inflation,deflation,recession,economy,GDP,fiscal,monetary,policy,акции,рынок,трейдинг,инвестиции,финансы,крипто,биткоин,эфириум,валюта,доллар,евро,иена,форекс,облигации,дивиденды,банк,федеральный резерв,процентная ставка,инфляция,дефляция,рецессия,экономика,ВВП,фискальный,монетарный,политика',
             'Новости о бизнесе, финансах, рынках и экономике'),
            ('technology', 'Технологии',
             'tech,technology,AI,artificial intelligence,machine learning,software,hardware,startup,innovation,digital,internet,social media,app,mobile,computer,programming,data,cloud,cybersecurity,blockchain,технологии,ИИ,искусственный интеллект,машинное обучение,программное обеспечение,стартап,инновации,цифровой,интернет,социальные сети,приложение,мобильный,компьютер,программирование,данные,облако,кибербезопасность,блокчейн',
             'Новости о технологиях, IT и инновациях'),
            ('health', 'Здоровье',
             'health,medicine,medical,doctor,hospital,disease,treatment,vaccine,drug,pharmaceutical,healthcare,wellness,fitness,nutrition,mental health,здоровье,медицина,медицинский,врач,больница,болезнь,лечение,вакцина,лекарство,фармацевтика,здравоохранение,благополучие,фитнес,питание,психическое здоровье',
             'Новости о здоровье, медицине и здравоохранении'),
            ('science', 'Наука',
             'science,research,study,discovery,experiment,scientist,laboratory,physics,chemistry,biology,space,astronomy,climate,environment,наука,исследование,изучение,открытие,эксперимент,ученый,лаборатория,физика,химия,биология,космос,астрономия,климат,окружающая среда',
             'Новости науки и исследований'),
            ('sports', 'Спорт',
             'sport,sports,football,soccer,basketball,tennis,baseball,hockey,olympics,championship,tournament,athlete,team,game,match,спорт,футбол,баскетбол,теннис,бейсбол,хоккей,олимпиада,чемпионат,турнир,спортсмен,команда,игра,матч',
             'Спортивные новости'),
            ('entertainment', 'Развлечения',
             'entertainment,movie,film,music,celebrity,actor,actress,singer,concert,show,television,TV,streaming,gaming,развлечения,фильм,кино,музыка,знаменитость,актер,актриса,певец,концерт,шоу,телевидение,ТВ,стриминг,игры',
             'Новости развлечений и культуры')
        ]
        
        for category in categories:
            cursor.execute('''
                INSERT OR IGNORE INTO news_categories (name, display_name, keywords, description)
                VALUES (?, ?, ?, ?)
            ''', category)
    
    def get_or_create_user(self, telegram_id: int, username: str = None, 
                          first_name: str = None, last_name: str = None) -> int:
        """Получить или создать пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Проверяем, существует ли пользователь
            cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
            result = cursor.fetchone()
            
            if result:
                user_id = result[0]
                # Обновляем информацию о пользователе
                cursor.execute('''
                    UPDATE users SET username = ?, first_name = ?, last_name = ?, 
                                   updated_at = CURRENT_TIMESTAMP
                    WHERE telegram_id = ?
                ''', (username, first_name, last_name, telegram_id))
            else:
                # Создаем нового пользователя
                cursor.execute('''
                    INSERT INTO users (telegram_id, username, first_name, last_name)
                    VALUES (?, ?, ?, ?)
                ''', (telegram_id, username, first_name, last_name))
                user_id = cursor.lastrowid
                
                # Создаем настройки по умолчанию
                cursor.execute('''
                    INSERT INTO user_settings (user_id, news_category, custom_prompt)
                    VALUES (?, 'business', ?)
                ''', (user_id, self._get_default_prompt()))
            
            conn.commit()
            return user_id
    
    def _get_default_prompt(self) -> str:
        """Получить промпт по умолчанию из оригинального кода"""
        return """Ты автор телеграм-канала «Рублёвка🤩». Сгенерируй короткий пост по новости:

- В начале придумай короткий и простой заголовок (1 строка, без эмодзи без выделения жирным).
- Дальше: 2-3 абзаца, 40-60 слов.
- Без подзаголовков, маркеров, эмодзи (кроме 1-2 в конце).
- простым языком
- если вдруг хочешь поставить ссылку то только гипер ссылку
- оформи текст просто для чтения
- В конце: "Источник: {source}" и "@Rublyovochka".
- Только русский язык, без англицизмов.
- Разделяй абзацы пустой строкой.
- В конце оставь пустую строку перед источником.
- Не используй значки * для выделения текста.

Новость: {title}
Описание: {description}
Контент: {content}"""
    
    def get_user_settings(self, telegram_id: int) -> Optional[Dict]:
        """Получить настройки пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT us.news_category, us.news_sources, us.language, us.country,
                       us.custom_prompt, us.max_news_count, nc.display_name, nc.keywords
                FROM users u
                JOIN user_settings us ON u.id = us.user_id
                LEFT JOIN news_categories nc ON us.news_category = nc.name
                WHERE u.telegram_id = ?
            ''', (telegram_id,))
            
            result = cursor.fetchone()
            if result:
                return {
                    'news_category': result[0],
                    'news_sources': result[1],
                    'language': result[2],
                    'country': result[3],
                    'custom_prompt': result[4],
                    'max_news_count': result[5],
                    'category_display_name': result[6],
                    'category_keywords': result[7]
                }
            return None
    
    def update_user_setting(self, telegram_id: int, setting_name: str, value: str) -> bool:
        """Обновить настройку пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Получаем ID пользователя
            cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
            result = cursor.fetchone()
            
            if not result:
                return False
            
            user_id = result[0]
            
            # Обновляем настройку
            query = f'''
                UPDATE user_settings 
                SET {setting_name} = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ?
            '''
            cursor.execute(query, (value, user_id))
            conn.commit()
            
            return cursor.rowcount > 0
    
    def get_available_categories(self) -> List[Dict]:
        """Получить доступные категории новостей"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT name, display_name, description
                FROM news_categories
                ORDER BY display_name
            ''')
            
            return [
                {
                    'name': row[0],
                    'display_name': row[1],
                    'description': row[2]
                }
                for row in cursor.fetchall()
            ]
    
    def add_news_to_history(self, telegram_id: int, news_data: Dict, 
                           ai_title: str = None, ai_content: str = None):
        """Добавить новость в историю"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Получаем ID пользователя
            cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
            result = cursor.fetchone()
            
            if not result:
                return False
            
            user_id = result[0]
            
            cursor.execute('''
                INSERT INTO news_history 
                (user_id, news_title, news_url, news_source, ai_generated_title, ai_generated_content)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, news_data.get('title', ''), news_data.get('link', ''),
                  news_data.get('source', ''), ai_title, ai_content))
            
            conn.commit()
            return True
    
    def get_user_news_history(self, telegram_id: int, limit: int = 10) -> List[Dict]:
        """Получить историю новостей пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT nh.news_title, nh.news_url, nh.news_source, 
                       nh.ai_generated_title, nh.ai_generated_content, nh.created_at
                FROM users u
                JOIN news_history nh ON u.id = nh.user_id
                WHERE u.telegram_id = ?
                ORDER BY nh.created_at DESC
                LIMIT ?
            ''', (telegram_id, limit))
            
            return [
                {
                    'title': row[0],
                    'url': row[1],
                    'source': row[2],
                    'ai_title': row[3],
                    'ai_content': row[4],
                    'created_at': row[5]
                }
                for row in cursor.fetchall()
            ]
    
    def get_user_stats(self, telegram_id: int) -> Dict:
        """Получить статистику пользователя"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Общее количество новостей
            cursor.execute('''
                SELECT COUNT(*)
                FROM users u
                JOIN news_history nh ON u.id = nh.user_id
                WHERE u.telegram_id = ?
            ''', (telegram_id,))
            total_news = cursor.fetchone()[0]
            
            # Новости за сегодня
            cursor.execute('''
                SELECT COUNT(*)
                FROM users u
                JOIN news_history nh ON u.id = nh.user_id
                WHERE u.telegram_id = ? AND DATE(nh.created_at) = DATE('now')
            ''', (telegram_id,))
            today_news = cursor.fetchone()[0]
            
            # Дата регистрации
            cursor.execute('''
                SELECT created_at
                FROM users
                WHERE telegram_id = ?
            ''', (telegram_id,))
            created_at = cursor.fetchone()[0]
            
            return {
                'total_news': total_news,
                'today_news': today_news,
                'created_at': created_at
            }

# Глобальный экземпляр менеджера базы данных
db_manager = DatabaseManager()

