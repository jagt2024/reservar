@echo off
REM Instalacion en Windows: doble clic o ejecutar "instalar.bat"
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Instala Python 3.10 o superior desde https://www.python.org ^(marca "Add Python to PATH"^)
  pause
  exit /b 1
)

echo ==^> Creando entorno virtual (.venv)
python -m venv .venv
call .venv\Scripts\activate.bat

echo ==^> Instalando dependencias
python -m pip install --upgrade pip
pip install -r requirements.txt

if not exist .streamlit\secrets.toml (
  copy .streamlit\secrets.toml.example .streamlit\secrets.toml >nul
  echo ==^> Se creo .streamlit\secrets.toml: abrelo y completa tus datos de Turso y Gmail.
)

echo.
echo Listo. Para ejecutar la app:
echo   .venv\Scripts\activate ^&^& streamlit run app.py
pause
