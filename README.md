# Cafetería Fiores

Aplicación web de pedidos para la cafetería, hecha con Django.

La API REST (Django REST Framework) está en construcción bajo el prefijo `/api/`. Sus listas
se entregan paginadas, con 10 elementos por página.

### Autenticación de la API

| Endpoint | Envía | Recibe |
|---|---|---|
| `POST /api/auth/login/` | `username`, `password` | `access` y `refresh` |
| `POST /api/auth/refresh/` | `refresh` | un nuevo `access` |
| `GET /api/me/` | el token de acceso | `id`, `username`, `nombre` y `rol` (`cliente` o `encargado`) |

Los demás endpoints exigen el encabezado `Authorization: Bearer <access>` y sin un token
válido responden 401. El token de acceso dura 30 minutos y el de refresco, 1 día.

### Categorías

El encargado puede hacer todo. El cliente solo puede leer las categorías activas: si intenta
modificar recibe 403, y si pide una inactiva, 404.

| Método y ruta | Acción | Respuestas |
|---|---|---|
| `GET /api/categorias/` | Listar | 200 |
| `POST /api/categorias/` | Crear | 201, 400 |
| `GET /api/categorias/{id}/` | Ver | 200, 404 |
| `PUT` o `PATCH /api/categorias/{id}/` | Editar | 200, 400, 404 |
| `DELETE /api/categorias/{id}/` | Eliminar | 204, 404, 409 si tiene productos |

### Productos

Mismos métodos y rutas bajo `/api/productos/`. Eliminar un producto que figura en un pedido
responde 409. Datos: `categoria` (id), `codigo` (`CAF-000`, único), `nombre`, `precio`
($100 a $20.000), `stock` (no negativo) y `disponible`. La respuesta agrega `id`,
`categoria_nombre` y `creado`.

El cliente solo puede leer, y ve los productos disponibles de categorías activas (incluidos
los agotados). Los demás le responden 404.

La lista admite estos parámetros, que se pueden combinar:

| Parámetro | Función |
|---|---|
| `q` | Busca por nombre o código |
| `categoria` | Filtra por el id de la categoría |
| `disponible` | `true` o `false` |

Un valor con formato inválido responde 400 indicando el parámetro.

### Pedidos

El cliente crea un pedido con `POST /api/pedidos/`:

```json
{"hora_retiro": "13:00", "observacion": "Sin azúcar",
 "productos": [{"producto": 1, "cantidad": 2}, {"producto": 5, "cantidad": 1}]}
```

La hora debe estar entre las 08:00 y las 18:00, con al menos 20 minutos de anticipación, y el
pedido admite hasta 10 unidades. Es todo o nada: si un producto no tiene stock suficiente no se
crea el pedido. Si se crea, queda Pendiente con el precio vigente y el total, se descuenta el
stock y la respuesta es 201 con el pedido y su detalle. El cliente, los precios, el total y el
estado los calcula el servidor. Los errores responden 400; el encargado recibe 403.

| Método y ruta | Acción | Respuestas |
|---|---|---|
| `GET /api/pedidos/` | Historial del cliente, del más reciente al más antiguo | 200 |
| `GET /api/pedidos/{id}/` | Ver un pedido propio | 200, 404 si es ajeno o no existe |
| `POST /api/pedidos/{id}/cancelar/` | Cancelar un pedido Pendiente propio y reponer el stock | 200, 404, 409 si no está Pendiente |

Los pedidos no se editan ni eliminan por estas rutas (405). El encargado recibe 403.

### Pedidos del día (encargado)

| Método y ruta | Acción | Respuestas |
|---|---|---|
| `GET /api/encargado/pedidos/` | Pedidos de hoy, por hora de retiro. Filtro opcional `?estado=PENDIENTE` | 200, 400 si el estado no existe |
| `GET /api/encargado/pedidos/{id}/` | Ver un pedido de hoy | 200, 404 |
| `POST /api/encargado/pedidos/{id}/avanzar/` | Avanzar al estado siguiente, enviando `{"estado": "EN_PREPARACION"}` | 200, 400, 404, 409 si no es el siguiente |

Los estados avanzan en orden: `PENDIENTE`, `EN_PREPARACION`, `LISTO` y `ENTREGADO`, sin
retroceder ni saltarse ninguno. Cada pedido indica su `siguiente_estado` (null si ya no avanza).
El cliente recibe 403.

## Front end (React)

La aplicación React está en `frontend/`. Desde esa carpeta, con la API funcionando:

```powershell
npm install
Copy-Item .env.example .env   # solo la primera vez; VITE_API_URL apunta a la API
npm run dev
```

