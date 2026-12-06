from app import create_app
from app.config import TestConfig


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_health_db(client):
    res = client.get("/api/health/db")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"
    assert res.get_json()["motor"] == "sqlite"


def test_health_db_sin_conexion():
    class SinBase(TestConfig):
        SQLALCHEMY_DATABASE_URI = "postgresql+psycopg://nadie:nada@127.0.0.1:1/ninguna?connect_timeout=2"

    res = create_app(SinBase).test_client().get("/api/health/db")
    assert res.status_code == 503
    assert res.get_json() == {"mensaje": "No se pudo conectar a la base de datos."}
