import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db
from app import crud
from app.auth import get_password_hash


# Тестовая база данных
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Фикстура для тестовой БД
@pytest.fixture(scope="function")
def db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
    Base.metadata.drop_all(bind=engine)


# Фикстура для тестового клиента
@pytest.fixture(scope="function")
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            db.close()
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# Тестовые данные
TEST_USER = {
    "username": "testuser",
    "email": "test@example.com",
    "password": "testpass123"
}

TEST_MESSAGE = {
    "message": "Привет, бот!"
}


class TestAuth:
    """Тесты аутентификации"""
    
    def test_register_user(self, client):
        """Тест регистрации пользователя"""
        response = client.post("/auth/register", json=TEST_USER)
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == TEST_USER["username"]
        assert data["email"] == TEST_USER["email"]
        assert "id" in data
    
    def test_register_duplicate_username(self, client, db):
        """Тест регистрации с существующим именем"""
        # Создаем пользователя
        hashed_password = get_password_hash(TEST_USER["password"])
        from app.schemas import UserCreate
        user = UserCreate(**TEST_USER)
        crud.create_user(db, user, hashed_password)
        
        # Пытаемся создать еще одного с тем же именем
        response = client.post("/auth/register", json=TEST_USER)
        assert response.status_code == 400
    
    def test_login_user(self, client, db):
        """Тест авторизации пользователя"""
        # Сначала регистрируем
        client.post("/auth/register", json=TEST_USER)
        
        # Пытаемся авторизоваться
        login_data = {
            "username": TEST_USER["username"],
            "password": TEST_USER["password"]
        }
        response = client.post("/auth/login", json=login_data)
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_login_wrong_password(self, client, db):
        """Тест авторизации с неверным паролем"""
        # Сначала регистрируем
        client.post("/auth/register", json=TEST_USER)
        
        # Пытаемся авторизоваться с неверным паролем
        login_data = {
            "username": TEST_USER["username"],
            "password": "wrongpassword"
        }
        response = client.post("/auth/login", json=login_data)
        assert response.status_code == 401


class TestChat:
    """Тесты чата"""
    
    def test_create_session(self, client, db):
        """Тест создания сессии"""
        # Регистрируем и авторизуемся
        client.post("/auth/register", json=TEST_USER)
        login_response = client.post("/auth/login", json={
            "username": TEST_USER["username"],
            "password": TEST_USER["password"]
        })
        token = login_response.json()["access_token"]
        
        # Создаем сессию
        headers = {"Authorization": f"Bearer {token}"}
        response = client.post("/chat/session", json={"title": "Тестовая сессия"}, headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        assert data["title"] == "Тестовая сессия"
    
    def test_send_message(self, client, db):
        """Тест отправки сообщения"""
        # Регистрируем и авторизуемся
        client.post("/auth/register", json=TEST_USER)
        login_response = client.post("/auth/login", json={
            "username": TEST_USER["username"],
            "password": TEST_USER["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Создаем сессию
        session_response = client.post("/chat/session", json={}, headers=headers)
        session_id = session_response.json()["id"]
        
        # Отправляем сообщение
        response = client.post(
            f"/chat/message?session_id={session_id}",
            json=TEST_MESSAGE,
            headers=headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert len(data["response"]) > 0
    
    def test_get_history(self, client, db):
        """Тест получения истории"""
        # Регистрируем и авторизуемся
        client.post("/auth/register", json=TEST_USER)
        login_response = client.post("/auth/login", json={
            "username": TEST_USER["username"],
            "password": TEST_USER["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Создаем сессию
        session_response = client.post("/chat/session", json={}, headers=headers)
        session_id = session_response.json()["id"]
        
        # Отправляем сообщение
        client.post(
            f"/chat/message?session_id={session_id}",
            json=TEST_MESSAGE,
            headers=headers
        )
        
        # Получаем историю
        response = client.get(f"/chat/history/{session_id}", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert "session" in data
        assert "messages" in data
        assert len(data["messages"]) == 2  # Сообщение пользователя + ответ бота
    
    def test_get_nonexistent_session(self, client, db):
        """Тест получения несуществующей сессии"""
        # Регистрируем и авторизуемся
        client.post("/auth/register", json=TEST_USER)
        login_response = client.post("/auth/login", json={
            "username": TEST_USER["username"],
            "password": TEST_USER["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Пытаемся получить несуществующую сессию
        response = client.get("/chat/history/999", headers=headers)
        assert response.status_code == 404


class TestValidation:
    """Тесты валидации"""
    
    def test_empty_message(self, client, db):
        """Тест отправки пустого сообщения"""
        # Регистрируем и авторизуемся
        client.post("/auth/register", json=TEST_USER)
        login_response = client.post("/auth/login", json={
            "username": TEST_USER["username"],
            "password": TEST_USER["password"]
        })
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Создаем сессию
        session_response = client.post("/chat/session", json={}, headers=headers)
        session_id = session_response.json()["id"]
        
        # Пытаемся отправить пустое сообщение
        response = client.post(
            f"/chat/message?session_id={session_id}",
            json={"message": ""},
            headers=headers
        )
        assert response.status_code == 422  # Ошибка валидации
    
    def test_short_password(self, client):
        """Тест регистрации с коротким паролем"""
        user_data = {
            "username": "shortpass",
            "email": "short@example.com",
            "password": "123"
        }
        response = client.post("/auth/register", json=user_data)
        assert response.status_code == 422  # Ошибка валидации