Queda en <http://localhost:5173/>. Guarda los tokens en el navegador, los envía en cada petición
y renueva el de acceso cuando vence; si no puede, vuelve a la pantalla de inicio de sesión.

Cada rol tiene sus rutas: sin sesión, cualquier página lleva al inicio de sesión y, al ingresar,
vuelve a la que se pedía; un cliente que abre una dirección del encargado ve «Acceso denegado».
El menú muestra el usuario conectado, su rol y el botón para cerrar sesión.

El cliente ve el catálogo con buscador, filtro por categoría, precios en pesos chilenos (por
ejemplo, $1.500) y los productos agotados marcados.
El carrito se guarda en el navegador para cada cliente, muestra sus unidades en el menú y no
permite superar el stock ni 10 unidades; se vacía al cerrar sesión.
Al confirmar el pedido se indica la hora de retiro y una observación opcional; los errores que
devuelve la API se muestran bajo cada campo.
En **Mis pedidos** el cliente ve su historial con el detalle y el total, y puede cancelar un
pedido Pendiente después de confirmarlo.

El encargado gestiona los productos (listar con búsqueda y filtros, crear, editar y eliminar
con confirmación). Los errores de validación de la API se muestran bajo cada campo, y si un
producto figura en un pedido se informa que no se puede eliminar.
En **Pedidos del día** ve los pedidos de hoy, los filtra por estado y los avanza al estado
siguiente con un botón.

## Ejecutar en local (Windows, PowerShell)

Desde la carpeta `backend`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # solo la primera vez; completa SECRET_KEY
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py cargar_datos
.\.venv\Scripts\python.exe manage.py runserver
```

La aplicación queda en <http://127.0.0.1:8000/>.

Para generar una `SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

## Variables de entorno

Se leen del entorno o de `backend/.env`, que no se sube al repositorio.

| Variable | Uso | Si falta |
|---|---|---|
| `SECRET_KEY` | Clave secreta de Django | La aplicación no arranca |
| `DEBUG` | `True` solo en desarrollo | Desactivado |
| `ALLOWED_HOSTS` | Dominios que atiende el servidor, separados por comas | `localhost,127.0.0.1` |
| `CORS_ALLOWED_ORIGINS` | Direcciones del front end que pueden llamar a la API | Ninguna |
| `DATABASE_URL` | Conexión a PostgreSQL | SQLite en `backend/db.sqlite3` |
| `DEMO_PASSWORD` | Contraseña de los usuarios de prueba | `cargar_datos` no se ejecuta |

## Datos de prueba

`cargar_datos` crea 4 categorías, 20 productos (uno sin stock y uno no disponible) y estos
usuarios. Se puede ejecutar varias veces sin duplicar datos.

| Usuario | Contraseña | Rol |
|---|---|---|
| `encargado` | `Fiores2026` | Encargado |
| `cliente1` | `Fiores2026` | Cliente |
| `cliente2` | `Fiores2026` | Cliente |

La contraseña sale de `DEMO_PASSWORD` y es solo para estas cuentas de demostración; no es la
clave de ningún administrador. `cargar_datos` no cambia la contraseña de usuarios que ya
existen.

## Inicio de sesión y roles

Todas las páginas exigen iniciar sesión. La sesión expira 30 minutos después de iniciarla.

Hay dos roles: **cliente** y **encargado** (`is_staff`). Cada uno accede solo a sus páginas.

## Funciones del cliente

El cliente ve en el catálogo los productos disponibles de categorías activas, con búsqueda
por nombre y filtro por categoría.

El cliente arma su pedido en un carrito guardado en su sesión. Cada cantidad está limitada por
el stock y el carrito admite hasta 10 unidades en total.

Al confirmar se indica una hora de retiro del mismo día, entre las 08:00 y las 18:00 y con al
menos 20 minutos de anticipación. Si falta stock no se crea el pedido ni se descuenta nada.

En **Mis pedidos** el cliente ve solo su historial, con el detalle y el total de cada pedido.
Puede cancelar un pedido Pendiente, lo que repone el stock.

## Funciones del encargado

El encargado gestiona categorías y productos desde la aplicación. Eliminar pide confirmación.
No se puede eliminar una categoría con productos ni un producto que figure en un pedido.
El código del producto usa el formato `CAF-000`, el precio va de $100 a $20.000 y el stock
no puede ser negativo. La lista de productos permite buscar por nombre o código y filtrar por
categoría y disponibilidad.

En **Pedidos del día** el encargado ve los pedidos de hoy, los filtra por estado y los avanza
en orden: Pendiente, En preparación, Listo y Entregado, sin retroceder ni saltarse estados.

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
