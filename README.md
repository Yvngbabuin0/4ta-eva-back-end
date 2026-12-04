# Cafetería Fiores

Aplicación de pedidos para la cafetería: una API REST en Django REST Framework (carpeta
`backend`) y una aplicación React con Vite (carpeta `frontend`). Los clientes arman su pedido
y lo retiran a la hora elegida; el encargado gestiona el catálogo y avanza los pedidos del día.

## Versión publicada

| Parte | Dirección | Servicio |
|---|---|---|
| Aplicación React | https://cafeteria-fiores.pages.dev | Cloudflare Pages |
| API REST | https://cafeteria-fiores-api-d326.onrender.com/api/ | Render |
| Django Admin | https://cafeteria-fiores-api-d326.onrender.com/admin/ | Render |

Se ingresa con los usuarios de la sección [Datos de prueba](#datos-de-prueba).

- La API usa el plan gratuito de Render: tras 15 minutos sin uso se suspende y la primera
  petición puede tardar cerca de un minuto.
- La base de datos es SQLite. En Render vuelve a los datos de prueba cada vez que el servicio
  se reinicia o se publica de nuevo.
- La versión publicada funciona con `DEBUG` desactivado; la clave secreta la genera Render y
  no está en el repositorio.
- La API se publica con el Blueprint [`render.yaml`](render.yaml). El sitio de Cloudflare Pages
  usa la carpeta `frontend`, el comando `npm run build`, la salida `dist` y la variable
  `VITE_API_URL` con la dirección de la API. Ambos se vuelven a publicar con cada push a `main`.

## Cómo ejecutarlo paso a paso (Windows, PowerShell)

### 1. Requisitos

Instala estos programas si todavía no los tienes:

| Programa | Versión | Para comprobarla |
|---|---|---|
| [Python](https://www.python.org/downloads/) | 3.12 o superior | `python --version` |
| [Node.js](https://nodejs.org/) | 22 o superior (incluye `npm`) | `node --version` |
| [Git](https://git-scm.com/) | cualquiera reciente | `git --version` |

Al instalar Python, marca la opción **Add python.exe to PATH**. Si `python` no funciona en la
terminal, prueba con `py` en su lugar.

### 2. Descargar el proyecto

```powershell
git clone https://github.com/Yvngbabuin0/4ta-eva-back-end.git
cd 4ta-eva-back-end
```

El proyecto tiene dos carpetas: `backend` (la API en Django) y `frontend` (la aplicación React).

### 3. Preparar el back end (solo la primera vez)

Entra a la carpeta del back end:

```powershell
cd backend
```

Crea el entorno virtual e instala las dependencias:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Crea tu archivo de configuración a partir del ejemplo:

```powershell
Copy-Item .env.example .env
```

Genera una clave secreta:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Abre `backend\.env` con cualquier editor y pega la clave después de `SECRET_KEY=`, sin
espacios ni comillas. Las demás variables ya traen valores para trabajar en tu computador.

Crea la base de datos y carga los datos de prueba:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py cargar_datos
```

El último comando debe responder `Datos de prueba cargados.`

### 4. Preparar el front end (solo la primera vez)

Desde la carpeta raíz del proyecto, entra a la carpeta del front end:

```powershell
cd ..\frontend
```

Instala las dependencias y crea su archivo de configuración:

```powershell
npm install
Copy-Item .env.example .env
```

`VITE_API_URL` ya apunta a la API local (`http://127.0.0.1:8000/api`).

### 5. Iniciar la aplicación (cada vez que la uses)

Necesitas **dos terminales abiertas al mismo tiempo**.

**Terminal 1, la API.** Desde la carpeta `backend`:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Debe aparecer `Starting development server at http://127.0.0.1:8000/`.

**Terminal 2, la aplicación React.** Desde la carpeta `frontend`:

```powershell
npm run dev
```

Debe aparecer `Local: http://localhost:5173/`.

### 6. Usar la aplicación

Abre <http://localhost:5173/> en el navegador e ingresa con uno de los
[usuarios de prueba](#datos-de-prueba). El cliente ve el catálogo, el carrito y sus pedidos; el
encargado ve los pedidos del día y la gestión de productos.

Los pedidos se pueden confirmar con retiro entre las 08:00 y las 18:00 (hora de Chile) y al
menos 20 minutos de anticipación: después de las 17:40 ya no hay una hora válida ese día.

### 7. Detener la aplicación

En cada terminal, presiona **Ctrl+C**.

### Problemas comunes

| Síntoma | Solución |
|---|---|
| «No se pudo conectar con el servidor.» al ingresar | La API no está corriendo: inicia la terminal 1 |
| `KeyError: 'SECRET_KEY'` al iniciar la API | Falta la clave en `backend\.env` (paso 3) |
| «Usuario o contraseña incorrectos.» | Revisa la tabla de usuarios de prueba; el usuario va en minúsculas |
| `Port 5173 is already in use` | Ya hay una copia de React corriendo: ciérrala con Ctrl+C |
| `Error: That port is already in use.` | Ya hay una copia de la API corriendo en el puerto 8000 |
| `python` no se reconoce | Usa `py` o reinstala Python marcando **Add python.exe to PATH** |
| `npm` no se reconoce | Instala Node.js y abre una terminal nueva |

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

## Aplicación React

Guarda los tokens en el navegador, los envía en cada petición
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

## Páginas de Django (Evaluación N°3)

La API también sirve las páginas originales de Django en <http://127.0.0.1:8000/>.

Todas las páginas exigen iniciar sesión. La sesión expira 30 minutos después de iniciarla.

Hay dos roles: **cliente** y **encargado** (`is_staff`). Cada uno accede solo a sus páginas.

### Funciones del cliente

El cliente ve en el catálogo los productos disponibles de categorías activas, con búsqueda
por nombre y filtro por categoría.

El cliente arma su pedido en un carrito guardado en su sesión. Cada cantidad está limitada por
el stock y el carrito admite hasta 10 unidades en total.

Al confirmar se indica una hora de retiro del mismo día, entre las 08:00 y las 18:00 y con al
menos 20 minutos de anticipación. Si falta stock no se crea el pedido ni se descuenta nada.

En **Mis pedidos** el cliente ve solo su historial, con el detalle y el total de cada pedido.
Puede cancelar un pedido Pendiente, lo que repone el stock.

### Funciones del encargado

El encargado gestiona categorías y productos desde la aplicación. Eliminar pide confirmación.
No se puede eliminar una categoría con productos ni un producto que figure en un pedido.
El código del producto usa el formato `CAF-000`, el precio va de $100 a $20.000 y el stock
no puede ser negativo. La lista de productos permite buscar por nombre o código y filtrar por
categoría y disponibilidad.

En **Pedidos del día** el encargado ve los pedidos de hoy, los filtra por estado y los avanza
en orden: Pendiente, En preparación, Listo y Entregado, sin retroceder ni saltarse estados.

## API REST

La API está bajo el prefijo `/api/`. Sus listas se entregan paginadas, con 10 elementos
por página.

### Tabla de endpoints

Todas las rutas empiezan con `/api/`, por ejemplo `http://127.0.0.1:8000/api/me/` en local o
`https://cafeteria-fiores-api-d326.onrender.com/api/me/` en la versión publicada. Salvo el
login y el refresco, todas exigen `Authorization: Bearer <access>`.

| Método | Ruta | Quién | Qué hace | Respuestas |
|---|---|---|---|---|
| `POST` | `auth/login/` | Cualquiera | Inicia sesión y entrega `access` y `refresh` | 200, 400, 401 |
| `POST` | `auth/refresh/` | Cualquiera | Entrega un nuevo `access` a partir del `refresh` | 200, 400, 401 |
| `GET` | `me/` | Con sesión | Datos del usuario conectado y su rol | 200, 401 |
| `GET` | `categorias/` | Con sesión | Lista las categorías (el cliente, solo las activas) | 200 |
| `POST` | `categorias/` | Encargado | Crea una categoría | 201, 400, 403 |
| `GET` | `categorias/{id}/` | Con sesión | Muestra una categoría | 200, 404 |
| `PUT` / `PATCH` | `categorias/{id}/` | Encargado | Edita una categoría | 200, 400, 403, 404 |
| `DELETE` | `categorias/{id}/` | Encargado | Elimina una categoría | 204, 403, 404, 409 |
| `GET` | `productos/` | Con sesión | Lista los productos, con `?q=`, `?categoria=` y `?disponible=` | 200, 400 |
| `POST` | `productos/` | Encargado | Crea un producto | 201, 400, 403 |
| `GET` | `productos/{id}/` | Con sesión | Muestra un producto | 200, 404 |
| `PUT` / `PATCH` | `productos/{id}/` | Encargado | Edita un producto | 200, 400, 403, 404 |
| `DELETE` | `productos/{id}/` | Encargado | Elimina un producto | 204, 403, 404, 409 |
| `GET` | `pedidos/` | Cliente | Historial de sus pedidos | 200, 403 |
| `POST` | `pedidos/` | Cliente | Crea un pedido | 201, 400, 403 |
| `GET` | `pedidos/{id}/` | Cliente | Muestra un pedido propio | 200, 403, 404 |
| `POST` | `pedidos/{id}/cancelar/` | Cliente | Cancela un pedido Pendiente y repone el stock | 200, 403, 404, 409 |
| `GET` | `encargado/pedidos/` | Encargado | Pedidos de hoy, con `?estado=` opcional | 200, 400, 403 |
| `GET` | `encargado/pedidos/{id}/` | Encargado | Muestra un pedido de hoy | 200, 403, 404 |
| `POST` | `encargado/pedidos/{id}/avanzar/` | Encargado | Avanza el pedido al estado siguiente | 200, 400, 403, 404, 409 |

Qué significa cada código:

| Código | Significado |
|---|---|
| 200 / 201 / 204 | Correcto, creado o eliminado |
| 400 | Datos inválidos: el JSON indica el error de cada campo |
| 401 | Falta el token, es inválido o venció |
| 403 | El rol del usuario no puede hacer esa acción |
| 404 | No existe, o el usuario no puede verlo (por ejemplo, un pedido ajeno) |
| 409 | Conflicto: eliminar algo en uso, cancelar un pedido no Pendiente o saltarse un estado |

El detalle de cada grupo de endpoints, con los datos que se envían, está a continuación.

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
