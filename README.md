# Cafetería Fiores

Aplicación web de pedidos para la cafetería, hecha con Django.

## Ejecutar en local (Windows, PowerShell)

Desde la carpeta `backend`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # solo la primera vez; completa SECRET_KEY
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

La aplicación queda en <http://127.0.0.1:8000/>.

Para generar una `SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

## Django Admin

Está en <http://127.0.0.1:8000/admin/>. Desde la carpeta `backend`, crea un superusuario:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

## Pruebas

Desde la carpeta `backend`:

```powershell
.\.venv\Scripts\python.exe manage.py test cafeteria
```
