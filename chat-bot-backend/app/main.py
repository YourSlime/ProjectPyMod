from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
import logging
from typing import List

from . import crud, schemas, models, bot_logic
from .database import engine, Base, get_db
from .auth import (
    authenticate_user, 
    create_access_token, 
    get_current_active_user,
    get_password_hash
)
from .config import settings
from .websocket import websocket_endpoint

# Создаем таблицы в БД
Base.metadata.create_all(bind=engine)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Создаем приложение FastAPI
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене укажите конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Схема для аутентификации
security = HTTPBearer()


# Middleware для логирования запросов
@app.middleware("http")
async def log_requests(request, call_next):
    logger.info(f"Запрос: {request.method} {request.url}")
    response = await call_next(request)
    logger.info(f"Ответ: {response.status_code}")
    return response


# Роуты для аутентификации
@app.post("/auth/register", response_model=schemas.UserResponse)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    """Регистрация нового пользователя"""
    # Проверяем, существует ли пользователь
    db_user = crud.get_user_by_username(db, username=user.username)
    if db_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким именем уже существует"
        )
    
    db_user_email = crud.get_user_by_email(db, email=user.email)
    if db_user_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким email уже существует"
        )
    
    # Хэшируем пароль
    hashed_password = get_password_hash(user.password)
    
    # Создаем пользователя
    return crud.create_user(db, user, hashed_password)


@app.post("/auth/login", response_model=schemas.Token)
def login(user: schemas.UserLogin, db: Session = Depends(get_db)):
    """Авторизация пользователя"""
    # Аутентификация
    authenticated_user = authenticate_user(db, user.username, user.password)
    if not authenticated_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Создаем токен
    access_token = create_access_token(data={"sub": authenticated_user.username})
    return {"access_token": access_token, "token_type": "bearer"}


# Роуты для работы с чатом
@app.post("/chat/session", response_model=schemas.SessionResponse)
def create_chat_session(
    session: schemas.SessionCreate,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Создание новой сессии чата"""
    db_session = crud.create_session(db, user_id=current_user.id, title=session.title)
    
    # Добавляем счетчик сообщений
    session_response = schemas.SessionResponse.from_orm(db_session)
    session_response.message_count = crud.get_message_count(db, db_session.id)
    
    return session_response


@app.get("/chat/sessions", response_model=List[schemas.SessionResponse])
def get_user_sessions(
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение списка сессий пользователя"""
    sessions = crud.get_user_sessions(db, current_user.id, skip=skip, limit=limit)
    
    # Добавляем счетчики сообщений
    result = []
    for session in sessions:
        session_response = schemas.SessionResponse.from_orm(session)
        session_response.message_count = crud.get_message_count(db, session.id)
        result.append(session_response)
    
    return result


@app.post("/chat/message", response_model=schemas.BotResponse)
def send_message(
    request: schemas.BotRequest,
    session_id: int,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Отправка сообщения и получение ответа бота"""
    # Проверяем существование сессии
    db_session = crud.get_session_by_id(db, session_id)
    if not db_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Сессия не найдена"
        )
    
    # Проверяем принадлежность сессии пользователю
    if db_session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет доступа к этой сессии"
        )
    
    # Сохраняем сообщение пользователя
    user_msg_schema = schemas.MessageCreate(content=request.message)
    user_msg = crud.create_message(db, user_msg_schema, session_id, sender="user")
    
    # Получаем ответ от бота
    bot_response_text = bot_logic.chat_bot.process_message(request.message)
    
    # Сохраняем ответ бота
    bot_msg_schema = schemas.MessageCreate(content=bot_response_text)
    bot_msg = crud.create_message(db, bot_msg_schema, session_id, sender="bot")
    
    return {"response": bot_response_text}


@app.get("/chat/history/{session_id}", response_model=schemas.ChatHistory)
def get_chat_history(
    session_id: int,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Получение истории диалога"""
    # Проверяем существование сессии
    db_session = crud.get_session_by_id(db, session_id)
    if not db_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Сессия не найдена"
        )
    
    # Проверяем принадлежность сессии пользователю
    if db_session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нет доступа к этой сессии"
        )
    
    # Получаем сообщения
    messages = crud.get_session_messages(db, session_id)
    
    # Создаем ответ
    session_response = schemas.SessionResponse.from_orm(db_session)
    session_response.message_count = len(messages)
    
    return schemas.ChatHistory(
        session=session_response,
        messages=messages
    )


# WebSocket endpoint
app.add_websocket_route("/ws/chat", websocket_endpoint)


# Информационные роуты
@app.get("/")
def read_root():
    """Корневой endpoint"""
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "redoc": "/redoc"
    }


@app.get("/bot/info")
def get_bot_info():
    """Получение информации о боте"""
    return bot_logic.chat_bot.get_bot_info()


@app.get("/health")
def health_check():
    """Проверка здоровья приложения"""
    return {"status": "healthy"}


# Обработка ошибок
from fastapi.responses import JSONResponse

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    logger.error(f"HTTP ошибка: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error(f"Неожиданная ошибка: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Внутренняя ошибка сервера"},
    )