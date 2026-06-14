"""
Модуль дополнительных фильтров и настроек для бота
"""
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from database import db_manager

class AdvancedFilters:
    """Класс для работы с дополнительными фильтрами"""
    
    def __init__(self):
        self.init_filters_table()
    
    def init_filters_table(self):
        """Инициализация таблицы дополнительных фильтров"""
        with sqlite3.connect(db_manager.db_path) as conn:
            cursor = conn.cursor()
            
            # Таблица дополнительных фильтров пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_filters (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    excluded_sources TEXT DEFAULT '',
                    preferred_sources TEXT DEFAULT '',
                    min_publish_date TEXT DEFAULT '',
                    keywords_include TEXT DEFAULT '',
                    keywords_exclude TEXT DEFAULT '',
                    sort_by TEXT DEFAULT 'publishedAt',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Таблица популярных источников
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS news_sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_id TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT,
                    category TEXT,
                    language TEXT DEFAULT 'en',
                    country TEXT DEFAULT 'us',
                    is_major BOOLEAN DEFAULT 0
                )
            ''')
            
            # Заполняем популярные источники
            self._populate_news_sources(cursor)
            
            conn.commit()
    
    def _populate_news_sources(self, cursor):
        """Заполнение популярных источников новостей"""
        sources = [
            ('reuters', 'Reuters', 'International news agency', 'general', 'en', 'us', 1),
            ('bloomberg', 'Bloomberg', 'Financial news', 'business', 'en', 'us', 1),
            ('financial-times', 'Financial Times', 'Business newspaper', 'business', 'en', 'gb', 1),
            ('the-wall-street-journal', 'The Wall Street Journal', 'Business newspaper', 'business', 'en', 'us', 1),
            ('cnbc', 'CNBC', 'Business news channel', 'business', 'en', 'us', 1),
            ('bbc-news', 'BBC News', 'British news', 'general', 'en', 'gb', 1),
            ('the-economist', 'The Economist', 'Weekly news magazine', 'general', 'en', 'gb', 1),
            ('forbes', 'Forbes', 'Business magazine', 'business', 'en', 'us', 1),
            ('fortune', 'Fortune', 'Business magazine', 'business', 'en', 'us', 1),
            ('business-insider', 'Business Insider', 'Business news', 'business', 'en', 'us', 1),
            ('techcrunch', 'TechCrunch', 'Technology news', 'technology', 'en', 'us', 0),
            ('the-verge', 'The Verge', 'Technology news', 'technology', 'en', 'us', 0),
            ('ars-technica', 'Ars Technica', 'Technology news', 'technology', 'en', 'us', 0),
            ('wired', 'Wired', 'Technology magazine', 'technology', 'en', 'us', 0),
            ('cnn', 'CNN', 'News network', 'general', 'en', 'us', 0),
            ('fox-news', 'Fox News', 'News network', 'general', 'en', 'us', 0),
            ('associated-press', 'Associated Press', 'News agency', 'general', 'en', 'us', 1),
            ('time', 'Time', 'News magazine', 'general', 'en', 'us', 0),
            ('newsweek', 'Newsweek', 'News magazine', 'general', 'en', 'us', 0),
            ('usa-today', 'USA Today', 'Newspaper', 'general', 'en', 'us', 0)
        ]
        
        for source in sources:
            cursor.execute('''
                INSERT OR IGNORE INTO news_sources 
                (source_id, name, description, category, language, country, is_major)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', source)
    
    def get_user_filters(self, telegram_id: int) -> Optional[Dict]:
        """Получить фильтры пользователя"""
        with sqlite3.connect(db_manager.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT uf.excluded_sources, uf.preferred_sources, uf.min_publish_date,
                       uf.keywords_include, uf.keywords_exclude, uf.sort_by
                FROM users u
                LEFT JOIN user_filters uf ON u.id = uf.user_id
                WHERE u.telegram_id = ?
            ''', (telegram_id,))
            
            result = cursor.fetchone()
            if result:
                return {
                    'excluded_sources': result[0] or '',
                    'preferred_sources': result[1] or '',
                    'min_publish_date': result[2] or '',
                    'keywords_include': result[3] or '',
                    'keywords_exclude': result[4] or '',
                    'sort_by': result[5] or 'publishedAt'
                }
            return None
    
    def update_user_filter(self, telegram_id: int, filter_name: str, value: str) -> bool:
        """Обновить фильтр пользователя"""
        with sqlite3.connect(db_manager.db_path) as conn:
            cursor = conn.cursor()
            
            # Получаем ID пользователя
            cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
            result = cursor.fetchone()
            
            if not result:
                return False
            
            user_id = result[0]
            
            # Проверяем, есть ли уже запись фильтров
            cursor.execute('SELECT id FROM user_filters WHERE user_id = ?', (user_id,))
            filter_exists = cursor.fetchone()
            
            if filter_exists:
                # Обновляем существующий фильтр
                query = f'''
                    UPDATE user_filters 
                    SET {filter_name} = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                '''
                cursor.execute(query, (value, user_id))
            else:
                # Создаем новую запись фильтров
                cursor.execute(f'''
                    INSERT INTO user_filters (user_id, {filter_name})
                    VALUES (?, ?)
                ''', (user_id, value))
            
            conn.commit()
            return cursor.rowcount > 0
    
    def get_available_sources(self, category: str = None, major_only: bool = False) -> List[Dict]:
        """Получить доступные источники новостей"""
        with sqlite3.connect(db_manager.db_path) as conn:
            cursor = conn.cursor()
            
            query = 'SELECT source_id, name, description, category, is_major FROM news_sources'
            params = []
            
            conditions = []
            if category:
                conditions.append('category = ?')
                params.append(category)
            
            if major_only:
                conditions.append('is_major = 1')
            
            if conditions:
                query += ' WHERE ' + ' AND '.join(conditions)
            
            query += ' ORDER BY is_major DESC, name'
            
            cursor.execute(query, params)
            
            return [
                {
                    'source_id': row[0],
                    'name': row[1],
                    'description': row[2],
                    'category': row[3],
                    'is_major': bool(row[4])
                }
                for row in cursor.fetchall()
            ]
    
    def apply_filters_to_url(self, base_url: str, telegram_id: int) -> str:
        """Применить фильтры пользователя к URL запроса"""
        filters = self.get_user_filters(telegram_id)
        if not filters:
            return base_url
        
        # Добавляем параметры фильтрации
        url_params = []
        
        # Предпочитаемые источники
        if filters['preferred_sources']:
            sources = filters['preferred_sources'].replace(' ', '').split(',')
            if sources:
                url_params.append(f"sources={','.join(sources)}")
        
        # Дата публикации
        if filters['min_publish_date']:
            url_params.append(f"from={filters['min_publish_date']}")
        
        # Сортировка
        if filters['sort_by']:
            url_params.append(f"sortBy={filters['sort_by']}")
        
        # Добавляем параметры к URL
        if url_params:
            separator = '&' if '?' in base_url else '?'
            base_url += separator + '&'.join(url_params)
        
        return base_url
    
    def filter_news_results(self, news_list: List[Dict], telegram_id: int) -> List[Dict]:
        """Фильтровать результаты новостей по настройкам пользователя"""
        filters = self.get_user_filters(telegram_id)
        if not filters:
            return news_list
        
        filtered_news = []
        
        # Получаем списки исключенных источников и ключевых слов
        excluded_sources = [s.strip().lower() for s in filters['excluded_sources'].split(',') if s.strip()]
        excluded_keywords = [k.strip().lower() for k in filters['keywords_exclude'].split(',') if k.strip()]
        include_keywords = [k.strip().lower() for k in filters['keywords_include'].split(',') if k.strip()]
        
        for news in news_list:
            # Проверяем исключенные источники
            if excluded_sources and news['source'].lower() in excluded_sources:
                continue
            
            # Проверяем исключенные ключевые слова
            text_to_check = f"{news['title']} {news['description']} {news.get('content', '')}".lower()
            
            if excluded_keywords and any(keyword in text_to_check for keyword in excluded_keywords):
                continue
            
            # Проверяем обязательные ключевые слова
            if include_keywords and not any(keyword in text_to_check for keyword in include_keywords):
                continue
            
            filtered_news.append(news)
        
        return filtered_news
    
    def get_filter_presets(self) -> List[Dict]:
        """Получить предустановленные фильтры"""
        return [
            {
                'name': 'Только крупные издания',
                'description': 'Новости только из крупных и авторитетных источников',
                'filters': {
                    'preferred_sources': 'reuters,bloomberg,financial-times,the-wall-street-journal,cnbc,bbc-news,associated-press'
                }
            },
            {
                'name': 'Последние 24 часа',
                'description': 'Новости за последние 24 часа',
                'filters': {
                    'min_publish_date': (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
                }
            },
            {
                'name': 'Последняя неделя',
                'description': 'Новости за последнюю неделю',
                'filters': {
                    'min_publish_date': (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
                }
            },
            {
                'name': 'Без политики',
                'description': 'Исключить политические новости',
                'filters': {
                    'keywords_exclude': 'politics,election,government,congress,senate,president,minister,parliament'
                }
            },
            {
                'name': 'Только технологии',
                'description': 'Только технологические новости',
                'filters': {
                    'keywords_include': 'technology,tech,AI,software,hardware,startup,innovation,digital'
                }
            }
        ]
    
    def apply_preset_filter(self, telegram_id: int, preset_name: str) -> bool:
        """Применить предустановленный фильтр"""
        presets = self.get_filter_presets()
        preset = next((p for p in presets if p['name'] == preset_name), None)
        
        if not preset:
            return False
        
        # Применяем все фильтры из пресета
        success = True
        for filter_name, filter_value in preset['filters'].items():
            if not self.update_user_filter(telegram_id, filter_name, filter_value):
                success = False
        
        return success
    
    def reset_user_filters(self, telegram_id: int) -> bool:
        """Сбросить все фильтры пользователя"""
        with sqlite3.connect(db_manager.db_path) as conn:
            cursor = conn.cursor()
            
            # Получаем ID пользователя
            cursor.execute('SELECT id FROM users WHERE telegram_id = ?', (telegram_id,))
            result = cursor.fetchone()
            
            if not result:
                return False
            
            user_id = result[0]
            
            # Удаляем все фильтры пользователя
            cursor.execute('DELETE FROM user_filters WHERE user_id = ?', (user_id,))
            
            conn.commit()
            return True

# Глобальный экземпляр фильтров
advanced_filters = AdvancedFilters()

