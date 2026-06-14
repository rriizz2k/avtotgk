"""
Модуль для работы с новостями через NewsAPI
"""
import os
import requests
import re
import logging
from typing import Dict, List, Optional
from dotenv import load_dotenv
from database import db_manager

load_dotenv()

logger = logging.getLogger(__name__)

class NewsManager:
    """Менеджер для получения и обработки новостей"""
    
    def __init__(self):
        self.news_api_key = os.getenv("NEWS_API_KEY")
        self.base_url = "https://newsapi.org/v2"
        
        # Список крупных изданий из оригинального кода
        self.major_sources = [
            'Reuters', 'Bloomberg', 'Financial Times', 'The Wall Street Journal', 
            'CNBC', 'BBC News', 'The Economist', 'Forbes', 'Fortune', 'Business Insider'
        ]
    
    def get_keywords_for_category(self, category: str) -> List[str]:
        """Получить ключевые слова для категории"""
        settings = db_manager.get_user_settings(0)  # Получаем из базы
        if settings and settings.get('category_keywords'):
            return settings['category_keywords'].split(',')
        
        # Fallback к стандартным ключевым словам
        keyword_map = {
            'business': [
                'stock', 'market', 'trading', 'invest', 'finance', 'crypto', 'bitcoin', 'ethereum',
                'currency', 'dollar', 'euro', 'yen', 'forex', 'bonds', 'shares', 'dividend',
                'IPO', 'merger', 'acquisition', 'bank', 'fed', 'interest rate', 'inflation',
                'deflation', 'recession', 'economy', 'GDP', 'fiscal', 'monetary', 'policy',
                'акции', 'рынок', 'трейдинг', 'инвестиции', 'финансы', 'крипто', 'биткоин',
                'эфириум', 'валюта', 'доллар', 'евро', 'иена', 'форекс', 'облигации', 'дивиденды',
                'банк', 'федеральный резерв', 'процентная ставка', 'инфляция', 'дефляция',
                'рецессия', 'экономика', 'ВВП', 'фискальный', 'монетарный', 'политика'
            ],
            'technology': [
                'tech', 'technology', 'AI', 'artificial intelligence', 'machine learning',
                'software', 'hardware', 'startup', 'innovation', 'digital', 'internet',
                'social media', 'app', 'mobile', 'computer', 'programming', 'data', 'cloud',
                'cybersecurity', 'blockchain'
            ],
            'health': [
                'health', 'medicine', 'medical', 'doctor', 'hospital', 'disease', 'treatment',
                'vaccine', 'drug', 'pharmaceutical', 'healthcare', 'wellness', 'fitness',
                'nutrition', 'mental health'
            ],
            'science': [
                'science', 'research', 'study', 'discovery', 'experiment', 'scientist',
                'laboratory', 'physics', 'chemistry', 'biology', 'space', 'astronomy',
                'climate', 'environment'
            ],
            'sports': [
                'sport', 'sports', 'football', 'soccer', 'basketball', 'tennis', 'baseball',
                'hockey', 'olympics', 'championship', 'tournament', 'athlete', 'team', 'game', 'match'
            ],
            'entertainment': [
                'entertainment', 'movie', 'film', 'music', 'celebrity', 'actor', 'actress',
                'singer', 'concert', 'show', 'television', 'TV', 'streaming', 'gaming'
            ]
        }
        
        return keyword_map.get(category, keyword_map['business'])
    
    def get_news(self, telegram_id: int, limit: int = 10, major_sources_only: bool = False, category: str = None, language: str = None) -> List[Dict]:
        """
        Получить новости с учетом настроек пользователя
        Сохраняет логику из оригинального кода
        """
        try:
            # Получаем настройки пользователя
            settings = db_manager.get_user_settings(telegram_id)
            if not settings:
                # Если настроек нет, создаем пользователя с настройками по умолчанию
                db_manager.get_or_create_user(telegram_id)
                settings = db_manager.get_user_settings(telegram_id)
            # Используем переданные параметры, если они есть, иначе из настроек
            category = category or settings.get('news_category', 'business')
            language = language or settings.get('language', 'en')
            country = settings.get('country', 'us')
            
            # Формируем URL для запроса (логика из оригинального кода)
            if category == 'business':
                url = f"{self.base_url}/top-headlines?category=business&language={language}&pageSize={limit*2}&apiKey={self.news_api_key}"
            else:
                # Для других категорий используем поиск по ключевым словам
                keywords = self.get_keywords_for_category(category)
                query = ' OR '.join(keywords[:5])  # Берем первые 5 ключевых слов
                url = f"{self.base_url}/everything?q={query}&language={language}&sortBy=publishedAt&pageSize={limit*2}&apiKey={self.news_api_key}"
            
            headers = {"User-Agent": "Mozilla/5.0"}
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            if data.get('status') != 'ok' or not data.get('articles'):
                logger.warning(f"Новости не найдены: {data.get('message', 'Unknown error')}")
                return []
            
            # Обрабатываем новости (логика из оригинального кода)
            news_items = []
            keywords = self.get_keywords_for_category(category)
            
            for article in data['articles']:
                try:
                    # Если нужны только крупные издания, пропускаем остальные
                    if major_sources_only and article['source']['name'] not in self.major_sources:
                        continue
                    
                    # Проверяем, что новость соответствует категории
                    title = article['title'].lower()
                    description = (article.get('description') or '').lower()
                    content = (article.get('content') or '').lower()
                    
                    if not any(keyword.lower() in title or keyword.lower() in description or keyword.lower() in content 
                              for keyword in keywords):
                        continue
                    
                    # Обрабатываем контент (логика из оригинального кода)
                    content = article.get('content', '')
                    if content:
                        content = re.split(r'\[\+\d+ chars\]', content)[0]
                    
                    news_items.append({
                        'title': article['title'],
                        'link': article['url'],
                        'img_url': article.get('urlToImage', ''),
                        'source': article['source']['name'],
                        'description': article.get('description') or "",
                        'content': content or ""
                    })
                    
                    # Если набрали нужное количество новостей, прекращаем
                    if len(news_items) >= limit:
                        break
                        
                except Exception as e:
                    logger.error(f"Ошибка обработки статьи: {e}")
                    
            return news_items
            
        except Exception as e:
            logger.error(f"Ошибка получения новостей: {e}")
            return []
    
    def search_news(self, telegram_id: int, query: str, limit: int = 10) -> List[Dict]:
        """Поиск новостей по запросу"""
        try:
            settings = db_manager.get_user_settings(telegram_id)
            language = settings.get('language', 'en') if settings else 'en'
            
            url = f"{self.base_url}/everything?q={query}&language={language}&sortBy=publishedAt&pageSize={limit}&apiKey={self.news_api_key}"
            
            headers = {"User-Agent": "Mozilla/5.0"}
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            
            if data.get('status') != 'ok' or not data.get('articles'):
                return []
            
            news_items = []
            for article in data['articles']:
                try:
                    content = article.get('content', '')
                    if content:
                        content = re.split(r'\[\+\d+ chars\]', content)[0]
                    
                    news_items.append({
                        'title': article['title'],
                        'link': article['url'],
                        'img_url': article.get('urlToImage', ''),
                        'source': article['source']['name'],
                        'description': article.get('description') or "",
                        'content': content or ""
                    })
                    
                except Exception as e:
                    logger.error(f"Ошибка обработки статьи поиска: {e}")
            
            return news_items
            
        except Exception as e:
            logger.error(f"Ошибка поиска новостей: {e}")
            return []
    
    def is_valid_image_url(self, url: str) -> bool:
        """Проверка валидности URL изображения (из оригинального кода)"""
        return url and url.split('?')[0].lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif'))

# Глобальный экземпляр менеджера новостей
news_manager = NewsManager()

