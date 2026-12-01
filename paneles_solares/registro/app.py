"""SolarCalc Pro · Formulario de registro de clientes (Streamlit + Turso + Gmail)."""
import re
import smtplib
import ssl
import time
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.parse import quote

import requests
import streamlit as st

# ---------------------------------------------------------------- Configuración
st.set_page_config(page_title="SolarCalc Pro · Cotiza tu diseño solar", page_icon="☀️", layout="centered")

WHATSAPP = "573205511091"  # 320 551 1091
DEFAULT_NOTIFY_TO = "josegarjagt@gmail.com"
COOLDOWN_SECONDS = 20

CSS = """
<style>
#MainMenu, footer, header {visibility:hidden;}
.block-container {max-width: 680px; padding-top: 1.5rem;}
.hero {background: linear-gradient(160deg,#0B2545,#13315C); color:#fff; border-radius:20px; padding:28px 30px; margin-bottom:18px;}
.hero .brand {font-weight:800; letter-spacing:3px; font-size:15px;}
.hero .brand b {color:#F9A826;}
.hero h1 {font-size:30px; line-height:1.15; margin:14px 0 8px; color:#fff; padding:0;}
.hero h1 span {color:#F9A826;}
.hero p {margin:0; opacity:.9; font-size:16px;}
div[data-testid="stFormSubmitButton"] button {background:#F9A826; color:#0B2545; font-weight:800; border:0; border-radius:999px; padding:.6rem 1.6rem;}
div[data-testid="stFormSubmitButton"] button:hover {background:#FFC857; color:#0B2545;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

st.markdown(
    """
<div class="hero">
  <div class="brand">☀ SOLARCALC <b>PRO</b></div>
  <h1>Diseño fotovoltaico <span>antes de 24 horas</span></h1>
  <p>Planos, memorias de cálculo y presupuesto de obra bajo norma RETIE.
  Deja tus datos y te contactamos por WhatsApp.</p>
</div>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- Turso (HTTP API)
def _turso_base_url() -> str:
    url = st.secrets["TURSO_DATABASE_URL"].strip()
    return url.replace("libsql://", "https://", 1).rstrip("/")


def _arg(value):
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "integer", "value": str(int(value))}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    return {"type": "text", "value": str(value)}


def turso_execute(sql: str, args: tuple = ()) -> None:
    """Ejecuta una sentencia en Turso usando su API HTTP (sin dependencias nativas)."""
    payload = {
        "requests": [
            {"type": "execute", "stmt": {"sql": sql, "args": [_arg(a) for a in args]}},
            {"type": "close"},
        ]
    }
    resp = requests.post(
        f"{_turso_base_url()}/v2/pipeline",
        json=payload,
        headers={"Authorization": f"Bearer {st.secrets['TURSO_AUTH_TOKEN']}"},
        timeout=15,
    )
    resp.raise_for_status()
    result = resp.json()["results"][0]
    if result.get("type") == "error":
        raise RuntimeError(result["error"].get("message", "Error en Turso"))


@st.cache_resource(show_spinner=False)
def init_db() -> bool:
    turso_execute(
        """
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            correo TEXT NOT NULL,
            celular TEXT NOT NULL,
            sistema TEXT,
            mensaje TEXT,
            acepta_datos INTEGER NOT NULL DEFAULT 1,
            creado_en TEXT NOT NULL
        )
        """
    )
    return True


def save_lead(lead: dict) -> None:
    turso_execute(
        "INSERT INTO clientes (nombre, correo, celular, sistema, mensaje, acepta_datos, creado_en) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            lead["nombre"],
            lead["correo"],
            lead["celular"],
            lead["sistema"] or None,
            lead["mensaje"] or None,
            1,
            lead["creado_en"],
        ),
    )


# ---------------------------------------------------------------- Correo (Gmail SMTP)
def _send(msg: EmailMessage) -> None:
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context, timeout=20) as server:
        server.login(st.secrets["SMTP_USER"], st.secrets["SMTP_APP_PASSWORD"])
        server.send_message(msg)


def notify_owner(lead: dict) -> None:
    to = st.secrets.get("NOTIFY_TO", DEFAULT_NOTIFY_TO)
    msg = EmailMessage()
    msg["Subject"] = f"☀️ Nuevo cliente SolarCalc Pro: {lead['nombre']}"
    msg["From"] = f"SolarCalc Pro <{st.secrets['SMTP_USER']}>"
    msg["To"] = to
    msg["Reply-To"] = lead["correo"]
    msg.set_content(
        "Nuevo registro desde el formulario de SolarCalc Pro\n"
        "----------------------------------------------\n"
        f"Nombre:  {lead['nombre']}\n"
        f"Celular: {lead['celular']}\n"
        f"Correo:  {lead['correo']}\n"
        f"Sistema de interés: {lead['sistema'] or 'Por definir'}\n"
        f"Mensaje: {lead['mensaje'] or '—'}\n"
        f"Fecha (UTC): {lead['creado_en']}\n\n"
        f"Responder por WhatsApp: https://wa.me/57{lead['celular']}\n"
    )
    _send(msg)


