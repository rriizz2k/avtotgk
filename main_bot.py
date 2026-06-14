"""
Улучшенный Telegram бот для новостей
"""
import os
import logging
import asyncio
import time
from typing import Dict, List
import traceback
import requests
from dotenv import load_dotenv

load_dotenv()

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    CallbackQueryHandler,
    MessageHandler,
    filters
)

# Импортируем наши модули
from database import db_manager
from news_manager import news_manager
from ai_processor import ai_processor

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Глобальные переменные
bot_instance = None
news_cache = {}
POSTS_PER_PAGE = 10
TOTAL_POSTS = 40

class NewsBot:
    """Основной класс бота"""
    
    def __init__(self):
        self.application = None
        self.bot = None
    
    async def check_subscription(self, user_id, bot):
        try:
            member = await bot.get_chat_member('@Rublyovochka', user_id)
            if member.status in ('member', 'administrator', 'creator'):
                return True
            return False
        except Exception as e:
            logger.error(f"Ошибка проверки подписки: {e}")
            return False

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /start - регистрация пользователя и главное меню"""
        user = update.effective_user
        if not user:
            return
        # Проверка подписки
        if not await self.check_subscription(user.id, self.bot):
            await update.message.reply_text(
                "❗ Для использования бота подпишитесь на канал @Rublyovochka и попробуйте снова.",
                disable_web_page_preview=True
            )
            return
        
        # Регистрируем или обновляем пользователя в базе данных
        user_id = db_manager.get_or_create_user(
            telegram_id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name
        )
        
        # Создаем клавиатуру с кнопками
        keyboard = [
            [KeyboardButton("📰 Получить новости"), KeyboardButton("📊 Новости крупных изданий")],
            [KeyboardButton("⚙️ Настройки"), KeyboardButton("📈 Статистика")],
            [KeyboardButton("🔍 Поиск новостей"), KeyboardButton("ℹ️ Помощь")]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        # Получаем настройки пользователя для персонализированного приветствия
        settings = db_manager.get_user_settings(user.id)
        category_name = settings.get('category_display_name', 'Бизнес и финансы') if settings else 'Бизнес и финансы'
        
        await update.message.reply_text(
            f"👋 Привет, {user.first_name}! Я бот для получения новостей.\n\n"
            f"🎯 Текущая категория: {category_name}\n\n"
            "Выберите действие:",
            reply_markup=reply_markup
        )
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка текстовых сообщений"""
        user_id = update.effective_user.id
        # Проверка подписки
        if not await self.check_subscription(user_id, self.bot):
            await update.message.reply_text(
                "❗ Для использования бота подпишитесь на канал @Rublyovochka и попробуйте снова.",
                disable_web_page_preview=True
            )
            return
        text = update.message.text
        
        if text == "📰 Получить новости":
            await self.send_news_list(update.message.chat_id, user_id, limit=30)
        elif text == "📊 Новости крупных изданий":
            await self.send_news_list(update.message.chat_id, user_id, limit=15, major_sources_only=True)
        elif text == "⚙️ Настройки":
            await self.show_settings_menu(update)
        elif text == "📈 Статистика":
            await self.show_user_stats(update)
        elif text == "🔍 Поиск новостей":
            await update.message.reply_text(
                "🔍 Введите ключевые слова для поиска новостей:\n"
                "Например: 'биткоин', 'акции Apple', 'курс доллара'"
            )
            # Устанавливаем состояние ожидания поискового запроса
            context.user_data['waiting_for_search'] = True
        elif text == "ℹ️ Помощь":
            await self.show_help(update)
        elif context.user_data.get('waiting_for_search'):
            # Обрабатываем поисковый запрос
            await self.handle_search_query(update, text)
            context.user_data['waiting_for_search'] = False
        elif context.user_data.get('waiting_for_prompt'):
            # Обрабатываем новый промпт
            await self.handle_new_prompt(update, text)
            context.user_data['waiting_for_prompt'] = False
        elif context.user_data.get('waiting_for_category'):
            # Обработка выбора категории
            category_map = {
                "Бизнес и финансы": "business",
                "Технологии": "technology",
                "Здоровье": "health",
                "Наука": "science",
                "Спорт": "sports",
                "Развлечения": "entertainment"
            }
            if text in category_map:
                db_manager.update_user_setting(user_id, 'news_category', category_map[text])
                await update.message.reply_text(f"✅ Категория изменена на: {text}")
                context.user_data['waiting_for_category'] = False
                await self.show_settings_menu(update)
                return
            elif text == "Назад":
                await self.go_back(update, context)
                return
            else:
                await update.message.reply_text("Пожалуйста, выберите категорию из списка.")
                return
        elif context.user_data.get('waiting_for_language'):
            # Обработка выбора языка
            lang_map = {
                "🇺🇸 English": "en",
                "🇷🇺 Русский": "ru",
                "🇩🇪 Deutsch": "de",
                "🇫🇷 Français": "fr",
                "🇪🇸 Español": "es"
            }
            if text in lang_map:
                db_manager.update_user_setting(user_id, 'language', lang_map[text])
                await update.message.reply_text(f"✅ Язык изменён на: {text}")
                context.user_data['waiting_for_language'] = False
                await self.show_settings_menu(update)
                return
            elif text == "Назад":
                await self.go_back(update, context)
                return
            else:
                await update.message.reply_text("Пожалуйста, выберите язык из списка.")
                return
        # Обработка выбора новости по номеру
        if user_id in news_cache:
            news_list = news_cache[user_id]
            if text.isdigit():
                idx = int(text) - 1
                if 0 <= idx < len(news_list):
                    await self.send_news_detail(update.message.chat_id, user_id, idx)
                    return
            elif text == "Назад":
                del news_cache[user_id]
                await self.go_back(update, context)
                return
    
    async def send_news_list(self, chat_id: int, user_id: int, limit: int = TOTAL_POSTS, 
                            major_sources_only: bool = False, page: int = 0):
        try:
            logger.info(f"[send_news_list] user_id={user_id}, chat_id={chat_id}, page={page}, major_sources_only={major_sources_only}")
            loading_msg = await self.bot.send_message(chat_id, "⏳ Загружаю новости...")
            settings = db_manager.get_user_settings(user_id)
            category = settings.get('news_category', 'business')
            language = settings.get('language', 'en')
            max_news_count = settings.get('max_news_count', 10)
            category_name = settings.get('category_display_name', 'Бизнес и финансы')
            news_list = news_manager.get_news(
                user_id,
                limit=max_news_count,
                major_sources_only=major_sources_only,
                category=category,
                language=language
            )
            await loading_msg.delete()
            logger.info(f"[send_news_list] Получено новостей: {len(news_list)}")
            if not news_list:
                await self.bot.send_message(chat_id, "😕 Новости не найдены. Попробуйте позже.")
                return
            news_cache[user_id] = news_list
            logger.debug(f"[send_news_list] news_cache[{user_id}] сохранено {len(news_list)} новостей")
            # Формируем красивый список новостей с переводом заголовков
            news_titles = ""
            for i, news in enumerate(news_list):
                title = news['title'][:80]
                if language != 'en':
                    try:
                        title = self.translate(title, language)
                    except Exception as e:
                        logger.error(f"Ошибка перевода заголовка: {e}")
                news_titles += (
                    f"<b>{i+1}. {title}</b>\n"
                    f"<i>Источник:</i> {news.get('source', '—')}"
                    f"{f' | <i>{news.get('published', '')[:10]}</i>' if news.get('published') else ''}\n\n"
                )
            keyboard = [[KeyboardButton(str(i+1))] for i in range(len(news_list))]
            keyboard.append([KeyboardButton("Назад")])
            reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            await self.bot.send_message(
                chat_id=chat_id,
                text=(
                    f"<b>📰 Категория:</b> {category_name}\n\n"
                    f"<b>Выберите номер новости для подробного анализа:</b>\n\n"
                    f"{news_titles}"
                ),
                reply_markup=reply_markup,
                parse_mode='HTML'
            )
        except Exception as e:
            logger.error(f"[send_news_list] Ошибка: {e}\n{traceback.format_exc()}")
            await self.bot.send_message(chat_id, "⚠️ Ошибка при получении новостей.")
    
    async def send_news_detail(self, chat_id: int, user_id: int, news_index: int):
        try:
            logger.info(f"[send_news_detail] user_id={user_id}, chat_id={chat_id}, news_index={news_index}")
            news_list = news_cache.get(user_id)
            if not news_list or news_index >= len(news_list):
                logger.error(f"[send_news_detail] Не найдено новостей в news_cache для user_id={user_id}")
                await self.bot.send_message(chat_id, "⚠️ Не удалось найти новость. Попробуйте ещё раз.")
                return
            news = news_list[news_index]
            processing_msg = await self.bot.send_message(
                chat_id,
                text=(
                    "<b>⏳ Генерирую пост по выбранной новости...</b>\n"
                    "\n"
                    "Пожалуйста, подождите 5-10 секунд.\n"
                    "\n"
                    f"<i>{news['title'][:80]}</i>"
                ),
                parse_mode='HTML'
            )
            logger.info(f"[send_news_detail] Начало генерации AI для новости: {news['title']}")
            start_time = time.time()
            prompt = ai_processor.get_user_prompt(user_id, news)
            logger.debug(f"[send_news_detail] Промпт для DeepSeek: {prompt}")
            try:
                loop = asyncio.get_event_loop()
                task = loop.run_in_executor(None, ai_processor.process_with_deepseek, user_id, news)
                for i in range(10):
                    done, _ = await asyncio.wait([task], timeout=0.5)
                    if done:
                        break
                    if i == 8:
                        await processing_msg.edit_text(
                            "<b>⏳ Всё ещё обрабатываем новость... AI думает чуть дольше обычного.</b>\n\n"
                            f"<i>{news['title'][:80]}</i>",
                            parse_mode='HTML'
                        )
                title, ai_content = await task
            except Exception as e:
                logger.error(f"[send_news_detail] Ошибка DeepSeek: {e}\n{traceback.format_exc()}")
                title, ai_content = ai_processor.generate_fallback_post(user_id, news)
            logger.info(f"[send_news_detail] Время генерации: {round(time.time()-start_time, 2)} сек")
            if not ai_content:
                title, ai_content = ai_processor.generate_fallback_post(user_id, news)
            db_manager.add_news_to_history(user_id, news, title, ai_content)
            await processing_msg.delete()
            sent = False
            if news_manager.is_valid_image_url(news['img_url']):
                try:
                    await self.bot.send_photo(
                        chat_id=chat_id,
                        photo=news['img_url'],
                        caption=f"<b>{title}</b>\n\n{ai_content}",
                        parse_mode='HTML'
                    )
                    sent = True
                except Exception as photo_err:
                    logger.warning(f"[send_news_detail] Не удалось отправить фото: {photo_err}, отправляю текстом")
            if not sent:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text=f"<b>{title}</b>\n\n{ai_content}",
                    parse_mode='HTML'
                )
        except Exception as e:
            logger.error(f"[send_news_detail] Критическая ошибка: {e}\n{traceback.format_exc()}")
            await self.bot.send_message(chat_id, "⚠️ Критическая ошибка при обработке новости. Попробуйте позже.")
    
    async def show_settings_menu(self, update: Update):
        """Показать меню настроек"""
        user_id = update.effective_user.id
        settings = db_manager.get_user_settings(user_id)
        
        if not settings:
            await update.message.reply_text("⚠️ Ошибка получения настроек.")
            return
        
        keyboard = [
            ["Изменить категорию новостей"],
            ["Изменить промпт"],
            ["Изменить язык"],
            ["Количество новостей"],
            ["Назад"]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        settings_text = f"""⚙️ **Текущие настройки:**

📂 Категория: {settings.get('category_display_name', 'Не указана')}
🌐 Язык: {settings.get('language', 'en')}
📊 Макс. новостей: {settings.get('max_news_count', 10)}
✏️ Кастомный промпт: {'Да' if settings.get('custom_prompt') else 'Нет'}

Выберите что изменить:"""
        
        await update.message.reply_text(settings_text, reply_markup=reply_markup, parse_mode='Markdown')
    
    async def show_user_stats(self, update: Update):
        """Показать статистику пользователя"""
        user_id = update.effective_user.id
        stats = db_manager.get_user_stats(user_id)
        
        stats_text = f"""📈 **Ваша статистика:**

📰 Всего новостей обработано: {stats['total_news']}
📅 Новостей сегодня: {stats['today_news']}
📆 Дата регистрации: {stats['created_at'][:10]}

🎯 Продолжайте использовать бота для получения актуальных новостей!"""
        
        await update.message.reply_text(stats_text, parse_mode='Markdown')
    
    async def show_help(self, update: Update):
        """Показать справку"""
        help_text = """ℹ️ **Как пользоваться ботом:**

📰 **Получить новости** - получить новости по вашей категории
📊 **Новости крупных изданий** - новости только из крупных источников
🔍 **Поиск новостей** - поиск по ключевым словам
⚙️ **Настройки** - изменить категорию, промпт и другие параметры
📈 **Статистика** - ваша статистика использования

🤖 **Возможности:**
• Персональные настройки категорий новостей
• Кастомные промпты для AI обработки
• История просмотренных новостей
• Поиск по ключевым словам
• Обработка новостей через DeepSeek AI

💡 **Совет:** Настройте свою категорию новостей и промпт в разделе "Настройки" для получения более персонализированного контента."""
        
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def handle_search_query(self, update: Update, query: str):
        try:
            user_id = update.effective_user.id
            logger.info(f"[handle_search_query] user_id={user_id}, query={query}")
            settings = db_manager.get_user_settings(user_id)
            category = settings.get('news_category', 'business') if settings else 'business'
            language = settings.get('language', 'en') if settings else 'en'
            max_news_count = settings.get('max_news_count', 10) if settings else 10
            loading_msg = await update.message.reply_text(f"🔍 Ищу новости по запросу: '{query}'...")
            news_list = news_manager.search_news(user_id, query, limit=max_news_count)
            await loading_msg.delete()
            logger.info(f"[handle_search_query] Найдено новостей: {len(news_list)}")
            if not news_list:
                await update.message.reply_text(f"😕 По запросу '{query}' новости не найдены.")
                return
            news_cache[user_id] = news_list
            keyboard = [
                [InlineKeyboardButton(f"{i + 1}. {news['title'][:50]}...", callback_data=f"news_{i}")]
                for i, news in enumerate(news_list[:10])
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(
                f"🔍 Найдено {len(news_list)} новостей по запросу '{query}':\n\n"
                "Выберите новость для подробного анализа:",
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"[handle_search_query] Ошибка: {e}\n{traceback.format_exc()}")
    
    async def handle_new_prompt(self, update: Update, new_prompt: str):
        """Обработка нового промпта"""
        user_id = update.effective_user.id
        
        # Сохраняем новый промпт
        success = db_manager.update_user_setting(user_id, 'custom_prompt', new_prompt)
        
        if success:
            await update.message.reply_text(
                "✅ Промпт успешно обновлен!\n\n"
                "Теперь AI будет использовать ваш кастомный промпт для обработки новостей."
            )
        else:
            await update.message.reply_text("❌ Ошибка при сохранении промпта.")
    
    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            query = update.callback_query
            await query.answer()
            user_id = update.effective_user.id
            logger.info(f"[button_handler] user_id={user_id}, data={query.data}")
            if query.data.startswith("news_"):
                news_index = int(query.data.split("_")[1])
                await self.send_news_detail(query.message.chat_id, user_id, news_index)
            elif query.data.startswith("page_"):
                page = int(query.data.split("_")[1])
                major_sources_only = "крупных изданий" in query.message.text
                await self.handle_page_navigation(query, user_id, page, major_sources_only)
            elif query.data.startswith("settings_"):
                await self.handle_settings_callback(query, context)
        except Exception as e:
            logger.error(f"[button_handler] Ошибка: {e}\n{traceback.format_exc()}")
    
    async def handle_page_navigation(self, query, user_id: int, page: int, major_sources_only: bool):
        try:
            logger.info(f"[handle_page_navigation] user_id={user_id}, page={page}, major_sources_only={major_sources_only}")
            settings = db_manager.get_user_settings(user_id)
            category = settings.get('news_category', 'business')
            language = settings.get('language', 'en')
            max_news_count = settings.get('max_news_count', 10)
            category_name = settings.get('category_display_name', 'Бизнес и финансы')
            news_list = news_manager.get_news(
                user_id,
                limit=max_news_count,
                major_sources_only=major_sources_only,
                category=category,
                language=language
            )
            if not news_list:
                logger.error(f"[handle_page_navigation] Новости не найдены для user_id={user_id}")
                await query.message.edit_text("😕 Новости не найдены. Попробуйте позже.")
                return
            news_cache[user_id] = news_list
            start_idx = page * POSTS_PER_PAGE
            end_idx = min(start_idx + POSTS_PER_PAGE, len(news_list))
            current_page_news = news_list[start_idx:end_idx]
            keyboard = [
                [InlineKeyboardButton(f"{start_idx + i + 1}. {news['title'][:50]}...", callback_data=f"news_{start_idx + i}")]
                for i, news in enumerate(current_page_news)
            ]
            nav_buttons = []
            if page > 0:
                nav_buttons.append(InlineKeyboardButton("⬅️ Назад", callback_data=f"page_{page-1}"))
            if end_idx < len(news_list):
                nav_buttons.append(InlineKeyboardButton("Вперед ➡️", callback_data=f"page_{page+1}"))
            if nav_buttons:
                keyboard.append(nav_buttons)
            reply_markup = InlineKeyboardMarkup(keyboard)
            total_pages = (len(news_list) + POSTS_PER_PAGE - 1) // POSTS_PER_PAGE
            page_info = f"Страница {page + 1} из {total_pages}\n"
            range_info = f"Новости {start_idx + 1}-{end_idx} из {len(news_list)}"
            await query.message.edit_text(
                text=f"📰 Категория: {category_name}\n\nВыберите новость для подробного анализа:\n\n{page_info}{range_info}",
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.error(f"[handle_page_navigation] Ошибка: {e}\n{traceback.format_exc()}")
    
    async def handle_settings_callback(self, query, context):
        """Обработка настроек через callback"""
        user_id = query.from_user.id
        
        if query.data == "settings_category":
            await self.show_category_selection(query)
        elif query.data == "settings_prompt":
            await query.message.reply_text(
                "✏️ Отправьте новый промпт для AI обработки новостей.\n\n"
                "💡 В промпте можно использовать плейсхолдеры:\n"
                "• {title} - заголовок новости\n"
                "• {description} - описание\n"
                "• {content} - содержание\n"
                "• {source} - источник"
            )
            context.user_data['waiting_for_prompt'] = True
        elif query.data == "settings_language":
            await self.show_language_selection(query)
        elif query.data == "settings_count":
            await self.show_count_selection(query)
        elif query.data.startswith("set_category_"):
            category = query.data.replace("set_category_", "")
            await self.update_user_category(query, user_id, category)
        elif query.data.startswith("set_language_"):
            language = query.data.replace("set_language_", "")
            await self.update_user_language(query, user_id, language)
        elif query.data.startswith("set_count_"):
            count = int(query.data.replace("set_count_", ""))
            await self.update_user_count(query, user_id, count)
    
    async def show_category_selection(self, query):
        """Показать выбор категорий"""
        categories = db_manager.get_available_categories()
        
        keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add(
            KeyboardButton(cat['display_name'])
            for cat in categories
        )
        keyboard.add(KeyboardButton("Назад"))
        
        await query.message.edit_text(
            "📂 Выберите категорию новостей:",
            reply_markup=keyboard
        )
    
    async def show_language_selection(self, query):
        """Показать выбор языка"""
        languages = [
            ("🇺🇸 English", "en"),
            ("🇷🇺 Русский", "ru"),
            ("🇩🇪 Deutsch", "de"),
            ("🇫🇷 Français", "fr"),
            ("🇪🇸 Español", "es")
        ]
        
        keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add(
            KeyboardButton(lang[0])
            for lang in languages
        )
        keyboard.add(KeyboardButton("Назад"))
        
        await query.message.edit_text(
            "🌐 Выберите язык новостей:",
            reply_markup=keyboard
        )
    
    async def show_count_selection(self, query):
        """Показать выбор количества новостей"""
        counts = [5, 10, 15, 20, 30, 50]
        
        keyboard = ReplyKeyboardMarkup(resize_keyboard=True)
        keyboard.add(
            KeyboardButton(f"{count} новостей")
            for count in counts
        )
        keyboard.add(KeyboardButton("Назад"))
        
        await query.message.edit_text(
            "📊 Выберите максимальное количество новостей:",
            reply_markup=keyboard
        )
    
    async def update_user_category(self, query, user_id: int, category: str):
        """Обновить категорию пользователя"""
        success = db_manager.update_user_setting(user_id, 'news_category', category)
        
        if success:
            categories = db_manager.get_available_categories()
            category_name = next((cat['display_name'] for cat in categories if cat['name'] == category), category)
            
            await query.message.edit_text(
                f"✅ Категория изменена на: {category_name}\n\n"
                "Теперь вы будете получать новости из этой категории."
            )
        else:
            await query.message.edit_text("❌ Ошибка при изменении категории.")
    
    async def update_user_language(self, query, user_id: int, language: str):
        """Обновить язык пользователя"""
        success = db_manager.update_user_setting(user_id, 'language', language)
        
        if success:
            await query.message.edit_text(
                f"✅ Язык изменен на: {language}\n\n"
                "Теперь вы будете получать новости на этом языке."
            )
        else:
            await query.message.edit_text("❌ Ошибка при изменении языка.")
    
    async def update_user_count(self, query, user_id: int, count: int):
        """Обновить количество новостей пользователя"""
        success = db_manager.update_user_setting(user_id, 'max_news_count', str(count))
        
        if success:
            await query.message.edit_text(
                f"✅ Максимальное количество новостей изменено на: {count}\n\n"
                "Это количество будет использоваться при загрузке новостей."
            )
        else:
            await query.message.edit_text("❌ Ошибка при изменении количества.")
    
    async def change_category(self, update, context):
        keyboard = [
            [KeyboardButton("Бизнес и финансы")],
            [KeyboardButton("Технологии")],
            [KeyboardButton("Здоровье")],
            [KeyboardButton("Наука")],
            [KeyboardButton("Спорт")],
            [KeyboardButton("Развлечения")],
            [KeyboardButton("Назад")]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        await update.message.reply_text("Выберите новую категорию:", reply_markup=reply_markup)
        context.user_data['waiting_for_category'] = True

    async def change_prompt(self, update, context):
        await update.message.reply_text("Введите новый промпт:")

    async def change_language(self, update, context):
        keyboard = [
            [KeyboardButton("🇺🇸 English")],
            [KeyboardButton("🇷🇺 Русский")],
            [KeyboardButton("🇩🇪 Deutsch")],
            [KeyboardButton("🇫🇷 Français")],
            [KeyboardButton("🇪🇸 Español")],
            [KeyboardButton("Назад")]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        await update.message.reply_text("Выберите язык:", reply_markup=reply_markup)
        context.user_data['waiting_for_language'] = True

    async def change_count(self, update, context):
        await update.message.reply_text("Введите количество новостей:")

    async def go_back(self, update, context):
        user = update.effective_user
        if not user:
            return
        # Главная клавиатура
        keyboard = [
            [KeyboardButton("📰 Получить новости"), KeyboardButton("📊 Новости крупных изданий")],
            [KeyboardButton("⚙️ Настройки"), KeyboardButton("📈 Статистика")],
            [KeyboardButton("🔍 Поиск новостей"), KeyboardButton("ℹ️ Помощь")]
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        settings = db_manager.get_user_settings(user.id)
        category_name = settings.get('category_display_name', 'Бизнес и финансы') if settings else 'Бизнес и финансы'
        await update.message.reply_text(
            f"👋 Главное меню.\n\n"
            f"🎯 Текущая категория: {category_name}\n\n"
            "Выберите действие:",
            reply_markup=reply_markup
        )
        # Сброс всех состояний
        context.user_data.clear()
    
    async def run(self):
        """Запуск бота"""
        global bot_instance
        
        # Создаем приложение
        self.application = Application.builder().token(TELEGRAM_TOKEN).build()
        self.bot = self.application.bot
        bot_instance = self.bot
        
        # Добавляем обработчики
        self.application.add_handler(CommandHandler("start", self.start))
        # Сначала обработчики для кнопок настроек
        self.application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^Изменить категорию новостей$"), self.change_category))
        self.application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^Изменить промпт$"), self.change_prompt))
        self.application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^Изменить язык$"), self.change_language))
        self.application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^Количество новостей$"), self.change_count))
        self.application.add_handler(MessageHandler(filters.TEXT & filters.Regex("^Назад$"), self.go_back))
        # Потом общий обработчик для всех остальных текстовых сообщений
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        self.application.add_handler(CallbackQueryHandler(self.button_handler))
        
        logger.info("Бот запущен...")
        
        # Запускаем бота
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()
        
        try:
            # Держим бота запущенным
            while True:
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
        finally:
            # Корректно завершаем работу
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()

    def translate(self, text, target_lang):
        if target_lang == 'en':
            return text
        try:
            resp = requests.post(
                "https://libretranslate.de/translate",
                json={
                    "q": text,
                    "source": "en",
                    "target": target_lang,
                    "format": "text"
                },
                timeout=10
            )
            if resp.status_code == 200:
                return resp.json().get('translatedText', text)
        except Exception as e:
            logger.error(f"Ошибка перевода: {e}")
        return text

async def main():
    """Главная функция"""
    bot = NewsBot()
    await bot.run()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")

