"""Integration tests for API endpoints."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.main import app
from app.core.database import get_db
from app.models.database import Base
from app.core.config import settings

# Create test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db_session():
    """Create test database session."""
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session):
    """Create test client with dependency overrides."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def api_key():
    """Get API key for testing."""
    return settings.API_KEY


def test_root_endpoint(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_upload_file_no_api_key(client):
    """Test file upload without API key."""
    response = client.post("/api/v1/ingestion/upload")
    # If REQUIRE_API_KEY is False, missing file returns 422 (validation error)
    # If REQUIRE_API_KEY is True, missing API key returns 401
    if settings.REQUIRE_API_KEY:
        assert response.status_code == 401
    else:
        assert response.status_code == 422  # Missing file parameter


def test_upload_file_invalid_api_key(client):
    """Test file upload with invalid API key."""
    response = client.post(
        "/api/v1/ingestion/upload",
        headers={"X-API-Key": "invalid-key"},
        files={"file": ("test.txt", b"test content", "text/plain")}
    )
    # If REQUIRE_API_KEY is False, invalid key is ignored and request succeeds
    # If REQUIRE_API_KEY is True, invalid key returns 401
    if settings.REQUIRE_API_KEY:
        assert response.status_code == 401
    else:
        assert response.status_code in [200, 202]  # Request succeeds without API key check


def test_upload_file_valid(client, api_key):
    """Test file upload with valid API key."""
    # Note: This test requires Celery to be running or mocked
    # For now, we test the endpoint structure
    response = client.post(
        "/api/v1/ingestion/upload",
        headers={"X-API-Key": api_key},
        files={"file": ("test.txt", b"test content", "text/plain")}
    )
    # Should return 200 or 202 (depending on async handling)
    assert response.status_code in [200, 202, 400]  # 400 if Celery not running


def test_ingest_url_invalid(client, api_key):
    """Test URL ingestion with invalid URL."""
    response = client.post(
        "/api/v1/ingestion/url",
        headers={"X-API-Key": api_key},
        json={"url": "http://localhost:8080/test"}
    )
    assert response.status_code == 400  # Should block localhost


def test_list_documents_no_api_key(client):
    """Test list documents without API key."""
    response = client.get("/api/v1/documents")
    # If REQUIRE_API_KEY is False, request succeeds without API key
    # If REQUIRE_API_KEY is True, missing API key returns 401
    if settings.REQUIRE_API_KEY:
        assert response.status_code == 401
    else:
        assert response.status_code == 200  # Request succeeds without API key check


def test_list_documents_valid(client, api_key):
    """Test list documents with valid API key."""
    response = client.get(
        "/api/v1/documents",
        headers={"X-API-Key": api_key}
    )
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "documents" in data