def confirm_customer(lead: dict) -> None:
    msg = EmailMessage()
    msg["Subject"] = "Recibimos tus datos · SolarCalc Pro"
    msg["From"] = f"SolarCalc Pro <{st.secrets['SMTP_USER']}>"
    msg["To"] = lead["correo"]
    msg.set_content(
        f"Hola {lead['nombre'].split()[0]},\n\n"
        "Gracias por tu interés en SolarCalc Pro. Diseñamos sistemas fotovoltaicos ON-GRID, "
        "OFF-GRID e HÍBRIDOS bajo norma RETIE, con entrega antes de 24 horas.\n\n"
        "Te escribiremos pronto por WhatsApp. Si quieres adelantar, envíanos tu recibo de energía "
        "al 320 551 1091.\n\nJosé A. García · SolarCalc Pro\n"
    )
    _send(msg)


# ---------------------------------------------------------------- Validación
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("57") and len(digits) == 12:
        digits = digits[2:]
    return digits


def validate(nombre: str, correo: str, celular: str, acepta: bool) -> list[str]:
    errors = []
    if len(nombre.strip()) < 3:
        errors.append("Escribe tu nombre completo.")
    if not EMAIL_RE.match(correo.strip()):
        errors.append("Revisa tu correo electrónico.")
    phone = normalize_phone(celular)
    if not (len(phone) == 10 and phone.startswith("3")):
        errors.append("El celular debe tener 10 dígitos y empezar por 3 (ej. 3001234567).")
    if not acepta:
        errors.append("Debes autorizar el tratamiento de tus datos para continuar.")
    return errors


# ---------------------------------------------------------------- Interfaz
if st.session_state.get("registrado"):
    lead = st.session_state["registrado"]
    st.success(f"¡Gracias, {lead['nombre'].split()[0]}! Recibimos tus datos y te contactaremos muy pronto.")
    texto = quote("Hola, me registré en el formulario de SolarCalc Pro y quiero cotizar un diseño solar.")
    st.link_button("💬 Escríbenos ahora por WhatsApp", f"https://wa.me/{WHATSAPP}?text={texto}")
    if st.button("Registrar otra persona"):
        del st.session_state["registrado"]
        st.rerun()
    st.stop()

with st.form("registro", clear_on_submit=False):
    nombre = st.text_input("Nombre completo *", max_chars=80, placeholder="Ej: Ana María Rojas")
    celular = st.text_input("Celular (WhatsApp) *", max_chars=20, placeholder="Ej: 3001234567")
    correo = st.text_input("Correo electrónico *", max_chars=120, placeholder="tucorreo@ejemplo.com")
    sistema = st.selectbox(
        "¿Qué sistema te interesa?",
        ["Aún no lo sé", "ON-GRID (conectado a la red)", "OFF-GRID (con baterías)", "HÍBRIDO (red + baterías)"],
    )
    mensaje = st.text_area("Cuéntanos tu proyecto (opcional)", max_chars=500, height=90,
                           placeholder="Ej: pago $400.000 de luz al mes, casa de 2 pisos en Medellín")
    acepta = st.checkbox(
        "Autorizo el tratamiento de mis datos personales para ser contactado por SolarCalc Pro (Ley 1581 de 2012). *"
    )
    enviar = st.form_submit_button("Quiero mi cotización")

st.caption("Tarifas de diseño desde $50.000 COP · Entrega antes de 24 horas · RETIE")

if enviar:
    ahora = time.time()
    if ahora - st.session_state.get("ultimo_envio", 0) < COOLDOWN_SECONDS:
        st.warning("Espera unos segundos antes de enviar de nuevo.")
        st.stop()

    errores = validate(nombre, correo, celular, acepta)
    if errores:
        for e in errores:
            st.error(e)
        st.stop()

    lead = {
        "nombre": " ".join(nombre.split()),
        "correo": correo.strip().lower(),
        "celular": normalize_phone(celular),
        "sistema": "" if sistema.startswith("Aún") else sistema.split(" ")[0],
        "mensaje": mensaje.strip(),
        "creado_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }

    # 1) Guardar en Turso (si falla, no se confirma al cliente)
    try:
        with st.spinner("Guardando tus datos..."):
            init_db()
            save_lead(lead)
    except Exception as exc:  # noqa: BLE001
        st.error("No pudimos guardar tus datos en este momento. Escríbenos por WhatsApp al 320 551 1091.")
        print(f"[ERROR] Turso: {exc}")
        st.stop()

    st.session_state["ultimo_envio"] = ahora

    # 2) Notificar por correo (si falla, el registro ya quedó guardado)
    try:
        notify_owner(lead)
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] Correo al propietario: {exc}")

    # 3) Confirmación opcional al cliente
    if st.secrets.get("SEND_CONFIRMATION_TO_CUSTOMER", False):
        try:
            confirm_customer(lead)
        except Exception as exc:  # noqa: BLE001
            print(f"[ERROR] Correo al cliente: {exc}")

    st.session_state["registrado"] = lead
    st.rerun()
