# Bitácora de uso de IA

Registro de cómo se usó inteligencia artificial en la Evaluación N°4 de Cafetería Fiores:
qué se le pidió, qué entregó y qué se aceptó, corrigió o descartó.

## Herramienta y forma de trabajo

- **Herramienta:** Claude Code, un asistente de programación que lee el proyecto, edita los
  archivos y ejecuta comandos en el computador.
- **Todos los commits del repositorio se hicieron con ayuda de IA.** Por eso esta bitácora no
  repite la etiqueta commit por commit; desde la entrega de la bitácora, los commits nuevos
  llevan la etiqueta `[IA]` en el mensaje.
- **Cómo trabajé con la IA:**
  1. Le entregaba el requerimiento (RF) con mis reglas: un commit por funcionalidad, las reglas
     de negocio validadas en la API y ninguna clave secreta en el repositorio.
  2. La IA preparaba un commit a la vez y me mostraba los archivos, el mensaje y cómo probarlo.
  3. Yo lo revisaba y lo probaba. Solo con mi aprobación hacía el commit y el push.
- **Base del trabajo:** la Evaluación N°3, una aplicación Django con páginas, se reconstruyó
  primero (commits `e33bd8a` a `42199f7`). Esta bitácora cubre la segunda parte, los RF de la
  Evaluación N°4.

## Registro por requerimiento

### RF-01 · Configuración de la API

**Lo que pedí:**
> Agrega Django REST Framework al proyecto con la API bajo /api/. La SECRET_KEY, DEBUG, los
> hosts permitidos, los orígenes CORS y la base de datos tienen que salir de variables de
> entorno, nada escrito en el código. Las listas van paginadas de a 10 y los datos de prueba
> tienen que poder cargarse con un comando.

**Lo que obtuve:**
- DRF configurado con autenticación JWT y `IsAuthenticated` como permiso por defecto, y
  paginación de 10 elementos (`5cfc903`).
- `settings.py` lee todo desde el entorno o desde `backend/.env`, con un `.env.example` sin
  valores reales. Sin `DATABASE_URL` usa SQLite (`5a8a23d`).
- El comando `cargar_datos` crea 4 categorías, 20 productos (uno sin stock y uno no disponible),
  un encargado y dos clientes.

**Qué acepté, corregí o descarté:**
- Acepté la estructura. Revisé que `.env` y `db.sqlite3` estuvieran en `.gitignore`.
- La IA eligió una contraseña aleatoria para los usuarios de prueba, leída desde
  `DEMO_PASSWORD`. Acepté leerla desde el entorno, pero la contraseña la corregí (error 3).

### RF-02 · Autenticación con JWT

**Lo que pedí:**
> Haz el login en /api/auth/login/ que entregue access y refresh, y el refresco en
> /api/auth/refresh/. El access dura 30 minutos y el refresh un día. Sin token, los endpoints
> responden 401. Agrega /api/me/ con los datos del usuario y su rol.

**Lo que obtuve:**
- Login y refresco con SimpleJWT, con las duraciones en `SIMPLE_JWT` (`31d4a6a`).
- `/api/me/` devuelve `id`, `username`, `nombre` y `rol`. El rol se calcula con `is_staff`, y
  la lista de campos es explícita para no exponer la contraseña ni los permisos (`13f40fa`).
- Pruebas automáticas de los 401, del token vencido y del refresco.

**Qué acepté, corregí o descarté:**
- Acepté la propuesta. Pregunté por qué el refresco no entrega un nuevo `refresh`: la IA explicó
  que así, pasado un día, hay que volver a ingresar, que es lo que pide el RF. Lo dejé así.

### RF-03 · Endpoints del catálogo

**Lo que pedí:**
> CRUD de categorías y productos con todas las validaciones de la evaluación anterior: el
> código CAF-000 único, el precio entre $100 y $20.000 y el stock no negativo. Los errores van
> en JSON por campo. Eliminar una categoría con productos o un producto que está en un pedido
> responde 409, no 500. Agrega la búsqueda y los filtros por parámetros.

**Lo que obtuve:**
- `ModelViewSet` de categorías (`8b8b60d`) y productos (`34aa88d`), con un mixin que convierte
  el `ProtectedError` de la base de datos en un 409.
- Permisos por rol: el cliente solo lee y el encargado modifica (`76dee94`).
- Filtros `q`, `categoria` y `disponible`, validados con un serializer: un valor inválido
  responde 400 y nombra el parámetro (`257428c`).

