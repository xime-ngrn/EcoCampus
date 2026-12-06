"""Configuración de producción en Railway: variables obligatorias, volumen y dominio público."""

import logging
import os

import pytest

from app import config, create_app
from app.config import TestConfig

VARIABLES = (
    "RAILWAY_ENVIRONMENT_ID",
    "RAILWAY_ENVIRONMENT_NAME",
    "RAILWAY_ENVIRONMENT",
    "RAILWAY_VOLUME_MOUNT_PATH",
    "RAILWAY_PUBLIC_DOMAIN",
    "DATABASE_URL",
    "SECRET_KEY",
    "EVIDENCIAS_DIR",
)


@pytest.fixture
def entorno(monkeypatch):
    """Entorno limpio (sin el .env local); `entorno.setenv` agrega lo que pida cada prueba."""
    for nombre in VARIABLES:
        monkeypatch.delenv(nombre, raising=False)
    return monkeypatch


@pytest.fixture
def railway(entorno):
    entorno.setenv("RAILWAY_ENVIRONMENT_NAME", "production")
    return entorno


@pytest.mark.parametrize("valor", [None, ""])
def test_en_railway_sin_database_url_el_arranque_se_detiene(railway, valor):
    if valor is not None:
        railway.setenv("DATABASE_URL", valor)
    with pytest.raises(RuntimeError, match=r"DATABASE_URL.*\$\{\{Postgres\.DATABASE_URL\}\}"):
        config._database_url()


def test_en_railway_sin_secret_key_el_arranque_se_detiene(railway):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        config._secret_key()


def test_en_desarrollo_hay_valores_por_defecto(entorno):
    assert config._database_url() == "sqlite:///ecocampus.db"
    assert config._secret_key() == "dev-inseguro-cambiar"


def test_la_url_de_railway_usa_psycopg(railway):
    railway.setenv("DATABASE_URL", "postgresql://u:p@postgres.railway.internal:5432/railway")
    assert config._database_url() == "postgresql+psycopg://u:p@postgres.railway.internal:5432/railway"


def test_evidencias_en_el_volumen_de_railway(railway):
    railway.setenv("RAILWAY_VOLUME_MOUNT_PATH", "/data")
    assert config._carpeta_evidencias() == os.path.join("/data", "evidencias")
    railway.setenv("EVIDENCIAS_DIR", "/otra/carpeta")
    assert config._carpeta_evidencias() == "/otra/carpeta"


def test_sin_volumen_las_evidencias_quedan_en_instance(entorno):
    assert config._carpeta_evidencias() == os.path.join(config.BACKEND_DIR, "instance", "evidencias")


def test_url_publica_desde_el_dominio_de_railway(railway):
    assert config._url_publica() is None
    railway.setenv("RAILWAY_PUBLIC_DOMAIN", "ecocampus.up.railway.app")
    assert config._url_publica() == "https://ecocampus.up.railway.app"


def test_avisa_en_el_log_si_las_evidencias_no_tienen_volumen(caplog):
    class SinVolumen(TestConfig):
        EVIDENCIAS_SIN_VOLUMEN = True
        EVIDENCIAS_DIR = "/app/instance/evidencias"

    with caplog.at_level(logging.WARNING):
        create_app(SinVolumen)
    assert "Conecta un volumen" in caplog.text
