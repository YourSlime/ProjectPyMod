from sqlalchemy.orm import Session
from sqlalchemy import desc
from . import models, schemas
import uuid
from typing import List, Optional


# CRUD операции для пользователей
def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()


def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()


def create_user(db: Session, user: schemas.UserCreate, hashed_password: str):
    db_user = models.User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


# CRUD операции для сессий
def create_session(db: Session, user_id: Optional[int] = None, title: str = "Новая сессия"):
    session_id = str(uuid.uuid4())
    db_session = models.Session(
        session_id=session_id,
        title=title,
        user_id=user_id
    )
    db.add(db_session)
    db.commit()
    db.refresh(db_session)
    return db_session


def get_session_by_id(db: Session, session_id: int):
    return db.query(models.Session).filter(models.Session.id == session_id).first()


def get_session_by_uuid(db: Session, session_uuid: str):
    return db.query(models.Session).filter(models.Session.session_id == session_uuid).first()


def get_user_sessions(db: Session, user_id: int, skip: int = 0, limit: int = 100):
    return db.query(models.Session).filter(
        models.Session.user_id == user_id
    ).order_by(
        desc(models.Session.created_at)
    ).offset(skip).limit(limit).all()


def delete_session(db: Session, session_id: int):
    db_session = get_session_by_id(db, session_id)
    if db_session:
        db.delete(db_session)
        db.commit()
    return db_session


# CRUD операции для сообщений
def create_message(db: Session, message: schemas.MessageCreate, session_id: int, sender: str):
    db_message = models.Message(
        session_id=session_id,
        sender=sender,
        content=message.content
    )
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    return db_message


def get_session_messages(db: Session, session_id: int, skip: int = 0, limit: int = 100):
    return db.query(models.Message).filter(
        models.Message.session_id == session_id
    ).order_by(
        models.Message.created_at
    ).offset(skip).limit(limit).all()


def get_message_count(db: Session, session_id: int):
    return db.query(models.Message).filter(
        models.Message.session_id == session_id
    ).count()