from fastapi import WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from sqlalchemy.orm import Session
from jose import JWTError, jwt
import json
import asyncio
from typing import Dict, List
from datetime import datetime

from . import crud, schemas, bot_logic
from .database import get_db
from .config import settings
from .auth import get_current_user


class ConnectionManager:
    """Менеджер WebSocket соединений"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.user_sessions: Dict[str, int] = {}  # websocket_id -> user_id
    
    async def connect(self, websocket: WebSocket, user_id: int):
        """Подключение клиента"""
        await websocket.accept()
        connection_id = id(websocket)
        self.active_connections[connection_id] = websocket
        self.user_sessions[connection_id] = user_id
        return connection_id
    
    def disconnect(self, connection_id: str):
        """Отключение клиента"""
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]
        if connection_id in self.user_sessions:
            del self.user_sessions[connection_id]
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        """Отправка сообщения конкретному клиенту"""
        await websocket.send_text(message)
    
    async def broadcast(self, message: str):
        """Широковещательная рассылка"""
        for connection in self.active_connections.values():
            await connection.send_text(message)


manager = ConnectionManager()


async def authenticate_websocket(token: str, db: Session):
    """Аутентификация WebSocket соединения"""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None
    except JWTError:
        return None
    
    user = crud.get_user_by_username(db, username=username)
    return user


async def websocket_endpoint(
    websocket: WebSocket,
    token: str,
    db: Session = Depends(get_db)
):
    """WebSocket endpoint для чата"""
    # Аутентификация
    user = await authenticate_websocket(token, db)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    # Создаем новую сессию для WebSocket
    session = crud.create_session(db, user_id=user.id, title="WebSocket сессия")
    
    # Подключаем клиента
    connection_id = await manager.connect(websocket, user.id)
    
    try:
        # Отправляем приветственное сообщение
        welcome_msg = {
            "sender": "system",
            "message": f"Добро пожаловать, {user.username}! Вы подключены к чату.",
            "timestamp": datetime.now().isoformat()
        }
        await manager.send_personal_message(
            json.dumps(welcome_msg),
            websocket
        )
        
        # Главный цикл обработки сообщений
        while True:
            # Получаем сообщение от клиента
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # Проверяем тип сообщения
            if message_data.get("type") == "message":
                user_message = message_data.get("data", {}).get("message", "")
                
                if not user_message:
                    continue
                
                # Сохраняем сообщение пользователя
                user_msg_schema = schemas.MessageCreate(content=user_message)
                user_msg = crud.create_message(
                    db, 
                    user_msg_schema, 
                    session.id, 
                    sender="user"
                )
                
                # Отправляем сообщение пользователя обратно
                user_msg_out = {
                    "sender": "user",
                    "message": user_message,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(
                    json.dumps(user_msg_out),
                    websocket
                )
                
                # Имитируем задержку ответа бота
                await asyncio.sleep(0.5)
                
                # Получаем ответ от бота
                bot_response = bot_logic.chat_bot.process_message(user_message)
                
                # Сохраняем ответ бота
                bot_msg_schema = schemas.MessageCreate(content=bot_response)
                bot_msg = crud.create_message(
                    db,
                    bot_msg_schema,
                    session.id,
                    sender="bot"
                )
                
                # Отправляем ответ бота
                bot_msg_out = {
                    "sender": "bot",
                    "message": bot_response,
                    "timestamp": datetime.now().isoformat()
                }
                await manager.send_personal_message(
                    json.dumps(bot_msg_out),
                    websocket
                )
                
            elif message_data.get("type") == "history":
                # Запрашиваем историю
                messages = crud.get_session_messages(db, session.id)
                history = [
                    {
                        "sender": msg.sender,
                        "message": msg.content,
                        "timestamp": msg.created_at.isoformat()
                    }
                    for msg in messages
                ]
                
                history_msg = {
                    "type": "history",
                    "data": {
                        "session_id": session.session_id,
                        "messages": history
                    }
                }
                await manager.send_personal_message(
                    json.dumps(history_msg, default=str),
                    websocket
                )
                
    except WebSocketDisconnect:
        # Клиент отключился
        manager.disconnect(connection_id)
        
    except Exception as e:
        # Обработка ошибок
        error_msg = {
            "sender": "system",
            "message": f"Ошибка: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }
        try:
            await manager.send_personal_message(
                json.dumps(error_msg),
                websocket
            )
        except:
            pass
        manager.disconnect(connection_id)