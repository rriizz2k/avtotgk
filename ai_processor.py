"""
Модуль для обработки новостей через DeepSeek API
"""
import os
import requests
import logging
from typing import Dict, Tuple, Optional
from dotenv import load_dotenv
from database import db_manager

load_dotenv()

logger = logging.getLogger(__name__)

class AIProcessor:
    """Процессор для генерации постов через DeepSeek API"""
    
    def __init__(self):
        self.deepseek_api_key = os.getenv("DEEPSEEK_API_KEY")
        self.deepseek_api_url = "https://api.deepseek.com/v1/chat/completions"
    
    def get_user_prompt(self, telegram_id: int, news_data: Dict) -> str:
        """
        Получить промпт пользователя или использовать стандартный
        """
        # Получаем настройки пользователя
        settings = db_manager.get_user_settings(telegram_id)
        
        if settings and settings.get('custom_prompt'):
            # Используем кастомный промпт пользователя
            custom_prompt = settings['custom_prompt']
            
            # Заменяем плейсхолдеры в кастомном промпте
            custom_prompt = custom_prompt.replace('{title}', news_data.get('title', ''))
            custom_prompt = custom_prompt.replace('{description}', news_data.get('description', ''))
            custom_prompt = custom_prompt.replace('{content}', news_data.get('content', '')[:150] if news_data.get('content') else '')
            custom_prompt = custom_prompt.replace('{source}', news_data.get('source', ''))
            
            return custom_prompt
        
        # Используем стандартный промпт из оригинального кода
        default_prompt = f"""Ты автор телеграм-канала «Рублёвка🤩». Сгенерируй короткий пост по новости:

- В начале придумай короткий и простой заголовок (1 строка, без эмодзи без выделения жирным).
- Дальше: 2-3 абзаца, 40-60 слов.
- Без подзаголовков, маркеров, эмодзи (кроме 1-2 в конце).
- простым языком
- если вдруг хочешь поставить ссылку то только гипер ссылку
- оформи текст просто для чтения
- В конце: "Источник: {news_data['source']}" и "@Rublyovochka".
- Только русский язык, без англицизмов.
- Разделяй абзацы пустой строкой.
- В конце оставь пустую строку перед источником.
- Не используй значки * для выделения текста.

Новость: {news_data['title']}
Описание: {news_data['description']}
Контент: {news_data['content'][:150] if news_data['content'] else ''}"""
        
        return default_prompt
    
    def process_with_deepseek(self, telegram_id: int, news_data: Dict) -> Tuple[Optional[str], Optional[str]]:
        """
        Генерация короткого поста с заголовком через DeepSeek
        Сохраняет логику из оригинального кода
        """
        if not news_data:
            return None, None
        
        headers = {
            "Authorization": f"Bearer {self.deepseek_api_key}",
            "Content-Type": "application/json"
        }
        
        # Получаем промпт для пользователя
        prompt = self.get_user_prompt(telegram_id, news_data)
        
        payload = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": "Ты финансовый аналитик. Соблюдай формат и правила."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,
            "max_tokens": 200,
            "stop": ["<конец>", "###"]
        }
        
        try:
            response = requests.post(self.deepseek_api_url, headers=headers, json=payload, timeout=45)
            response.raise_for_status()
            result = response.json()
            generated_text = result['choices'][0]['message']['content'].strip()
            logger.info(f"AI response: {generated_text}")
            
            # Удаляем все значки * из текста (логика из оригинального кода)
            generated_text = generated_text.replace('*', '')
            
            lines = [line.strip() for line in generated_text.split('\n') if line.strip()]
            title = lines[0] if lines else "Новость"
            post = '\n\n'.join(lines[1:]).strip() if len(lines) > 1 else generated_text
            
            # Добавляем подписи, если их нет (логика из оригинального кода)
            if "@Rublyovochka" not in post:
                post += "\n\n@Rublyovochka"
            if f"Источник: {news_data['source']}" not in post:
                post = post.replace("@Rublyovochka", f"\n\nИсточник: {news_data['source']}\n@Rublyovochka")
            
            return title, post
            
        except Exception as e:
            logger.error(f"Ошибка DeepSeek API: {e}")
            return None, None
    
    def generate_fallback_post(self, telegram_id: int, news_data: Dict) -> Tuple[str, str]:
        """
        Генерация fallback поста без AI (логика из оригинального кода)
        """
        title = "Новость"
        post = (
            f"⚠️ Не удалось обработать новость через DeepSeek\n\n"
            f"{news_data['title']}\n\n"
            f"{news_data['description']}\n\n"
            f"Источник: {news_data['source']}\n"
            "@Rublyovochka"
        )
        
        return title, post

# Глобальный экземпляр процессора AI
ai_processor = AIProcessor()