**Qué acepté, corregí o descarté:**
- En el commit de categorías, cualquier usuario con token podía crear y eliminar. Lo vi al
  revisarlo y pedí los permisos por rol en un commit propio antes de seguir (error 2).
- Acepté que el cliente reciba 404 al pedir una categoría inactiva o un producto no disponible,
  en vez de 403, para que no sepa que existen.

### RF-04 · Pedidos y control de acceso

**Lo que pedí:**
> Que el cliente cree pedidos por la API con las mismas reglas de antes: retiro entre 08:00 y
> 18:00 con 20 minutos de anticipación, máximo 10 unidades y todo o nada si falta stock. El
> cliente solo ve sus pedidos: uno ajeno da 404. Puede cancelar un Pendiente y se repone el
> stock. El encargado ve los pedidos del día y los avanza en orden, sin saltarse estados. Si
> un rol usa algo que no es suyo, 403.

**Lo que obtuve:**
- Las reglas quedaron en `services.py`, que comparten las páginas de Django y la API. La
  creación es una transacción atómica que bloquea las filas de los productos y descuenta el
  stock de forma condicional, así que dos compras simultáneas no dejan el stock negativo
  (`7c566d0`).
- El historial filtra por el cliente del token, así que un pedido ajeno responde 404 (`06cf7f4`).
- La cancelación repone el stock (`d8e5d3e`), y el avance de estados solo acepta el estado
  siguiente y, si no, responde 409 (`30cc0f0`).

**Qué acepté, corregí o descarté:**
- Le pedí probar los casos a mano además de las pruebas automáticas. En la prueba de "sin stock"
  usó un producto que tenía 23 unidades, así que el caso no probaba nada (error 4).
- Acepté que el precio, el total, el cliente y el estado los calcule el servidor, aunque React
  los envíe.

### RF-05 · React: sesión y navegación

**Lo que pedí:**
> Crea la app React con Vite. Login con mensajes de error, el token se agrega solo a cada
> petición y se renueva cuando vence. Sin sesión, las rutas llevan al login, y cada rol ve solo
> sus pantallas. El menú muestra el usuario, el rol y el botón para cerrar sesión.

**Lo que obtuve:**
- `api.js` agrega `Authorization: Bearer`. Ante un 401 renueva el token una sola vez, aunque
  fallen varias peticiones a la vez, y repite la petición. Si no puede renovarlo, cierra la
  sesión (`ec8562f`).
- `RutaProtegida` y `SoloRol` protegen las rutas, y el menú muestra el usuario y el rol
  (`f91011f`).

**Qué acepté, corregí o descarté:**
- Acepté guardar los tokens en `localStorage`. Le pregunté si era seguro: explicó el riesgo
  de XSS y que la protección real está en la API, porque React solo oculta pantallas.

### RF-06 · React: funcionalidades

**Lo que pedí:**
> Las pantallas del cliente: catálogo con búsqueda, filtro, precios en pesos y agotados
> marcados; carrito con contador en el menú; confirmación del pedido y Mis pedidos con
> cancelación. Las del encargado: gestión de productos y pedidos del día. Los errores de la
> API se muestran bajo cada campo, con estados de carga.

**Lo que obtuve:**
- Catálogo (`ce66f86`), carrito (`20b647f`), confirmación (`42ea078`) y Mis pedidos
  (`d07886b`).
- Gestión de productos (`6711357`) y pedidos del día (`8a68eeb`) del encargado.

**Qué acepté, corregí o descarté:**
- Al probar el carrito encontré que, con clics seguidos, se agregaban menos unidades de las
  pedidas. Se corrigió en un commit propio (error 1).
- El límite de 10 unidades y el stock también se validan en React, pero solo para avisar antes:
  verifiqué que la API los valida igual.

### RF-07 · Despliegue

**Lo que pedí:**
> Publica la API y el front en servicios gratuitos. El front va en Cloudflare Pages y la API en
> Render. DEBUG desactivado, sin errores de CORS y las rutas de React tienen que recargar bien.
> Yo inicio sesión en los servicios y tú haces el resto.

**Lo que obtuve:**
- `render.yaml` (Blueprint de Render) con gunicorn, WhiteNoise, `SECRET_KEY` generada por Render
  y `DEBUG=False` (`d043099`).
