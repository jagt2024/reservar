# SolarCalc Pro · Formulario de registro (Streamlit + Turso + Gmail)

Los clientes que llegan desde redes sociales dejan nombre, celular y correo. La app:
1. guarda el registro en una base de datos **Turso** (tabla `clientes`),
2. envía un correo a **josegarjagt@gmail.com** con los datos y un enlace a WhatsApp,
3. (opcional) envía una confirmación al cliente.

## 1. Crear la base de datos en Turso
```bash
curl -sSfL https://get.tur.so/install.sh | bash   # instala la CLI (Mac/Linux; en Windows usa WSL)
turso auth login
turso db create solarcalc
turso db show solarcalc --url          # -> TURSO_DATABASE_URL (libsql://...)
turso db tokens create solarcalc       # -> TURSO_AUTH_TOKEN
```
La tabla se crea sola la primera vez que alguien se registra.

## 2. Contraseña de aplicación de Gmail
1. Activa la verificación en 2 pasos en la cuenta de Google.
2. Entra a https://myaccount.google.com/apppasswords y crea una contraseña para "SolarCalc".
3. Cópiala (16 caracteres) en `SMTP_APP_PASSWORD`.

## 3. Probar en tu computador
```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # y completa los valores
streamlit run app.py
```

## 4. Publicar gratis (Streamlit Community Cloud)
1. Sube la carpeta a un repositorio de GitHub (el `.gitignore` ya excluye `secrets.toml`).
2. En https://share.streamlit.io crea la app apuntando a `app.py`.
3. En **Settings → Secrets** pega el contenido de tu `secrets.toml`.
4. Pon el enlace público en la bio de Instagram/Facebook/TikTok y en las stories.

## Ver los datos / exportar a Excel
- Panel de Turso: https://turso.tech (pestaña "Data" de tu base).
- Con la CLI: `turso db shell solarcalc "SELECT * FROM clientes ORDER BY id DESC;"`
- A CSV: `turso db shell solarcalc ".mode csv" ".headers on" "SELECT * FROM clientes;" > clientes.csv`
  (el CSV se abre directamente en Excel).

## Notas
- Si el correo falla, el registro igual queda guardado en Turso (se verá el error en los logs de la app).
- Las apps gratuitas de Streamlit Cloud "duermen" tras días sin visitas; el primer visitante espera unos segundos.
- Incluye casilla de autorización de datos personales (Ley 1581 de 2012). Ajusta el texto con tu política de tratamiento de datos.
