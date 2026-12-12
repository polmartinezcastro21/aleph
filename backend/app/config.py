"""Configuración de la app, leída del archivo .env de la raíz del proyecto."""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    database_url: str
    frontend_origin: str = "http://localhost:5173"
    # ¿Se pueden crear cuentas nuevas? En local, con una sola persona, no hace falta.
    allow_registration: bool = False
    # Entrar como invitado, sin cuenta: datos propios y separados de los tuyos.
    allow_guest: bool = True
    # Mientras Aleph está abierta, cada cuántos minutos busca noticias y pone al día a quien sale
    # en ellas (0 = desactivado).
    live_update_minutes: int = 60
    # Cookies solo por HTTPS: activarlo si la app se publica en internet.
    secure_cookies: bool = False
    # Demo pública: se entra con un botón (sin contraseña) a un usuario con datos inventados.
    demo_mode: bool = False
    # Carpeta con la web compilada (npm run build). Si existe, la API la sirve en "/".
    static_dir: str | None = None
    # Base de datos de la demo publicada: si está, la actualización diaria le copia los datos
    # de mercado (Yahoo no deja descargarlos desde la nube). Solo en el .env de este PC.
    demo_database_url: str | None = None
    # Inicio de sesión con Google: el "ID de cliente" de Google Cloud (no es secreto).
    google_client_id: str | None = None
    # Dónde se guarda el Excel que se actualiza solo (por defecto, Documentos\Aleph).
    excel_path: str | None = None
    # Conexión con el banco (Enable Banking, PSD2). El ID de la aplicación no es secreto; la
    # clave privada es un archivo .pem que solo está en este ordenador (aquí va su ruta).
    enable_banking_app_id: str | None = None
    enable_banking_key_path: str | None = None
    # Enable Banking exige https: el banco vuelve a esta página puente y ella a localhost.
    bank_redirect_url: str = "https://polmartinezcastro21.github.io/aleph/banco/"
    # Servidor de avisos en el móvil (ntfy). El público es gratis y sin cuenta.
    ntfy_server: str = "https://ntfy.sh"
    # Carpeta vigilada: los extractos que se descarguen aquí se importan solos.
    watch_dir: str | None = None

    @field_validator("database_url", "demo_database_url")
    @classmethod
    def _psycopg(cls, url: str | None) -> str | None:
        # Los servicios en la nube dan "postgres://..." o "postgresql://...": se usa psycopg 3.
        for prefix in ("postgres://", "postgresql://"):
            if url and url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url


settings = Settings()
