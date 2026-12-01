# Guía de instalación · SolarCalc Pro (formulario de registro)

## Requisitos
| Requisito | Detalle |
| --- | --- |
| Python | 3.10 o superior ([python.org](https://www.python.org)) |
| Cuenta Turso | Gratis, en [turso.tech](https://turso.tech) |
| Cuenta Gmail | Con verificación en 2 pasos y una *contraseña de aplicación* |
| Dependencias | Se instalan con `requirements.txt` (streamlit, requests) |

## Paso 1 · Instalar la aplicación
**Mac / Linux**
```bash
bash instalar.sh
```
**Windows**: doble clic en `instalar.bat` (o ejecútalo desde la terminal).

**Manual (cualquier sistema)**
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # Windows: copy ...
```

## Paso 2 · Crear la base de datos en Turso
```bash
curl -sSfL https://get.tur.so/install.sh | bash     # Mac/Linux/WSL
turso auth login
turso db create solarcalc
turso db show solarcalc --url                       # copia la URL (libsql://...)
turso db tokens create solarcalc                    # copia el token
```
La tabla `clientes` se crea sola con el primer registro.

## Paso 3 · Contraseña de aplicación de Gmail
1. Activa la verificación en 2 pasos en tu cuenta de Google.
2. Entra a <https://myaccount.google.com/apppasswords>, crea una contraseña llamada "SolarCalc".
3. Copia los 16 caracteres.

## Paso 4 · Configurar los secretos
Edita `.streamlit/secrets.toml`:
```toml
TURSO_DATABASE_URL = "libsql://TU-BASE-TU-USUARIO.turso.io"
TURSO_AUTH_TOKEN   = "token-de-turso"
SMTP_USER          = "josegarjagt@gmail.com"
SMTP_APP_PASSWORD  = "xxxx xxxx xxxx xxxx"
NOTIFY_TO          = "josegarjagt@gmail.com"
SEND_CONFIRMATION_TO_CUSTOMER = false
```
Este archivo es privado: no lo subas a GitHub (el `.gitignore` ya lo excluye).

## Paso 5 · Ejecutar y probar
```bash
streamlit run app.py
```
Se abre en <http://localhost:8501>. Haz un registro de prueba y verifica:
- que llegó el correo a josegarjagt@gmail.com,
- que el dato quedó en Turso: `turso db shell solarcalc "SELECT * FROM clientes;"`

## Paso 6 · Publicar (Streamlit Community Cloud, gratis)
1. Sube la carpeta a un repositorio de GitHub.
2. En <https://share.streamlit.io> → **New app** → elige el repositorio y `app.py`.
3. En **Settings → Secrets** pega el contenido de tu `secrets.toml`.
4. Copia el enlace público y ponlo en la bio y stories de tus redes.

## Solución de problemas
| Síntoma | Causa probable | Solución |
| --- | --- | --- |
| "No pudimos guardar tus datos" | URL o token de Turso incorrectos | Revisa `TURSO_DATABASE_URL` (debe empezar por `libsql://`) y genera un token nuevo |
| No llega el correo, pero sí se guarda | Contraseña de aplicación inválida | Crea una nueva y pégala sin errores; revisa los logs de la app |
| `ModuleNotFoundError` | Entorno virtual sin activar | Activa `.venv` y repite `pip install -r requirements.txt` |
| `streamlit: command not found` | Falta activar el entorno | `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`) |
| Error de secretos | Falta `secrets.toml` | Cópialo desde `secrets.toml.example` y complétalo |
