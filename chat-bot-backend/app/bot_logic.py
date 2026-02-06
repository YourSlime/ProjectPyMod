from typing import Dict, List
import re
from datetime import datetime
from .config import settings


class ChatBot:
    """Класс для логики чат-бота"""
    
    def __init__(self):
        self.name = settings.BOT_NAME
        self.default_response = settings.BOT_DEFAULT_RESPONSE
        
        # База знаний бота
        self.knowledge_base = {
            "привет": [
                "Привет! Я {bot_name}. Чем могу помочь?",
                "Здравствуйте! Как ваши дела?",
                "Приветствую! Готов ответить на ваши вопросы."
            ],
            "как дела": [
                "У меня все отлично! А у вас?",
                "Все хорошо, спасибо! Чем могу помочь?",
                "Прекрасно! Готов помогать вам."
            ],
            "спасибо": [
                "Пожалуйста! Обращайтесь, если будут вопросы.",
                "Всегда рад помочь!",
                "Не за что! Удачи!"
            ],
            "пока": [
                "До свидания! Возвращайтесь снова.",
                "Всего хорошего!",
                "Пока! Было приятно пообщаться."
            ],
            "помощь": [
                "Я могу помочь с:\n• Вопросами по проекту\n• Техническими проблемами\n• Общими вопросами",
                "Мои возможности:\n• Отвечать на вопросы\n• Сохранять историю диалога\n• Работать 24/7",
                "Просто задайте вопрос, и я постараюсь помочь!"
            ],
            "проект": [
                "Это проект чат-бота поддержки с:\n• FastAPI backend\n• WebSocket поддержкой\n• JWT аутентификацией\n• SQLite базой данных",
                "Проект включает:\n• Регистрацию и авторизацию\n• Историю сообщений\n• WebSocket соединения\n• Автоматические тесты",
                "Технологии проекта: FastAPI, SQLAlchemy, Pydantic, WebSocket, JWT"
            ],
            "технологии": [
                "Используемые технологии:\n• FastAPI - фреймворк\n• SQLAlchemy - ORM\n• Pydantic - валидация\n• WebSocket - real-time\n• JWT - аутентификация",
                "Backend на FastAPI с:\n• Асинхронными endpoint\n• Миграциями Alembic\n• CRUD операциями\n• Обработкой ошибок"
            ],
            "api": [
                "Доступные эндпоинты:\n• POST /auth/register - регистрация\n• POST /auth/login - авторизация\n• POST /chat/message - отправка сообщения\n• GET /chat/history/{id} - история\n• POST /chat/session - новая сессия\n• WebSocket /ws/chat - real-time чат",
                "API включает:\n• RESTful endpoints\n• WebSocket соединения\n• JWT аутентификацию\n• Валидацию данных"
            ],
            "база данных": [
                "Используется SQLite с моделями:\n• User - пользователи\n• Session - сессии чата\n• Message - сообщения\n\nМиграции через Alembic",
                "Структура БД:\n• users (id, username, email, password)\n• sessions (id, session_id, user_id)\n• messages (id, session_id, sender, content)"
            ],
            "тестирование": [
                "Проект включает тесты:\n• Создание сессии\n• Отправка сообщений\n• Получение истории\n• Аутентификация",
                "Используется pytest для:\n• Unit тестов\n• Интеграционных тестов\n• Тестов с фикстурами"
            ]
        }
        
        # Ключевые слова для категорий
        self.keywords = {
            "привет": ["привет", "здравствуй", "добрый", "hello", "hi"],
            "как дела": ["как дела", "как ты", "настроение"],
            "спасибо": ["спасибо", "благодарю", "thanks"],
            "пока": ["пока", "до свидания", "прощай", "bye"],
            "помощь": ["помощь", "помоги", "help", "поддержка"],
            "проект": ["проект", "задание", "аттестация"],
            "технологии": ["технологии", "техно", "стек", "тех"],
            "api": ["api", "эндпоинт", "endpoint", "маршрут"],
            "база данных": ["база", "бд", "database", "sql", "данные"],
            "тестирование": ["тест", "тестирование", "pytest"]
        }
    
    def process_message(self, user_message: str) -> str:
        """Обработка сообщения пользователя"""
        message_lower = user_message.lower().strip()
        
        # Поиск по ключевым словам
        for category, responses in self.knowledge_base.items():
            keywords = self.keywords.get(category, [])
            for keyword in keywords:
                if keyword in message_lower:
                    import random
                    response_template = random.choice(responses)
                    return response_template.format(bot_name=self.name)
        
        # Дефолтный ответ
        return self.default_response
    
    def get_bot_info(self) -> Dict:
        """Получение информации о боте"""
        return {
            "name": self.name,
            "responses_count": sum(len(responses) for responses in self.knowledge_base.values()),
            "keywords_count": len(self.keywords),
            "default_response": self.default_response
        }


# Создаем экземпляр бота
chat_bot = ChatBot()