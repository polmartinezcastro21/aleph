import pytest
from fastapi.testclient import TestClient

from app import auth
from app.db import get_session
from app.main import app
from app.models import User

# Contraseñas inventadas solo para estos tests.
GOOD = "Prueba-de-test-123"


def test_huella_de_contrasena():
    h = auth.hash_password(GOOD)
    assert GOOD not in h and h.startswith("scrypt$")
    assert auth.verify_password(GOOD, h)
    assert not auth.verify_password("otra-Cosa-123", h)
    assert auth.hash_password(GOOD) != h  # cada huella lleva su propia sal
    assert not auth.verify_password(GOOD, None)


def test_contrasenas_debiles():
    assert auth.password_problem("corta") is not None
    assert auth.password_problem("todominusculas123") is not None
    assert auth.password_problem(GOOD) is None


def test_freno_de_intentos():
    t = auth.LoginThrottle(limit=3, window=60)
    for _ in range(3):
        assert not t.blocked("ip")
        t.fail("ip")
    assert t.blocked("ip")
    t.reset("ip")
    assert not t.blocked("ip")


@pytest.fixture
def client(session):
    # Base de datos vacía de usuarios para estos tests (dentro de la transacción del test).
    session.query(User).delete()
    session.flush()
    app.dependency_overrides[get_session] = lambda: session
    auth.throttle.reset("testclient")
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.real_auth
def test_sin_sesion_la_api_esta_cerrada(client):
    assert client.get("/api/health").status_code == 200  # esta sí, para comprobar el estado
    assert client.get("/api/portfolios").status_code == 401
    assert client.get("/api/analysis/screener").status_code == 401


@pytest.mark.real_auth
def test_configurar_entrar_y_salir(client, session):
    session.add(User(name="Pol"))  # el usuario que ya existía, con sus carteras
    session.flush()
    assert client.get("/api/auth/status").json()["setup_required"] is True

    r = client.post(
        "/api/auth/setup", json={"name": "Pol", "email": "Pol@Ejemplo.com", "password": GOOD}
    )
    assert r.status_code == 200 and r.json()["email"] == "pol@ejemplo.com"
    assert session.query(User).count() == 1  # se reutiliza el usuario existente
    assert client.get("/api/portfolios").status_code == 200  # la cookie ya da acceso

    # Ya configurado: no se puede volver a "configurar" para robar la cuenta.
    again = client.post("/api/auth/setup", json={"name": "X", "email": "x@x.es", "password": GOOD})
    assert again.status_code == 409

    client.post("/api/auth/logout")
    assert client.get("/api/portfolios").status_code == 401

    assert (
        client.post(
            "/api/auth/login", json={"email": "pol@ejemplo.com", "password": "Mal-Contra-123"}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login", json={"email": "POL@ejemplo.com", "password": GOOD}
        ).status_code
        == 200
    )
    assert client.get("/api/auth/status").json()["user"]["name"] == "Pol"


@pytest.mark.real_auth
def test_contrasena_debil_y_registro_cerrado(client):
    r = client.post("/api/auth/setup", json={"name": "A", "email": "a@a.es", "password": "corta"})
    assert r.status_code == 422
    r = client.post("/api/auth/register", json={"name": "B", "email": "b@b.es", "password": GOOD})
    assert r.status_code == 403  # registro cerrado por defecto


@pytest.mark.real_auth
def test_demasiados_intentos(client, session):
    for _ in range(auth.throttle.limit):
        client.post("/api/auth/login", json={"email": "nadie@x.es", "password": "Algo-1234567"})
    r = client.post("/api/auth/login", json={"email": "nadie@x.es", "password": "Algo-1234567"})
    assert r.status_code == 429
    auth.throttle.reset("testclient")


@pytest.mark.real_auth
def test_entrar_con_google(client, session, monkeypatch):
    from app.api import auth as auth_api
    from app.config import settings

    monkeypatch.setattr(settings, "google_client_id", None)
    assert client.post("/api/auth/google", json={"credential": "x" * 30}).status_code == 404
    monkeypatch.setattr(settings, "google_client_id", "cliente.apps.googleusercontent.com")
    assert client.get("/api/auth/status").json()["google_client_id"].startswith("cliente")

    def fake_verify(credential):
        if credential != "b" * 30:
            raise ValueError("firma no válida")
        return {"sub": "1234567890", "email": "Pol@Gmail.com", "email_verified": True,
                "name": "Pol"}  # fmt: skip

    monkeypatch.setattr(auth_api, "verify_google", fake_verify)
    assert client.post("/api/auth/google", json={"credential": "a" * 30}).status_code == 401
    r = client.post("/api/auth/google", json={"credential": "b" * 30})
    assert r.status_code == 200, r.text
    assert r.json()["email"] == "pol@gmail.com"
    # Ya configurada: no se puede volver a "reclamar" la cuenta con la pantalla inicial.
    assert client.get("/api/auth/status").json()["setup_required"] is False
    assert client.get("/api/portfolios").status_code == 200


@pytest.mark.real_auth
def test_entrar_como_invitado_sin_cuenta(client, session):
    session.add(User(name="Pol"))  # el dueño aún no ha creado su contraseña
    session.flush()
    assert client.get("/api/auth/status").json()["guest_enabled"] is True
    r = client.post("/api/auth/guest")
    assert r.status_code == 200 and r.json()["name"] == "Invitado"
    assert client.get("/api/portfolios").status_code == 200  # ya está dentro
    # Sus datos van aparte: crear la primera cuenta no se queda con el invitado.
    client.post("/api/auth/logout")
    body = {"name": "Pol", "email": "pol@ejemplo.com", "password": GOOD}
    assert client.post("/api/auth/setup", json=body).json()["name"] == "Pol"
    guest = session.query(User).filter_by(email="invitado@aleph.local").one()
    assert guest.password_hash is None and guest.name == "Invitado"
    # Volver a entrar como invitado usa el mismo usuario invitado.
    client.post("/api/auth/logout")
    assert client.post("/api/auth/guest").json()["id"] == guest.id