- La configuración de Cloudflare Pages con `VITE_API_URL` y `_redirects` para que las rutas
  recarguen (`47223a0`).
- Una verificación de punta a punta: login desde pages.dev, CORS, 401 sin token, 404 sin la
  página de depuración, archivos estáticos y recarga de rutas.

**Qué acepté, corregí o descarté:**
- La IA preparó la API para PostgreSQL en Supabase y llegó a crear el proyecto. Lo descarté y
  volví a SQLite (error 5).
- Acepté que en el plan gratuito la base vuelva a los datos de prueba en cada reinicio, y lo
  documenté en el README.

## Errores de la IA detectados y cómo los resolví

### Error 1: el carrito perdía unidades con clics seguidos

- **Qué pasó:** al hacer varios clics rápidos en «Agregar», el carrito quedaba con menos unidades
  de las pedidas. El código calculaba cada cantidad nueva a partir de un estado de React que
  todavía no se había actualizado.
- **Cómo lo detecté:** probando el catálogo en el navegador.
- **Cómo lo resolví:** le pedí corregirlo en un commit aparte. Ahora cada cambio se calcula
  sobre el estado más reciente (`9140ffb`, *Corrige el carrito al agregar productos con clics
  seguidos*).

### Error 2: un cliente podía modificar el catálogo

- **Qué pasó:** en el commit de los endpoints de categorías (`8b8b60d`), cualquier usuario con un
  token válido, incluido un cliente, podía crear, editar y eliminar categorías.
- **Cómo lo detecté:** al revisar el commit antes de aprobarlo. La IA lo dejó para un paso
  posterior, pero el RF-04 exige 403 por rol, así que no podía quedar abierto.
- **Cómo lo resolví:** se agregó el permiso `SoloEncargadoModifica` en un commit propio
  (`76dee94`), con pruebas que exigen 403 para el cliente.

### Error 3: contraseña de prueba imposible de recordar

- **Qué pasó:** la IA generó una contraseña aleatoria para los usuarios de prueba y no la
  mostraba. No pude ingresar y el profesor tampoco habría podido probar el sitio publicado.
- **Cómo lo detecté:** al intentar ingresar a la aplicación.
- **Cómo lo resolví:** pedí una contraseña simple, solo para las cuentas de demostración
  (`Fiores2026`), y que quedara en el README (`b6e2669`). Sigue leyéndose desde `DEMO_PASSWORD`.
  La `SECRET_KEY` sigue fuera del repositorio.

### Error 4: una prueba manual que no probaba lo que decía

- **Qué pasó:** en las pruebas manuales del RF-04, el caso «pedido sin stock» usó un producto
  con 23 unidades, así que el pedido se creó y el caso quedó sin probar.
- **Cómo lo detecté:** revisando la respuesta, que fue 201 y no el error esperado.
- **Cómo lo resolví:** se repitió el caso con un producto de poco stock y respondió 400 sin crear
  el pedido. Después se restauró la base de datos.

### Error 5: una base de datos externa que no hacía falta

- **Qué pasó:** para el despliegue, la IA preparó la API para PostgreSQL en Supabase, creó el
  proyecto y dejó el commit con el mensaje *Prepara la API para publicarla en Render con
  PostgreSQL* (`d043099`). Eso sumaba otro servicio, otra contraseña y el riesgo de que Supabase
  pausara el proyecto por inactividad.
- **Cómo lo detecté:** cuando explicó lo que significaba mantener Supabase, decidí que no lo
  necesitábamos.
- **Cómo lo resolví:** volví a SQLite (`2819c08`) y le pedí eliminar el proyecto de Supabase.
  El mensaje del commit `d043099` quedó como está, para no reescribir la historia; esta
  bitácora aclara que la base final es SQLite.

### Otros hallazgos

- **El encargado no ve nada en Django Admin:** `cargar_datos` le da `is_staff` para el rol, pero
  no le asigna permisos sobre los modelos. Para el Admin se usa un superusuario creado con
  `createsuperuser`, como explica el README.
- **El login fallaba en local:** había dos servidores escuchando en el puerto 8000. La IA lo
  encontró, se cerró el sobrante y el login funcionó.

## Conclusión

La IA escribió la mayor parte del código. El control lo mantuve con la revisión de cada commit
antes de aprobarlo y con las pruebas en el navegador y contra la API. También decidí qué
corregir y qué descartar. Las 201 pruebas automáticas cubren las reglas que exige la evaluación.
