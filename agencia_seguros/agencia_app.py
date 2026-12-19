import hmac, io, re, smtplib, sqlite3, textwrap, time
from urllib.parse import quote
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st
import db_conn

st.set_page_config(page_title="Agente de Seguros JAGT - 3205511091 WhatsApp", page_icon="🛡️", layout="wide")

NEGOCIO = "Agente de Seguros"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=Inconsolata:wght@400;600;700&display=swap');
:root{--bg:#050b1a;--card:#0d1f3c;--card2:#0a1628;--cyan:#00d4ff;--green:#00ff88;--red:#ff4757;
  --yellow:#ffd32a;--purple:#a29bfe;--text:#e2e8f0;--dim:#94a3b8;--border:rgba(0,212,255,.2)}
.stApp{background:linear-gradient(135deg,var(--bg),#091428 50%,var(--bg));color:var(--text)}
.stApp,h1,h2,h3,p,label,button,input,textarea{font-family:'Syne',sans-serif!important}
#MainMenu,footer,.stDeployButton{display:none!important}
header[data-testid="stHeader"]{background:transparent}
section[data-testid="stSidebar"]{background:rgba(5,11,26,.97);border-right:1px solid var(--border)}
div.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"] button{
  min-height:48px;border-radius:14px;border:1.5px solid var(--border);color:var(--text);
  background:linear-gradient(135deg,var(--card),var(--card2));text-transform:uppercase;
  letter-spacing:1px;font-weight:700;transition:border-color .2s,box-shadow .2s}
div.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stFormSubmitButton"] button:hover{
  border-color:var(--cyan);color:var(--cyan);box-shadow:0 0 24px rgba(0,212,255,.35)}
div.stButton>button[kind="primary"]{background:linear-gradient(135deg,#0a3d62,#1a5276);
  border-color:var(--cyan);color:var(--cyan)}
section[data-testid="stSidebar"] div.stButton>button{justify-content:flex-start;padding-left:18px}
[data-testid="stForm"],[data-testid="stDataFrame"]{border:1px solid var(--border);border-radius:16px}
[data-testid="stForm"]{background:rgba(13,31,60,.55)}
.main-header{text-align:center;padding:8px 0 18px}
.main-logo{font-size:clamp(28px,5vw,46px);font-weight:800;line-height:1.1;
  background:linear-gradient(90deg,var(--cyan),var(--green));-webkit-background-clip:text;
  -webkit-text-fill-color:transparent}
.main-tagline{color:var(--dim);letter-spacing:3px;text-transform:uppercase;font-size:13px;margin-top:6px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin-bottom:18px}
.kpi-card{background:var(--card);border:1px solid var(--border);border-top:3px solid var(--c);
  border-radius:16px;padding:20px;text-align:center}
.kpi-value{font-family:'Inconsolata',monospace;font-size:34px;font-weight:700;color:var(--c);line-height:1}
.kpi-label{font-size:11px;color:var(--dim);letter-spacing:2px;text-transform:uppercase;margin-top:8px}
.stTabs [data-baseweb="tab-list"]{background:var(--card);border-radius:12px;padding:4px;gap:4px}
.stTabs [data-baseweb="tab"]{border-radius:8px;padding:0 16px;color:var(--dim)}
.stTabs [aria-selected="true"]{background:rgba(0,212,255,.15);color:var(--cyan)}

[data-testid="stWidgetLabel"] p,
[data-testid="stRadio"] label p,
[data-testid="stCheckbox"] label p,
.stApp h1, .stApp h2, .stApp h3 {
  color: #e2e8f0 !important;
}
.stApp textarea,.stApp input{color:#e2e8f0!important;-webkit-text-fill-color:#e2e8f0!important;
  caret-color:#00d4ff;background-color:#0a1628!important}
.stApp textarea::placeholder,.stApp input::placeholder{color:#94a3b8!important;-webkit-text-fill-color:#94a3b8!important}
</style>
""", unsafe_allow_html=True)

def encabezado(subtitulo):
    st.markdown(f'<div class="main-header"><div class="main-logo">🛡️ {NEGOCIO}</div>'
                f'<div class="main-tagline">{subtitulo}</div></div>', unsafe_allow_html=True)

def kpis(items):
    st.markdown('<div class="kpis">' + "".join(
        f'<div class="kpi-card" style="--c:var(--{c})"><div class="kpi-value">{v}</div>'
        f'<div class="kpi-label">{t}</div></div>' for t, v, c in items) + '</div>',
        unsafe_allow_html=True)

RAMOS = ["Autos", "SOAT", "Vida", "Salud", "Hogar", "Incendio", "Accidentes", "Exequial",
         "Responsabilidad civil", "Cumplimiento", "Transporte", "Pyme / Empresarial",
         "ARL", "Viajes", "Mascotas", "Otro"]
ETAPAS = ["Prospecto", "Contactado", "Cotizado", "Cliente", "Inactivo"]
ESTADOS = ["Vigente", "En trámite", "Renovada", "Vencida", "Cancelada"]
CANALES = ["Llamada", "WhatsApp", "Correo", "Visita", "Reunión", "Siniestro"]
MAX_MB = 5

def hoy():
    return datetime.now(ZoneInfo("America/Bogota")).date()

def q(sql, params=()):
    conn = db_conn.connect()
    conn.row_factory = sqlite3.Row
    return [dict(r) for r in conn.execute(sql, params).fetchall()]

def run(sql, params=()):
    return db_conn.connect().execute(sql, params).lastrowid

@st.cache_resource
def crear_tablas():
    for ddl in (
        """seg_clientes(id INTEGER PRIMARY KEY, identificacion TEXT UNIQUE NOT NULL,
           nombre TEXT NOT NULL, telefono TEXT, email TEXT, direccion TEXT,
           nacimiento TEXT, etapa TEXT, notas TEXT)""",
        """seg_polizas(id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL,
           numero TEXT NOT NULL, aseguradora TEXT NOT NULL, ramo TEXT, inicio TEXT,
           fin TEXT, prima REAL, comision REAL, estado TEXT, detalle TEXT,
           UNIQUE(aseguradora, numero, inicio))""",
        """seg_seguimientos(id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL,
           fecha TEXT, canal TEXT, nota TEXT, proxima TEXT, hecho INTEGER DEFAULT 0,
           operador TEXT)""",
        """seg_documentos(id INTEGER PRIMARY KEY, cliente_id INTEGER NOT NULL,
           nombre TEXT, mime TEXT, contenido BLOB, fecha TEXT, operador TEXT)""",
        """seg_correos(id INTEGER PRIMARY KEY, cliente_id INTEGER, fecha TEXT,
           destino TEXT, asunto TEXT, cuerpo TEXT, operador TEXT)""",
        """seg_solicitudes(id INTEGER PRIMARY KEY, fecha TEXT, tipo TEXT, producto TEXT,
           identificacion TEXT, nombre TEXT, telefono TEXT, email TEXT, mensaje TEXT,
           estado TEXT, aviso INTEGER DEFAULT 0)""",
        """seg_solicitud_docs(id INTEGER PRIMARY KEY, solicitud_id INTEGER NOT NULL,
           nombre TEXT, mime TEXT, contenido BLOB)""",
        """seg_aseguradoras(id INTEGER PRIMARY KEY, nombre TEXT UNIQUE NOT NULL,
           email TEXT, whatsapp TEXT)""",
        """seg_envios(id INTEGER PRIMARY KEY, solicitud_id INTEGER NOT NULL, fecha TEXT,
           canal TEXT, aseguradora TEXT, destino TEXT, mensaje TEXT, adjuntos INTEGER,
           operador TEXT)""",
    ):
        run("CREATE TABLE IF NOT EXISTS " + ddl)

MAX_ARCHIVOS = 5
TIPOS = {"pdf": ("application/pdf", b"%PDF"), "jpg": ("image/jpeg", b"\xff\xd8"),
         "jpeg": ("image/jpeg", b"\xff\xd8"), "png": ("image/png", b"\x89PNG"),
         "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK")}

def revisar_archivos(archivos):
    """Devuelve (lista de (nombre, mime, bytes), mensaje de error)."""
    if len(archivos) > MAX_ARCHIVOS:
        return [], f"Puedes adjuntar máximo {MAX_ARCHIVOS} archivos."
    if sum(a.size for a in archivos) > 15 * 1024 * 1024:
        return [], "Los archivos no pueden sumar más de 15 MB."
    listos = []
    for a in archivos:
        mime, firma = TIPOS.get(a.name.rsplit(".", 1)[-1].lower(), ("", None))
        datos = a.getvalue()
        if firma is None or not datos.startswith(firma) or a.size > MAX_MB * 1024 * 1024:
            return [], f"{a.name}: formato no válido o supera {MAX_MB} MB."
        listos.append((re.sub(r"[^\w. ()-]", "_", a.name)[-100:], mime, datos))
    return listos, ""

def avisar_agencia(d, adjuntos=()):
    cfg = st.secrets["emails"]
    m = EmailMessage()
    m["From"] = cfg["smtp_user"]
    m["To"] = cfg.get("agencia", cfg["smtp_user"])
    m["Reply-To"] = d["email"]
    m["Subject"] = f"Nueva solicitud de {d['tipo'].lower()}: {d['producto']}"
    m.set_content("\n".join(f"{k.capitalize()}: {v}" for k, v in d.items() if k != "estado"))
    for nombre, mime, datos in adjuntos:
        tipo, sub = mime.split("/", 1)
        m.add_attachment(datos, maintype=tipo, subtype=sub, filename=nombre)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(cfg["smtp_user"], cfg["smtp_password"])
        s.send_message(m)

def portal_cliente():
    """Formulario público: solo escribe; nunca muestra datos guardados."""
    if st.session_state.pop("enviada", False):
        st.success("Recibimos tu solicitud. Un asesor te contactará pronto.")
        if st.session_state.pop("fallidos", 0):
            st.warning("Algunos archivos no se pudieron guardar; tu asesor te los pedirá de nuevo.")
    n = st.session_state.get("num_envio", 0)
    with st.form("publico"):
        tipo = st.radio("¿Qué necesitas?", ["Cotización", "Información"], horizontal=True, key=f"pub_tipo{n}")
        producto = st.selectbox("Producto", RAMOS, key=f"pub_producto{n}")
        nombre = st.text_input("Nombre completo o razón social", max_chars=120, key=f"pub_nombre{n}")
        ident = st.text_input("Cédula / NIT", max_chars=20, key=f"pub_ident{n}")
        tel = st.text_input("Teléfono", max_chars=20, key=f"pub_tel{n}")
        email = st.text_input("Correo", max_chars=120, key=f"pub_email{n}")
        mensaje = st.text_area("Cuéntanos qué quieres asegurar", max_chars=1500, key=f"pub_mensaje{n}")
        archivos = st.file_uploader(
            f"Adjunta documentos: cédula, tarjeta de propiedad, póliza actual, etc. "
            f"(máximo {MAX_ARCHIVOS} archivos de {MAX_MB} MB, 15 MB en total)",
            type=list(TIPOS), accept_multiple_files=True, key=f"pub_archivos{n}")
        acepta = st.checkbox("Autorizo el tratamiento de mis datos personales para atender esta solicitud", key=f"pub_acepta{n}")
        enviar = st.form_submit_button("Enviar solicitud", use_container_width=True)
    if not enviar:
        return
    nombre, ident, tel, email = (x.strip() for x in (nombre, ident, tel, email))
    adjuntos, error = revisar_archivos(archivos or [])
    if error:
        st.error(error)
    elif not (nombre and ident and tel and re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", email)):
        st.error("Completa nombre, identificación, teléfono y un correo válido.")
    elif not acepta:
        st.error("Debes autorizar el tratamiento de datos.")
    elif time.time() - st.session_state.get("ultimo_envio", 0) < 60:
        st.warning("Espera un minuto antes de enviar otra solicitud.")
    else:
        d = {"fecha": str(hoy()), "tipo": tipo, "producto": producto, "identificacion": ident,
             "nombre": nombre, "telefono": tel, "email": email, "mensaje": mensaje, "estado": "Nueva"}
        id_ = run(f"INSERT INTO seg_solicitudes({','.join(d)}) VALUES({','.join('?' * len(d))})",
                  list(d.values()))
        fallidos = 0
        for doc in adjuntos:
            try:
                run("INSERT INTO seg_solicitud_docs(solicitud_id,nombre,mime,contenido) VALUES(?,?,?,?)",
                    [id_, *doc])
            except Exception as e:
                fallidos += 1
                print("Adjunto no guardado:", e)
        st.session_state.fallidos = fallidos
        # Inscribe al prospecto sin modificar ni revelar clientes ya existentes
        run("""INSERT OR IGNORE INTO seg_clientes(identificacion,nombre,telefono,email,etapa)
               VALUES(?,?,?,?,'Prospecto')""", [ident, nombre, tel, email])
        try:
            avisar_agencia(d, adjuntos)
            run("UPDATE seg_solicitudes SET aviso=1 WHERE id=?", [id_])
        except Exception as e:
            print("Aviso de solicitud no enviado:", e)
        st.session_state.ultimo_envio = time.time()
        st.session_state.enviada = True
        st.session_state.num_envio = n + 1
        st.rerun()

EMAIL_OK = r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+"

def registrar_envio(sol, canal, aseg, destino, mensaje, n_adj):
    guardar("seg_envios", {"solicitud_id": sol["id"], "fecha": str(hoy()), "canal": canal,
        "aseguradora": aseg, "destino": destino, "mensaje": mensaje, "adjuntos": n_adj,
        "operador": st.session_state.op})
    run("UPDATE seg_solicitudes SET estado='En gestión' WHERE id=? AND estado='Nueva'", [sol["id"]])
    st.session_state.envio_ok = True
    st.rerun()

def correo_aseguradora(destino, asunto, cuerpo, adjuntos):
    cfg = st.secrets["emails"]
    m = EmailMessage()
    m["From"], m["To"] = cfg["smtp_user"], destino
    m["Reply-To"] = cfg.get("agencia", cfg["smtp_user"])
    m["Subject"] = " ".join(asunto.split())
    m.set_content(cuerpo)
    for nombre, mime, datos in adjuntos:
        tipo, sub = mime.split("/", 1)
        m.add_attachment(datos, maintype=tipo, subtype=sub, filename=nombre)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as srv:
        srv.login(cfg["smtp_user"], cfg["smtp_password"])
        srv.send_message(m)

def cotizar_aseguradora(sol):
    st.subheader("Solicitar cotización a una aseguradora")
    if st.session_state.pop("envio_ok", False):
        st.success("Envío registrado en el historial de la solicitud.")
    cat = {a["id"]: a for a in q("SELECT * FROM seg_aseguradoras ORDER BY nombre")}
    with st.expander("➕ Administrar aseguradoras"):
        with st.form("aseg", clear_on_submit=True):
            n = st.text_input("Nombre de la aseguradora")
            e = st.text_input("Correo de cotizaciones")
            w = st.text_input("WhatsApp con indicativo (ej. 573001234567)")
            if st.form_submit_button("Guardar aseguradora") and n.strip():
                if guardar("seg_aseguradoras", {"nombre": n.strip(), "email": e.strip(),
                                                "whatsapp": re.sub(r"\D", "", w)}):
                    st.rerun()
        if cat:
            x = st.selectbox("Aseguradora a quitar", list(cat), format_func=lambda x: cat[x]["nombre"])
            eliminar(f"aseg{x}", "Eliminar aseguradora", [("DELETE FROM seg_aseguradoras WHERE id=?", [x])])
    if not cat:
        st.info("Agrega al menos una aseguradora para poder enviar la solicitud.")
        return
    k = sol["id"]
    a = cat[st.selectbox("Aseguradora", list(cat), format_func=lambda x: cat[x]["nombre"], key=f"as{k}")]
    docs = {d["id"]: d["nombre"] for d in q("SELECT id,nombre FROM seg_solicitud_docs WHERE solicitud_id=?", [k])}
    sel = st.multiselect("Documentos a enviar", list(docs), default=list(docs),
                         format_func=docs.get, key=f"adj{k}_{a['id']}")
    canal = st.radio("Canal", ["Correo", "WhatsApp"], horizontal=True, key=f"can{k}")
    texto = (f"Cordial saludo,\n\nSolicitamos cotización de {sol['producto']} para el siguiente cliente:\n"
             f"- Nombre: {sol['nombre']}\n- Identificación: {sol['identificacion']}\n"
             f"- Teléfono: {sol['telefono']}\n- Correo: {sol['email']}\n"
             f"- Detalle: {sol['mensaje'] or 'Sin detalle adicional'}\n"
             f"- Documentos adjuntos: {len(sel)}\n\nQuedamos atentos a su respuesta.\n"
             f"{st.session_state.op}")
    msg = st.text_area("Mensaje", texto, height=260, key=f"msg{k}_{a['id']}_{canal}")
    if canal == "Correo":
        destino = st.text_input("Correo destino", a["email"] or "", key=f"dest{k}_{a['id']}").strip()
        if st.button("Enviar correo y guardar", key=f"env{k}"):
            if not re.fullmatch(EMAIL_OK, destino):
                st.error("Indica un correo de destino válido.")
            else:
                try:
                    adj = [tuple(r.values()) for i in sel for r in
                           q("SELECT nombre,mime,contenido FROM seg_solicitud_docs WHERE id=?", [i])]
                    correo_aseguradora(destino, f"Solicitud de cotización {sol['producto']} - {sol['nombre']}", msg, adj)
                except Exception as e:
                    st.error(f"No se pudo enviar el correo. Detalle: {e}")
                else:
                    registrar_envio(sol, "Correo", a["nombre"], destino, msg, len(sel))
    else:
        tel = re.sub(r"\D", "", st.text_input("WhatsApp destino", a["whatsapp"] or "", key=f"tel{k}_{a['id']}"))
        tel = "57" + tel if len(tel) == 10 else tel
        st.link_button("1) Abrir WhatsApp con el mensaje", f"https://wa.me/{tel}?text={quote(msg[:1800])}",
                       disabled=len(tel) < 11)
        st.caption("WhatsApp no permite adjuntar archivos desde un enlace: descarga los documentos "
                   "de arriba y adjúntalos en el chat.")
        if st.button("2) Registrar envío realizado", key=f"reg{k}", disabled=len(tel) < 11):
            registrar_envio(sol, "WhatsApp", a["nombre"], tel, msg, len(sel))
    hist = q("""SELECT fecha,canal,aseguradora,destino,adjuntos,operador FROM seg_envios
                WHERE solicitud_id=? ORDER BY id DESC""", [k])
    st.markdown("**Envíos a aseguradoras**")
    tabla(hist, "Aún no se ha enviado a ninguna aseguradora.")

def solicitudes():
    filas = q("SELECT * FROM seg_solicitudes ORDER BY id DESC")
    tabla(filas, "Aún no hay solicitudes.", "solicitudes.csv")
    if not filas:
        return
    st.caption("La columna aviso en 0 indica que el correo al agente no salió.")
    por_id = {f["id"]: f for f in filas}
    i = st.selectbox("Gestionar", list(por_id), format_func=lambda i:
                     f"#{i} {por_id[i]['nombre']} · {por_id[i]['producto']}")
    estados = ["Nueva", "En gestión", "Cerrada"]
    estado = st.selectbox("Estado", estados, estados.index(por_id[i]["estado"]), key=f"est{i}")
    docs = q("SELECT id,nombre FROM seg_solicitud_docs WHERE solicitud_id=?", [i])
    st.markdown(f"**Documentos adjuntos: {len(docs)}**")
    if docs:
        nombres = {x["id"]: x["nombre"] for x in docs}
        j = st.selectbox("Documento", list(nombres), format_func=nombres.get, key=f"sd{i}")
        x = q("SELECT * FROM seg_solicitud_docs WHERE id=?", [j])[0]
        st.download_button("Descargar adjunto", x["contenido"], x["nombre"], x["mime"])
    if st.button("Actualizar estado"):
        run("UPDATE seg_solicitudes SET estado=? WHERE id=?", [estado, i])
        st.rerun()
    st.divider()
    cotizar_aseguradora(por_id[i])
    eliminar(f"sol{i}", "Eliminar solicitud y sus adjuntos",
             [("DELETE FROM seg_envios WHERE solicitud_id=?", [i]),
              ("DELETE FROM seg_solicitud_docs WHERE solicitud_id=?", [i]),
              ("DELETE FROM seg_solicitudes WHERE id=?", [i])])

TARIFAS_ANIO = 2026
TARIFAS_FUENTE = "Superintendencia Financiera de Colombia, tarifas máximas del SOAT 2026 (Circular Externa 022 de 2025)"
OTRA = "Otra (taxi, bus, servicio público, etc.)"
C1, C2, C3 = "Menos de 1.500 c.c.", "Entre 1.500 y 2.500 c.c.", "Más de 2.500 c.c."
# Valor total en COP. Tupla = (menos de 10 años, 10 o más años). None = lo cotiza un asesor.
# Al salir las tarifas del año siguiente, actualiza TARIFAS_ANIO, TARIFAS_FUENTE y estos valores.
TARIFAS = {
    "Ciclomotor": {"Único": 124100},
    "Moto": {"Menos de 100 c.c.": 256200, "Entre 100 y 200 c.c.": 343300, "Más de 200 c.c.": 761400},
    "Motocarro, tricimoto o cuadriciclo": {"Único": 386900},
    "Automóvil familiar": {C1: (447300, 592900), C2: (544700, 677400), C3: (636000, 754300)},
    "Campero o camioneta": {C1: (792800, 953000), C2: (946600, 1121400), C3: (1110300, 1274000)},
    "Vehículo de 6 o más pasajeros": {"Menos de 2.500 c.c.": (797300, 1017700),
                                      "2.500 c.c. o más": (1067300, 1281600)},
    "Auto de negocio": {C1: (281600, 352000), C2: (350000, 432400), C3: (451400, None)},
    "Oficial especial": {C1: 999500, C2: 1260200, C3: 1510600},
    "Carga o mixto": {"Menos de 5 toneladas": 888400, "Entre 5 y 15 toneladas": 1282800,
                      "Más de 15 toneladas": 1621900},
}

def pesos(v):
    return "$ " + f"{v:,.0f}".replace(",", ".")

def valor_soat(clase, rango, modelo):
    t = TARIFAS[clase][rango]
    return t[1 if hoy().year - modelo >= 10 else 0] if isinstance(t, tuple) else t

def cotizacion_pdf(c):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    p = canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    p.setFillColorRGB(.02, .04, .10); p.rect(0, h - 95, w, 95, fill=1, stroke=0)
    p.setFillColorRGB(0, .83, 1); p.setFont("Helvetica-Bold", 22); p.drawString(40, h - 48, NEGOCIO)
    p.setFillColorRGB(1, 1, 1); p.setFont("Helvetica", 11)
    p.drawString(40, h - 72, f"Cotización SOAT {TARIFAS_ANIO}  |  N.° {c['numero']}  |  {c['fecha']}")
    y = h - 135
    for k, v in [("Cliente", c["nombre"]), ("Identificación", c["ident"]), ("Placa", c["placa"]),
                 ("Clase de vehículo", c["clase"]), ("Cilindraje / capacidad", c["rango"]),
                 ("Modelo", c["modelo"]), ("SOAT actual vence", c["venc"])]:
        p.setFillColorRGB(.35, .35, .35); p.setFont("Helvetica", 10); p.drawString(40, y, k.upper())
        p.setFillColorRGB(0, 0, 0); p.setFont("Helvetica-Bold", 12); p.drawString(210, y, str(v)[:55])
        y -= 26
    y -= 10
    p.setFillColorRGB(.91, .95, .95); p.roundRect(40, y - 62, w - 80, 78, 10, fill=1, stroke=0)
    p.setFillColorRGB(.3, .3, .3); p.setFont("Helvetica", 11); p.drawString(58, y - 8, f"Valor total del SOAT {TARIFAS_ANIO}")
    p.setFillColorRGB(0, .35, .4); p.setFont("Helvetica-Bold", 30); p.drawString(58, y - 48, pesos(c["valor"]))
    y -= 110
    notas = [f"Valor según la tarifa máxima oficial: {TARIFAS_FUENTE}.",
             "El valor incluye la tarifa del RUNT y la contribución a la ADRES.",
             "La aseguradora puede cobrar un valor igual o inferior; el valor final se confirma al expedir.",
             "Cotización informativa: no es una póliza ni garantiza cobertura. Sujeta a verificación "
             "de los datos del vehículo en el RUNT.",
             f"Para expedir necesitamos: cédula del propietario y tarjeta de propiedad. "
             f"Tarifas vigentes durante {TARIFAS_ANIO}."]
    p.setFillColorRGB(.25, .25, .25); p.setFont("Helvetica", 9.5)
    for n in notas:
        for i, linea in enumerate(textwrap.wrap(n, 95)):
            p.drawString(40 if i == 0 else 52, y, ("• " if i == 0 else "") + linea); y -= 14
        y -= 4
    p.save()
    return buf.getvalue()

def soat_portal():
    st.markdown(f"Calcula el valor de tu SOAT con las **tarifas oficiales {TARIFAS_ANIO}** y descarga tu cotización.")
    if hoy().year > TARIFAS_ANIO:
        st.warning(f"Estas son las tarifas {TARIFAS_ANIO}. Un asesor confirmará el valor vigente.")
    cot = st.session_state.get("soat_cot")
    if cot:
        st.success("Tu cotización está lista y un asesor te contactará para ayudarte a expedir el SOAT.")
        if cot["pdf"]:
            st.download_button("⬇️ Descargar cotización (PDF)", cot["pdf"],
                               f"cotizacion_soat_{cot['placa']}.pdf", "application/pdf")
        else:
            st.info("No pudimos generar el PDF; tu asesor te enviará la cotización.")
    a, b = st.columns(2)
    clase = a.selectbox("Clase de vehículo", [*TARIFAS, OTRA], key="soat_clase")
    if clase == OTRA:
        st.info("Taxis, buses, servicio público y otras categorías los cotiza un asesor. "
                "Usa la pestaña de cotización general y elige el producto SOAT.")
        return
    opciones = list(TARIFAS[clase])
    rango = opciones[0] if len(opciones) == 1 else b.selectbox(
        "Capacidad" if clase == "Carga o mixto" else "Cilindraje", opciones, key=f"soat_r_{clase}")
    modelo = int(a.number_input("Año del modelo", 1970, hoy().year + 1, hoy().year - 3, key="soat_modelo"))
    valor = valor_soat(clase, rango, modelo)
    if valor is None:
        st.info("Para esta combinación un asesor te dará el valor exacto. Déjanos tus datos en la pestaña de cotización general.")
        return
    kpis([(f"SOAT {TARIFAS_ANIO}", pesos(valor), "green"),
          ("Antigüedad", "10 o más años" if hoy().year - modelo >= 10 else "Menos de 10 años", "cyan")])
    st.caption(f"Fuente: {TARIFAS_FUENTE}. Para expedir necesitas la cédula del propietario y la tarjeta de propiedad.")
    n = st.session_state.get("soat_n", 0)
    with st.form(f"soat_form{n}"):
        st.markdown("**Tus datos, para descargar la cotización**")
        placa = st.text_input("Placa", max_chars=7, key=f"sp{n}")
        nombre = st.text_input("Nombre completo del propietario", max_chars=120, key=f"sn{n}")
        ident = st.text_input("Cédula / NIT", max_chars=20, key=f"si{n}")
        tel = st.text_input("Celular", max_chars=20, key=f"st{n}")
        email = st.text_input("Correo", max_chars=120, key=f"se{n}")
        venc = st.date_input("Vencimiento de tu SOAT actual (opcional)", None, key=f"sv{n}")
        archivos = st.file_uploader("Cédula y tarjeta de propiedad (opcional, agiliza la expedición)",
                                    type=list(TIPOS), accept_multiple_files=True, key=f"sa{n}")
        acepta = st.checkbox("Autorizo el tratamiento de mis datos personales para atender esta solicitud", key=f"sc{n}")
        enviar = st.form_submit_button("Generar cotización", use_container_width=True)
    if not enviar:
        return
    placa = re.sub(r"[\s-]", "", placa).upper()
    nombre, ident, tel, email = (x.strip() for x in (nombre, ident, tel, email))
    adjuntos, error = revisar_archivos(archivos or [])
    if error:
        st.error(error)
    elif not re.fullmatch(r"[A-Z]{3}\d{2}[A-Z\d]", placa):
        st.error("Escribe una placa válida, por ejemplo ABC123 o ABC12D.")
    elif not (nombre and ident and tel and re.fullmatch(EMAIL_OK, email)):
        st.error("Completa nombre, identificación, celular y un correo válido.")
    elif not acepta:
        st.error("Debes autorizar el tratamiento de datos.")
    elif time.time() - st.session_state.get("ultimo_soat", 0) < 30:
        st.warning("Espera unos segundos antes de generar otra cotización.")
    else:
        detalle = (f"Placa: {placa}\nClase: {clase}\nCilindraje o capacidad: {rango}\nModelo: {modelo}\n"
                   f"Valor cotizado SOAT {TARIFAS_ANIO}: {pesos(valor)}\n"
                   f"SOAT actual vence: {venc or 'No indicado'}")
        d = {"fecha": str(hoy()), "tipo": "Cotización", "producto": "SOAT", "identificacion": ident,
             "nombre": nombre, "telefono": tel, "email": email, "mensaje": detalle, "estado": "Nueva"}
        id_ = run(f"INSERT INTO seg_solicitudes({','.join(d)}) VALUES({','.join('?' * len(d))})", list(d.values()))
        for doc in adjuntos:
            try:
                run("INSERT INTO seg_solicitud_docs(solicitud_id,nombre,mime,contenido) VALUES(?,?,?,?)", [id_, *doc])
            except Exception as e:
                print("Adjunto SOAT no guardado:", e)
        run("""INSERT OR IGNORE INTO seg_clientes(identificacion,nombre,telefono,email,etapa)
               VALUES(?,?,?,?,'Prospecto')""", [ident, nombre, tel, email])
        try:
            avisar_agencia(d, adjuntos)
            run("UPDATE seg_solicitudes SET aviso=1 WHERE id=?", [id_])
        except Exception as e:
            print("Aviso SOAT no enviado:", e)
        c = {"numero": id_, "fecha": hoy().strftime("%d/%m/%Y"), "nombre": nombre, "ident": ident,
             "placa": placa, "clase": clase, "rango": rango, "modelo": modelo, "valor": valor,
             "venc": venc.strftime("%d/%m/%Y") if venc else "No indicado"}
        try:
            c["pdf"] = cotizacion_pdf(c)
        except Exception as e:
            print("PDF SOAT no generado:", e)
            c["pdf"] = None
        st.session_state.soat_cot = c
        st.session_state.ultimo_soat = time.time()
        st.session_state.soat_n = n + 1
        st.rerun()

RUNT_URL = "https://www.runt.gov.co"
RUNT_VEHICULO = "https://portalpublico.runt.gov.co/#/consulta-vehiculo/consulta/consulta-ciudadana"
DATOS_PLACA = ["Placa del vehículo (ABC123 en carros, ABC12D en motos)",
               "Tipo y número de documento del propietario", "Procedencia: nacional o extranjera",
               "Resolver el captcha"]
CONSULTAS_RUNT = {
    "Vehículo por placa": {"url": RUNT_VEHICULO, "placa": True, "datos": DATOS_PLACA,
        "ves": "Datos del vehículo, SOAT, revisión técnico-mecánica y limitaciones o prendas."},
    "SOAT vigente": {"url": RUNT_VEHICULO, "placa": True, "datos": DATOS_PLACA,
        "ves": "Si tu SOAT está vigente, su aseguradora y la fecha de vencimiento."},
    "Revisión técnico-mecánica": {"url": RUNT_VEHICULO, "placa": True, "datos": DATOS_PLACA,
        "ves": "Si la revisión está vigente y hasta cuándo."},
    "Licencia de conducción": {"url": RUNT_URL, "placa": False,
        "datos": ["Tipo y número de documento del conductor", "Resolver el captcha"],
        "ves": "Estado de la licencia y multas o comparendos reportados por las autoridades de tránsito."},
}
TIPOS_DOC = ["Cédula de ciudadanía", "NIT", "Cédula de extranjería", "Pasaporte", "Tarjeta de identidad"]

def runt_portal():
    st.markdown("Consulta gratis la información oficial de tu vehículo o licencia en el **RUNT**. "
                "El único portal oficial es **runt.gov.co**; desconfía de otros sitios que cobren por consultar.")
    tipo = st.selectbox("¿Qué quieres consultar?", list(CONSULTAS_RUNT), key="runt_tipo")
    c = CONSULTAS_RUNT[tipo]
    st.markdown(f"**Qué verás:** {c['ves']}")
    st.markdown("**Ten a la mano:**\n" + "\n".join(f"- {x}" for x in c["datos"]))
    st.link_button("Abrir la consulta oficial en el RUNT ↗", c["url"], use_container_width=True)
    if not c["placa"]:
        st.caption("En runt.gov.co entra a la sección Ciudadanos y elige la consulta de conductor o licencia.")
    st.info("Si tu SOAT aparece vencido o por vencer, cotízalo en la pestaña 🚗 Cotizar SOAT.")
    st.divider()
    st.subheader("¿Prefieres que la agencia consulte por ti?")
    st.caption("El RUNT exige resolver un captcha, por eso la consulta la hace un asesor y te responde por correo o teléfono.")
    if st.session_state.pop("runt_ok", False):
        st.success("Recibimos tu solicitud. Un asesor hará la consulta y te contactará pronto.")
    n = st.session_state.get("runt_n", 0)
    with st.form(f"runt_form{n}"):
        placa = proc = ""
        if c["placa"]:
            placa = st.text_input("Placa", max_chars=7, key=f"rp{n}")
            proc = st.radio("Procedencia del vehículo", ["Nacional", "Extranjera"], horizontal=True, key=f"rr{n}")
        tdoc = st.selectbox("Tipo de documento", TIPOS_DOC, key=f"rt{n}",
                            help="Del propietario del vehículo o del conductor, según la consulta.")
        ident = st.text_input("Número de documento", max_chars=20, key=f"ri{n}")
        nombre = st.text_input("Tu nombre completo", max_chars=120, key=f"rn{n}")
        tel = st.text_input("Celular", max_chars=20, key=f"rc{n}")
        email = st.text_input("Correo", max_chars=120, key=f"re{n}")
        acepta = st.checkbox("Autorizo a la agencia a consultar estos datos en el RUNT y a tratar mis datos personales "
                             "para atender esta solicitud", key=f"ra{n}")
        enviar = st.form_submit_button("Solicitar consulta", use_container_width=True)
    if not enviar:
        return
    placa = re.sub(r"[\s-]", "", placa).upper()
    ident, nombre, tel, email = (x.strip() for x in (ident, nombre, tel, email))
    if c["placa"] and not re.fullmatch(r"[A-Z]{3}\d{2}[A-Z\d]", placa):
        st.error("Escribe una placa válida, por ejemplo ABC123 o ABC12D.")
    elif not (nombre and ident and tel and re.fullmatch(EMAIL_OK, email)):
        st.error("Completa documento, nombre, celular y un correo válido.")
    elif not acepta:
        st.error("Debes autorizar la consulta y el tratamiento de datos.")
    elif time.time() - st.session_state.get("ultimo_runt", 0) < 60:
        st.warning("Espera un minuto antes de enviar otra solicitud.")
    else:
        detalle = f"Consulta RUNT: {tipo}\nDocumento: {tdoc} {ident}"
        if c["placa"]:
            detalle += f"\nPlaca: {placa}\nProcedencia: {proc}"
        d = {"fecha": str(hoy()), "tipo": "Información", "producto": f"Consulta RUNT - {tipo}",
             "identificacion": ident, "nombre": nombre, "telefono": tel, "email": email,
             "mensaje": detalle, "estado": "Nueva"}
        id_ = run(f"INSERT INTO seg_solicitudes({','.join(d)}) VALUES({','.join('?' * len(d))})", list(d.values()))
        run("""INSERT OR IGNORE INTO seg_clientes(identificacion,nombre,telefono,email,etapa)
               VALUES(?,?,?,?,'Prospecto')""", [ident, nombre, tel, email])
        try:
            avisar_agencia(d)
            run("UPDATE seg_solicitudes SET aviso=1 WHERE id=?", [id_])
        except Exception as e:
            print("Aviso RUNT no enviado:", e)
        st.session_state.ultimo_runt = time.time()
        st.session_state.runt_n = n + 1
        st.session_state.runt_ok = True
        st.rerun()

PARTICULAR = "Automóvil, campero o camioneta particular"
MOTO = "Motocicleta de más de 125 c.c."
RANGOS_2026 = (57_349_000, 129_032_000)  # Decreto 1457 de 2025 (MinHacienda)
# Para una nueva vigencia: agrega el año aquí con sus rangos y su resolución.
VIGENCIAS = {
    2027: {"rangos": RANGOS_2026, "oficial": False,
           "nota": "Estimación: el Ministerio de Transporte ya publicó la base gravable 2027 "
                   "(Resolución 20263040049505 de 2026), pero los rangos de tarifa 2027 aún no se han reajustado "
                   "oficialmente; se usan los de 2026."},
    2026: {"rangos": RANGOS_2026, "oficial": True,
           "nota": "Base gravable: Resolución 20253040048935 de 2025 (Mintransporte). "
                   "Rangos de tarifa: Decreto 1457 de 2025 (MinHacienda)."},
}
# Calendarios por entidad. "adicional" = puntos que la entidad suma a la tarifa nacional.
ENTIDADES = {
    "Bogotá D.C.": {"adicional": 0.2, "motos": False, "calendario": {
        2026: {"estado": "Calendario oficial de la Secretaría Distrital de Hacienda",
               "fechas": [("Pago con 10 % de descuento", date(2026, 5, 15), 10),
                          ("Fecha límite sin descuento", date(2026, 7, 24), 0)],
               "cuotas": [date(2026, 7, 3), date(2026, 9, 4)]},
        2027: {"estado": "PROYECTO de calendario 2027 de la Secretaría de Hacienda: por confirmar",
               "fechas": [("Pago con 10 % de descuento", date(2027, 5, 14), 10),
                          ("Fecha límite sin descuento", date(2027, 7, 23), 0)],
               "cuotas": [date(2027, 7, 2), date(2027, 9, 3)], "spac": date(2027, 6, 18)}}},
    "Otro departamento o municipio": {"adicional": 0.0, "motos": True, "calendario": {}},
}

def liquidar(vig, ent, clase, avaluo):
    r1, r2 = VIGENCIAS[vig]["rangos"]
    tarifa = 1.5 if clase == MOTO else (1.5 if avaluo <= r1 else 2.5 if avaluo <= r2 else 3.5)
    tarifa = round(tarifa + ENTIDADES[ent]["adicional"], 2)
    return tarifa, int(round(avaluo * tarifa / 100, -3))

def plazos(vig, ent, impuesto):
    cal = ENTIDADES[ent]["calendario"].get(vig)
    if not cal:
        return None, []
    filas = [(c, f, round(impuesto * (1 - d / 100), -3)) for c, f, d in cal["fechas"]]
    mitad = round(impuesto / 2, -3)
    filas += [(f"Cuota {i} (pago por cuotas)", f, mitad) for i, f in enumerate(cal["cuotas"], 1)]
    if cal.get("spac"):
        filas.append(("Plazo para declarar y acogerse al pago por cuotas", cal["spac"], None))
    return cal["estado"], sorted(filas, key=lambda x: x[1])

def estado_fecha(f):
    d = (f - hoy()).days
    return "Vencida" if d < 0 else "Vence hoy" if d == 0 else f"Faltan {d} días"

def liquidacion_pdf(c):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    p = canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    p.setFillColorRGB(.02, .04, .10); p.rect(0, h - 95, w, 95, fill=1, stroke=0)
    p.setFillColorRGB(0, .83, 1); p.setFont("Helvetica-Bold", 22); p.drawString(40, h - 48, NEGOCIO)
    p.setFillColorRGB(1, 1, 1); p.setFont("Helvetica", 11)
    p.drawString(40, h - 72, f"Liquidación impuesto vehicular {c['vig']}  |  N.° {c['numero']}  |  {c['fecha']}")
    y = h - 130
    for k, v in [("Propietario", c["nombre"]), ("Identificación", c["ident"]), ("Placa", c["placa"]),
                 ("Entidad", c["ent"]), ("Clase", c["clase"]), ("Avalúo comercial", pesos(c["avaluo"])),
                 ("Tarifa aplicada", f"{c['tarifa']:.1f} %")]:
        p.setFillColorRGB(.35, .35, .35); p.setFont("Helvetica", 10); p.drawString(40, y, k.upper())
        p.setFillColorRGB(0, 0, 0); p.setFont("Helvetica-Bold", 12); p.drawString(210, y, str(v)[:55])
        y -= 24
    p.setFillColorRGB(.91, .95, .95); p.roundRect(40, y - 52, w - 80, 68, 10, fill=1, stroke=0)
    p.setFillColorRGB(.3, .3, .3); p.setFont("Helvetica", 11); p.drawString(58, y - 4, "Impuesto a pagar (sin descuentos)")
    p.setFillColorRGB(0, .35, .4); p.setFont("Helvetica-Bold", 28); p.drawString(58, y - 38, pesos(c["impuesto"]))
    y -= 85
    if c["fechas"]:
        p.setFillColorRGB(0, 0, 0); p.setFont("Helvetica-Bold", 12); p.drawString(40, y, "Fechas de pago"); y -= 18
        for concepto, f, valor in c["fechas"]:
            p.setFont("Helvetica", 10); p.setFillColorRGB(.15, .15, .15)
            p.drawString(40, y, f"{f:%d/%m/%Y}"); p.drawString(115, y, concepto[:52])
            if valor:
                p.setFont("Helvetica-Bold", 10); p.drawRightString(w - 40, y, pesos(valor))
            y -= 16
        p.setFont("Helvetica-Oblique", 9); p.setFillColorRGB(.4, .4, .4); p.drawString(40, y, c["estado_cal"][:105]); y -= 22
    notas = [f"Vigencia {c['vig']}. {c['nota']}",
             "No incluye derechos de formulario, contribuciones voluntarias, intereses ni sanciones.",
             "Liquidación informativa: no reemplaza la factura oficial de la entidad territorial, "
             "cuyo valor puede variar por redondeos o ajustes."]
    p.setFillColorRGB(.25, .25, .25); p.setFont("Helvetica", 9.5)
    for n in notas:
        for i, linea in enumerate(textwrap.wrap(n, 98)):
            p.drawString(40 if i == 0 else 52, y, ("• " if i == 0 else "") + linea); y -= 13
        y -= 4
    p.save()
    return buf.getvalue()

def impuesto_portal():
    st.markdown("Liquida el **impuesto vehicular** y conoce tus fechas de pago. Descarga la liquidación en PDF.")
    liq = st.session_state.get("imp_liq")
    if liq:
        st.success("Tu liquidación está lista. Un asesor puede ayudarte con el pago.")
        if liq["pdf"]:
            st.download_button("⬇️ Descargar liquidación (PDF)", liq["pdf"],
                               f"liquidacion_impuesto_{liq['placa']}.pdf", "application/pdf")
    a, b = st.columns(2)
    vig = a.selectbox("Vigencia fiscal", list(VIGENCIAS), key="imp_vig")
    ent = b.selectbox("Entidad donde está matriculado", list(ENTIDADES), key="imp_ent")
    clase = a.selectbox("Clase de vehículo", [PARTICULAR, MOTO], key="imp_clase")
    avaluo = int(b.number_input("Avalúo comercial en pesos (base gravable)", 0, 2_000_000_000, 0, 1_000_000,
                                key="imp_av", help="El de la tabla del Ministerio de Transporte para tu marca, línea y modelo."))
    st.caption("El avalúo está en tu factura del año anterior o en la tabla del Ministerio de Transporte. "
               "Si el vehículo es nuevo, es el valor de la factura sin IVA. Las motos de 125 c.c. o menos no pagan este impuesto.")
    if VIGENCIAS[vig]["oficial"] is False:
        st.warning(VIGENCIAS[vig]["nota"])
    if clase == MOTO and not ENTIDADES[ent]["motos"]:
        st.info("Para motos en esta entidad un asesor te hace la liquidación: deja tus datos en la pestaña de cotización general.")
        return
    if avaluo <= 0:
        st.info("Escribe el avalúo comercial para ver la liquidación.")
        return
    tarifa, impuesto = liquidar(vig, ent, clase, avaluo)
    estado_cal, filas = plazos(vig, ent, impuesto)
    kpis([(f"Impuesto {vig}", pesos(impuesto), "green"), ("Tarifa aplicada", f"{tarifa:.1f} %", "cyan")])
    if filas:
        st.caption(estado_cal)
        tabla([{"Fecha": f"{f:%d/%m/%Y}", "Concepto": c, "Valor a pagar": pesos(v) if v else "",
                "Estado": estado_fecha(f)} for c, f, v in filas])
    else:
        st.info("Las fechas de pago las define cada departamento o municipio. Consulta el calendario de tu "
                "entidad o pide a un asesor que te las confirme.")
    st.caption("No incluye derechos de formulario, contribuciones voluntarias, intereses ni sanciones.")
    n = st.session_state.get("imp_n", 0)
    with st.form(f"imp_form{n}"):
        st.markdown("**Tus datos, para descargar la liquidación**")
        placa = st.text_input("Placa", max_chars=7, key=f"ip{n}")
        nombre = st.text_input("Nombre completo del propietario", max_chars=120, key=f"in{n}")
        ident = st.text_input("Cédula / NIT", max_chars=20, key=f"ii{n}")
        tel = st.text_input("Celular", max_chars=20, key=f"it{n}")
        email = st.text_input("Correo", max_chars=120, key=f"ie{n}")
        acepta = st.checkbox("Autorizo el tratamiento de mis datos personales para atender esta solicitud", key=f"ia{n}")
        enviar = st.form_submit_button("Generar liquidación", use_container_width=True)
    if not enviar:
        return
    placa = re.sub(r"[\s-]", "", placa).upper()
    nombre, ident, tel, email = (x.strip() for x in (nombre, ident, tel, email))
    if not re.fullmatch(r"[A-Z]{3}\d{2}[A-Z\d]", placa):
        st.error("Escribe una placa válida, por ejemplo ABC123 o ABC12D.")
    elif not (nombre and ident and tel and re.fullmatch(EMAIL_OK, email)):
        st.error("Completa nombre, identificación, celular y un correo válido.")
    elif not acepta:
        st.error("Debes autorizar el tratamiento de datos.")
    elif time.time() - st.session_state.get("ultimo_imp", 0) < 30:
        st.warning("Espera unos segundos antes de generar otra liquidación.")
    else:
        detalle = (f"Liquidación impuesto vehicular {vig}\nPlaca: {placa}\nEntidad: {ent}\nClase: {clase}\n"
                   f"Avalúo: {pesos(avaluo)}\nTarifa: {tarifa:.1f} %\nImpuesto: {pesos(impuesto)}")
        d = {"fecha": str(hoy()), "tipo": "Información", "producto": "Impuesto vehicular",
             "identificacion": ident, "nombre": nombre, "telefono": tel, "email": email,
             "mensaje": detalle, "estado": "Nueva"}
        id_ = run(f"INSERT INTO seg_solicitudes({','.join(d)}) VALUES({','.join('?' * len(d))})", list(d.values()))
        run("""INSERT OR IGNORE INTO seg_clientes(identificacion,nombre,telefono,email,etapa)
               VALUES(?,?,?,?,'Prospecto')""", [ident, nombre, tel, email])
        try:
            avisar_agencia(d)
            run("UPDATE seg_solicitudes SET aviso=1 WHERE id=?", [id_])
        except Exception as e:
            print("Aviso impuesto no enviado:", e)
        c = {"numero": id_, "fecha": hoy().strftime("%d/%m/%Y"), "vig": vig, "nombre": nombre,
             "ident": ident, "placa": placa, "ent": ent, "clase": clase, "avaluo": avaluo,
             "tarifa": tarifa, "impuesto": impuesto, "fechas": filas, "estado_cal": estado_cal or "",
             "nota": VIGENCIAS[vig]["nota"]}
        try:
            c["pdf"] = liquidacion_pdf(c)
        except Exception as e:
            print("PDF impuesto no generado:", e)
            c["pdf"] = None
        st.session_state.imp_liq = c
        st.session_state.ultimo_imp = time.time()
        st.session_state.imp_n = n + 1
        st.rerun()

def login():
    pins = dict(st.secrets.get("operadores_pins", {}))
    if not pins:
        st.error("Agrega la sección [operadores_pins] en secrets.toml.")
        st.stop()
    with st.columns([1, 2, 1])[1], st.form("login"):
        op = st.selectbox("Operador", list(pins))
        pin = st.text_input("Clave", type="password")
        if st.form_submit_button("Ingresar", use_container_width=True):
            if hmac.compare_digest(pin.encode(), str(pins[op]).encode()):
                st.session_state.op = op
                st.rerun()
            st.error("Clave incorrecta.")

def guardar(tabla, datos, id_=None):
    cols = list(datos)
    try:
        if id_:
            run(f"UPDATE {tabla} SET {','.join(c + '=?' for c in cols)} WHERE id=?",
                [*datos.values(), id_])
        else:
            run(f"INSERT INTO {tabla}({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                list(datos.values()))
        st.toast("Guardado")
        return True
    except sqlite3.IntegrityError:
        st.error("Ya existe un registro con esos datos.")
        return False

def eliminar(clave, titulo, sentencias):
    """Solo Admin. Ejecuta las sentencias en orden (primero los registros dependientes)."""
    if not st.session_state.op.startswith("Admin"):
        return
    with st.popover(f"🗑️ {titulo}"):
        st.warning("Esta acción no se puede deshacer.")
        ok = st.checkbox("Confirmo la eliminación", key=f"ok_{clave}")
        if st.button("Eliminar definitivamente", key=f"del_{clave}", disabled=not ok):
            for sql, params in sentencias:
                run(sql, params)
            st.toast("Registro eliminado")
            st.rerun()

def elegir_cliente(clave):
    cl = {c["id"]: c for c in q("SELECT * FROM seg_clientes ORDER BY nombre")}
    if not cl:
        st.info("Primero registra un cliente en la sección Clientes.")
        st.stop()
    i = st.selectbox("Cliente", list(cl), key=clave,
                     format_func=lambda i: f"{cl[i]['nombre']} ({cl[i]['identificacion']})")
    return cl[i]

def tabla(filas, vacio="Sin registros todavía.", archivo=None):
    if not filas:
        st.caption(vacio)
        return
    df = pd.DataFrame(filas)
    st.dataframe(df, hide_index=True, use_container_width=True)
    if archivo:
        st.download_button("Descargar CSV", df.to_csv(index=False).encode("utf-8-sig"),
                           archivo, "text/csv")

def por_vencer(dias):
    return q("""SELECT c.nombre cliente, c.telefono, c.email, p.ramo, p.aseguradora,
        p.numero, p.fin vence, p.prima FROM seg_polizas p
        JOIN seg_clientes c ON c.id=p.cliente_id
        WHERE p.estado IN ('Vigente','Vencida') AND p.fin<=? ORDER BY p.fin""",
             [str(hoy() + timedelta(days=dias))])

def barras(filas, x, y, color):
    if filas:
        st.bar_chart(pd.DataFrame(filas), x=x, y=y, color=color, horizontal=True)
    else:
        st.caption("Aún no hay datos para graficar.")

def panel():
    dias = st.slider("Alertar vencimientos en los próximos (días)", 7, 90, 30)
    r = q("""SELECT COUNT(*) n, COALESCE(SUM(prima),0) prima,
             COALESCE(SUM(prima*comision/100),0) com FROM seg_polizas
             WHERE estado='Vigente' AND fin>=?""", [str(hoy())])[0]
    total = q("SELECT COUNT(*) n FROM seg_clientes")[0]["n"]
    vencen = por_vencer(dias)
    pend = q("""SELECT s.proxima fecha, c.nombre cliente, c.telefono, s.nota, s.operador
        FROM seg_seguimientos s JOIN seg_clientes c ON c.id=s.cliente_id
        WHERE s.hecho=0 AND s.proxima<=? ORDER BY s.proxima""", [str(hoy())])
    kpis([("Pólizas vigentes", r["n"], "cyan"), ("Clientes", total, "purple"),
          ("Primas vigentes", f"$ {r['prima']:,.0f}", "green"),
          ("Comisiones estimadas", f"$ {r['com']:,.0f}", "green"),
          ("Vencidas o por vencer", len(vencen), "yellow"),
          ("Seguimientos pendientes", len(pend), "red")])
    t1, t2, t3 = st.tabs(["⏰ Vencimientos", "📞 Seguimientos", "📈 Cartera"])
    with t1:
        tabla(vencen, "Nada por renovar en este plazo.", "vencimientos.csv")
    with t2:
        tabla(pend, "Estás al día.")
    with t3:
        a, b = st.columns(2)
        with a:
            st.subheader("Primas por ramo")
            barras(q("""SELECT ramo Ramo, SUM(prima) Prima FROM seg_polizas
                WHERE estado='Vigente' AND fin>=? GROUP BY ramo""", [str(hoy())]),
                "Ramo", "Prima", "#00d4ff")
        with b:
            st.subheader("Clientes por etapa")
            barras(q("SELECT etapa Etapa, COUNT(*) Clientes FROM seg_clientes GROUP BY etapa"),
                   "Etapa", "Clientes", "#00ff88")

def clientes():
    filas = q("SELECT * FROM seg_clientes ORDER BY nombre")
    texto = st.text_input("Buscar por nombre, identificación o teléfono").lower()
    tabla([f for f in filas if texto in f"{f['nombre']} {f['identificacion']} {f['telefono']}".lower()],
          archivo="clientes.csv")
    por_id = {f["id"]: f for f in filas}
    i = st.selectbox("Editar o crear", [0, *por_id],
                     format_func=lambda i: por_id[i]["nombre"] if i else "Nuevo cliente")
    f = por_id.get(i, {})
    with st.form(f"cli{i}", clear_on_submit=not i):
        a, b = st.columns(2)
        d = {"identificacion": a.text_input("Cédula / NIT", f.get("identificacion", "")).strip(),
             "nombre": b.text_input("Nombre o razón social", f.get("nombre", "")).strip(),
             "telefono": a.text_input("Teléfono", f.get("telefono", "")),
             "email": b.text_input("Correo", f.get("email", "")).strip(),
             "direccion": a.text_input("Dirección", f.get("direccion", "")),
             "nacimiento": str(b.date_input("Fecha de nacimiento",
                 date.fromisoformat(f["nacimiento"]) if f.get("nacimiento") not in (None, "", "None") else None,
                 min_value=date(1920, 1, 1), max_value=hoy())),
             "etapa": a.selectbox("Etapa", ETAPAS, ETAPAS.index(f.get("etapa", ETAPAS[0]))),
             "notas": st.text_area("Notas", f.get("notas", ""))}
        if st.form_submit_button("Guardar cliente"):
            if not d["identificacion"] or not d["nombre"]:
                st.error("La identificación y el nombre son obligatorios.")
            elif guardar("seg_clientes", d, i) and i:
                st.rerun()

    if i:
        hijos = ["seg_polizas", "seg_seguimientos", "seg_documentos", "seg_correos"]
        eliminar(f"cli{i}", "Eliminar cliente con sus pólizas, seguimientos, documentos y correos",
                 [(f"DELETE FROM {t} WHERE cliente_id=?", [i]) for t in hijos]
                 + [("DELETE FROM seg_clientes WHERE id=?", [i])])

def polizas():
    cli = elegir_cliente("pol_cli")
    filas = q("SELECT * FROM seg_polizas WHERE cliente_id=? ORDER BY fin DESC", [cli["id"]])
    tabla(filas)
    por_id = {f["id"]: f for f in filas}
    i = st.selectbox("Editar o crear", [0, *por_id], format_func=lambda i:
                     f"{por_id[i]['ramo']} {por_id[i]['numero']}" if i else "Nueva póliza")
    f = por_id.get(i, {})
    with st.form(f"pol{cli['id']}_{i}", clear_on_submit=not i):
        a, b = st.columns(2)
        ini = date.fromisoformat(f["inicio"]) if f else hoy()
        d = {"cliente_id": cli["id"],
             "numero": a.text_input("Número de póliza", f.get("numero", "")).strip(),
             "aseguradora": b.text_input("Aseguradora", f.get("aseguradora", "")).strip(),
             "ramo": a.selectbox("Ramo", RAMOS, RAMOS.index(f.get("ramo", RAMOS[0]))),
             "estado": b.selectbox("Estado", ESTADOS, ESTADOS.index(f.get("estado", ESTADOS[0]))),
             "inicio": a.date_input("Inicio", ini),
             "fin": b.date_input("Vencimiento", date.fromisoformat(f["fin"]) if f else ini + timedelta(days=365)),
             "prima": a.number_input("Prima", 0.0, value=float(f.get("prima", 0)), step=10000.0),
             "comision": b.number_input("Comisión %", 0.0, 100.0, float(f.get("comision", 10))),
             "detalle": st.text_area("Bien asegurado, coberturas y observaciones", f.get("detalle", ""))}
        if st.form_submit_button("Guardar póliza"):
            if not d["numero"] or not d["aseguradora"] or d["fin"] <= d["inicio"]:
                st.error("Completa número y aseguradora; el vencimiento debe ser posterior al inicio.")
            else:
                d["inicio"], d["fin"] = str(d["inicio"]), str(d["fin"])
                if guardar("seg_polizas", d, i) and i:
                    st.rerun()
    if i:
        eliminar(f"pol{i}", "Eliminar esta póliza", [("DELETE FROM seg_polizas WHERE id=?", [i])])
    st.caption("Para renovar: marca la anterior como Renovada y crea una nueva con la nueva vigencia.")

def seguimiento():
    cli = elegir_cliente("seg_cli")
    st.caption(f"Etapa: {cli['etapa']} · Tel: {cli['telefono']} · {cli['email']}")
    with st.form("seg", clear_on_submit=True):
        canal = st.selectbox("Canal", CANALES)
        nota = st.text_area("¿Qué pasó?")
        prox = st.date_input("Próximo contacto (opcional)", None)
        if st.form_submit_button("Registrar seguimiento") and nota.strip():
            guardar("seg_seguimientos", {"cliente_id": cli["id"], "fecha": str(hoy()),
                "canal": canal, "nota": nota, "proxima": str(prox) if prox else None,
                "operador": st.session_state.op})
    for s in q("SELECT * FROM seg_seguimientos WHERE cliente_id=? ORDER BY id DESC", [cli["id"]]):
        with st.container(border=True):
            st.markdown(f"**{s['fecha']} · {s['canal']}** ({s['operador']})")
            st.text(s["nota"])
            if s["proxima"]:
                if s["hecho"]:
                    st.caption(f"Contacto del {s['proxima']} completado")
                elif st.button(f"Marcar hecho el contacto del {s['proxima']}", key=f"h{s['id']}"):
                    run("UPDATE seg_seguimientos SET hecho=1 WHERE id=?", [s["id"]])
                    st.rerun()

            eliminar(f"seg{s['id']}", "Eliminar seguimiento",
                     [("DELETE FROM seg_seguimientos WHERE id=?", [s["id"]])])

def documentos():
    cli = elegir_cliente("doc_cli")
    with st.form("doc", clear_on_submit=True):
        archivos = st.file_uploader(f"PDF o texto (máximo {MAX_MB} MB cada uno)",
            type=["pdf", "txt", "md", "csv", "doc", "docx"], accept_multiple_files=True)
        if st.form_submit_button("Cargar documentos"):
            for a in archivos:
                if a.size > MAX_MB * 1024 * 1024:
                    st.error(f"{a.name} supera {MAX_MB} MB.")
                else:
                    guardar("seg_documentos", {"cliente_id": cli["id"], "nombre": a.name,
                        "mime": a.type, "contenido": a.getvalue(), "fecha": str(hoy()),
                        "operador": st.session_state.op})
    docs = q("SELECT id,nombre,fecha,operador FROM seg_documentos WHERE cliente_id=? ORDER BY id DESC", [cli["id"]])
    if not docs:
        st.caption("Este cliente no tiene documentos.")
        return
    por_id = {d["id"]: d for d in docs}
    i = st.selectbox("Documento", list(por_id),
                     format_func=lambda i: f"{por_id[i]['nombre']} ({por_id[i]['fecha']})")
    d = q("SELECT * FROM seg_documentos WHERE id=?", [i])[0]
    st.download_button("Descargar", d["contenido"], d["nombre"], d["mime"])
    if st.session_state.op.startswith("Admin"):
        ok = st.checkbox("Confirmo que quiero eliminarlo", key=f"ok{i}")
        if st.button("Eliminar documento", disabled=not ok):
            run("DELETE FROM seg_documentos WHERE id=?", [i])
            st.rerun()

def correos():
    cli = elegir_cliente("mail_cli")
    pols = q("SELECT * FROM seg_polizas WHERE cliente_id=? ORDER BY fin", [cli["id"]])
    opciones = {"Mensaje libre": ("", f"Hola {cli['nombre']},\n\n")}
    for p in pols:
        opciones[f"Renovación {p['ramo']} {p['numero']}"] = (
            f"Tu póliza de {p['ramo']} vence el {p['fin']}",
            f"Hola {cli['nombre']},\n\nTu póliza {p['numero']} de {p['aseguradora']} vence el "
            f"{p['fin']}. Escríbenos para gestionar la renovación.\n\nCordialmente,\nTu agente de seguros")
    plantilla = st.selectbox("Plantilla", list(opciones))
    asunto0, cuerpo0 = opciones[plantilla]
    docs = {d["id"]: d["nombre"] for d in q("SELECT id,nombre FROM seg_documentos WHERE cliente_id=?", [cli["id"]])}
    with st.form(f"mail{cli['id']}{plantilla}"):
        para = st.text_input("Para", cli["email"])
        asunto = st.text_input("Asunto", asunto0)
        cuerpo = st.text_area("Mensaje", cuerpo0, height=220)
        adj = st.multiselect("Adjuntar documentos del cliente", list(docs), format_func=docs.get)
        if st.form_submit_button("Enviar correo"):
            if not para or not asunto:
                st.error("Indica destinatario y asunto.")
            else:
                try:
                    cfg = st.secrets["emails"]
                    m = EmailMessage()
                    m["From"], m["To"], m["Subject"] = cfg["smtp_user"], para, asunto
                    m.set_content(cuerpo)
                    for i in adj:
                        d = q("SELECT * FROM seg_documentos WHERE id=?", [i])[0]
                        tipo, sub = (d["mime"] or "application/octet-stream").split("/", 1)
                        m.add_attachment(d["contenido"], maintype=tipo, subtype=sub, filename=d["nombre"])
                    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
                        s.login(cfg["smtp_user"], cfg["smtp_password"])
                        s.send_message(m)
                except Exception as e:
                    st.error(f"No se pudo enviar. Revisa [emails] en secrets y los datos. Detalle: {e}")
                else:
                    guardar("seg_correos", {"cliente_id": cli["id"], "fecha": str(hoy()),
                        "destino": para, "asunto": asunto, "cuerpo": cuerpo,
                        "operador": st.session_state.op})
    st.subheader("Historial de envíos")
    envios = q("SELECT id,fecha,destino,asunto,operador FROM seg_correos WHERE cliente_id=? ORDER BY id DESC", [cli["id"]])
    tabla(envios)
    if envios:
        por_id = {e["id"]: e for e in envios}
        x = st.selectbox("Registro de envío", list(por_id),
                         format_func=lambda x: f"{por_id[x]['fecha']} · {por_id[x]['asunto']}")
        eliminar(f"mail{x}", "Eliminar del historial", [("DELETE FROM seg_correos WHERE id=?", [x])])

crear_tablas()
if "op" not in st.session_state:
    encabezado("Cotiza tu seguro")
    publico, soat, runt, imp, equipo = st.tabs(["📝 Cotización o información", "🚗 Cotizar SOAT",
                                                "🔎 Consultas RUNT", "🧾 Impuesto vehicular", "🔒 Operadores"])
    with publico:
        portal_cliente()
    with soat:
        soat_portal()
    with runt:
        runt_portal()
    with imp:
        impuesto_portal()
    with equipo:
        login()
    st.stop()
PAGINAS = {"Panel": ("📊", panel), "Solicitudes": ("📨", solicitudes), "Clientes": ("👥", clientes), "Pólizas": ("📑", polizas),
           "Seguimiento": ("📞", seguimiento), "Documentos": ("📁", documentos),
           "Correos": ("✉️", correos)}
pagina = st.session_state.setdefault("pagina", "Panel")
with st.sidebar:
    st.markdown('<div class="main-header"><div class="main-logo" style="font-size:30px">🛡️ Agente</div></div>',
                unsafe_allow_html=True)
    for nombre, (icono, _) in PAGINAS.items():
        if st.button(f"{icono}  {nombre}", key=f"nav_{nombre}", use_container_width=True,
                     type="primary" if nombre == pagina else "secondary"):
            st.session_state.pagina = nombre
            st.rerun()
    st.divider()
    st.caption(f"👤 {st.session_state.op}")
    if st.button("Cerrar sesión", use_container_width=True):
        st.session_state.clear()
        st.rerun()
encabezado(f"{pagina} · {hoy():%d/%m/%Y}")
PAGINAS[pagina][1]()
