"""RF11 · Adjuntar evidencia documental (PDF, JPG o PNG de hasta 5 MB) · RNF11."""

import io
from pathlib import Path

import pytest
from sqlalchemy import text

from app.extensions import db
from muestras_evidencia import JPG, PDF, PNG


def _subir(client, headers, registro_id, nombre, contenido):
    return client.post(
        f"/api/registros/{registro_id}/evidencias",
        data={"evidencia": (io.BytesIO(contenido), nombre)},
        headers=headers,
        content_type="multipart/form-data",
    )


@pytest.mark.parametrize(
    ("nombre", "contenido", "mensaje"),
    [
        ("recibo.docx", b"PK\x03\x04", "Solo se aceptan archivos PDF, JPG o PNG."),
        ("recibo.pdf", b"MZ\x90\x00 ejecutable", "El archivo no es un PDF válido."),
        ("foto.png", b"\xff\xd8\xff\xe0", "El archivo no es un PNG válido."),
        ("vacio.pdf", b"", "El archivo está vacío."),
        ("enorme.pdf", b"%PDF-" + b"0" * (5 * 1024 * 1024), "El archivo pesa más de 5 MB."),
    ],
)
def test_rechaza_archivos_invalidos(capturar, nombre, contenido, mensaje):
    r = capturar(archivo=(nombre, contenido))
    assert r.status_code == 422
    assert r.get_json()["errores"]["evidencia"] == mensaje
    assert db.session.execute(text("SELECT COUNT(*) FROM registro_ambiental")).scalar() == 0


def test_peticion_mayor_al_limite_responde_413_en_json(capturar):
    r = capturar(archivo=("gigante.pdf", b"%PDF-" + b"0" * (7 * 1024 * 1024)))
    assert r.status_code == 413
    assert r.get_json()["errores"]["evidencia"] == "El archivo pesa más de 5 MB."


def test_acepta_jpg_y_png(capturar, catalogo):
    assert capturar(archivo=("medidor.jpg", JPG)).status_code == 201
    otra_area = {"areaId": catalogo["areas"]["Biblioteca"]}
    assert capturar(otra_area, archivo=("medidor.PNG", PNG)).status_code == 201


def test_nombre_sin_carpetas(capturar):
    r = capturar(archivo=("../../etc/recibo octubre.pdf", PDF))
    assert r.get_json()["evidencias"][0]["nombre"] == "recibo octubre.pdf"


def test_adjuntar_listar_y_descargar(client, capturar, sesion):
    registro = capturar().get_json()
    capturista = sesion("capturista")

    r = _subir(client, capturista, registro["id"], "memoria.png", PNG)
    assert r.status_code == 201
    assert r.get_json()["formato"] == "png"

    lista = client.get(f"/api/registros/{registro['id']}/evidencias", headers=capturista).get_json()
    assert [e["nombre"] for e in lista] == ["recibo.pdf", "memoria.png"]

    archivo = client.get(lista[0]["url"], headers=sesion("admin"))
    assert archivo.status_code == 200
    assert archivo.mimetype == "application/pdf"
    assert archivo.data == PDF


def test_solo_el_dueno_o_el_admin_adjuntan(client, capturar, sesion):
    registro_id = capturar().get_json()["id"]
    assert _subir(client, sesion("capturista2"), registro_id, "x.pdf", PDF).status_code == 403
    assert _subir(client, sesion("admin"), registro_id, "x.pdf", PDF).status_code == 201
    assert _subir(client, sesion("directivo"), registro_id, "x.pdf", PDF).status_code == 403


def test_no_se_adjunta_en_periodo_cerrado(client, capturar, sesion, periodos):
    registro_id = capturar().get_json()["id"]
    db.session.execute(
        text("UPDATE periodo_registro SET estado = 'CERRADO' WHERE id_periodo = :p"),
        {"p": periodos["abierto"]},
    )
    db.session.commit()
    assert _subir(client, sesion("capturista"), registro_id, "x.pdf", PDF).status_code == 409


def test_maximo_de_evidencias_por_registro(client, capturar, sesion):
    registro_id = capturar().get_json()["id"]  # ya trae 1
    headers = sesion("capturista")
    for _ in range(4):
        assert _subir(client, headers, registro_id, "x.pdf", PDF).status_code == 201
    assert _subir(client, headers, registro_id, "x.pdf", PDF).status_code == 409


def test_archivo_que_no_esta_en_este_servidor(client, capturar, sesion, app, fila):
    registro = capturar().get_json()
    evidencia = fila("SELECT * FROM evidencia_documental WHERE id_registro = :i", i=registro["id"])
    # Como pasa si se subió desde otra máquina: la fila existe, pero el archivo no está aquí
    (Path(app.config["EVIDENCIAS_DIR"]) / evidencia["ruta_almacenamiento"]).unlink()
    r = client.get(registro["evidencias"][0]["url"], headers=sesion("admin"))
    assert r.status_code == 404
    assert "no está disponible" in r.get_json()["mensaje"]


def test_registro_inexistente(client, sesion, catalogo):
    assert client.get("/api/registros/999/evidencias", headers=sesion("admin")).status_code == 404
    assert client.get("/api/evidencias/999/archivo", headers=sesion("admin")).status_code == 404
