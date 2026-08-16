# TFM OSINT — Panel de gestión de APIs

Aplicación web OSINT para la agregación multi-fuente de indicadores mediante gestión
declarativa de APIs de servicios OSINT de terceros (Shodan, VirusTotal, Hunter.io, 
AlienVault OTX, SecurityTrails...). 
Cubre las dos partes del TFM, ambas implementadas: la **gestión** de las APIs
(alta, prueba y documentación de cada fuente) y la **búsqueda OSINT**, que ante un
indicador detecta su tipo, consulta en paralelo todas las fuentes activas
compatibles y agrega los resultados en un informe HTML.

## Arquitectura

Un único proyecto **Django 5** (sin build de frontend):

- **Interfaz web** — Django templates renderizadas en el servidor, con
  **Bootstrap 5 por CDN** y autenticación **por sesión**. Es la forma principal
  de usar la aplicación.
- **Motor de búsqueda** (`servicios/busqueda.py`) — detecta el tipo del indicador,
  selecciona las fuentes activas compatibles, las consulta en paralelo y agrega
  los resultados.
- **Base de datos** — SQLite.
- **Cliente genérico** (`servicios/cliente.py`) — construye y lanza la petición
  a cualquier API a partir de su descriptor. Es el motor del botón "Probar" y de
  la búsqueda multi-fuente.

## Puesta en marcha (desarrollo)

Una sola terminal, solo Django:

```bash
cd backend
pyenv activate osint          # entorno virtual del proyecto
pip install -r requirements.txt
python manage.py migrate           # crea la base de datos SQLite (db.sqlite3)
python manage.py seed_servicios    # carga servicios de ejemplo (idempotente)
python manage.py createsuperuser   # crea el usuario administrador (ver abajo)
python manage.py runserver
```

La base de datos **SQLite se genera automáticamente** al ejecutar `migrate`
(fichero `backend/db.sqlite3`); no está incluida en el repositorio.

### Crear el usuario administrador

Para poder acceder al panel necesitas un usuario. Créalo con:

```bash
python manage.py createsuperuser
```

Te pedirá **nombre de usuario, correo (opcional) y contraseña**. Ese usuario
sirve tanto para el panel (<http://127.0.0.1:8000/>) como para el admin de Django
(`/admin/`).

Abre <http://127.0.0.1:8000/>, inicia sesión con ese usuario y gestiona los
servicios.

## Uso

- **Listado** (`/`) — tabla de servicios con su categoría, autenticación, inputs
  aceptados, estado y el resultado del último test.
- **Nuevo / Editar** — formulario que se adapta a cada API: método HTTP, formato
  del cuerpo, dónde viaja la key, parámetros fijos y el **mapa de inputs** (por
  cada tipo de dato, cómo se manda y qué parámetros extra fijar).
- **Probar** — lanza una consulta real a la API con un input de ejemplo y muestra
  la petición construida y la respuesta. El veredicto se guarda y se ve en la
  columna *Test* del listado.
- **Buscar** (`/buscar/`) — introduce un indicador; el sistema detecta su tipo,
  consulta a la vez todas las fuentes activas compatibles y muestra un informe
  agregado, descargable en HTML.
- **Histórico** (`/historico/`) — cada búsqueda se guarda automáticamente (usuario,
  fecha, tipo, dato y el informe generado) para recuperarla o descargarla después.

## Modelo de datos (`ServicioAPI`)

Describe la petición completa a cada fuente, no solo las credenciales:

| Campo | Descripción |
|-------|-------------|
| `nombre` / `descripcion` | Identificación del servicio |
| `url_base` / `endpoint` | Base y ruta (con `{input}` para incrustar el valor) |
| `metodo_http` / `formato_body` | Verbo y serialización del cuerpo (form/json) |
| `api_key` | Clave de acceso (ver nota de seguridad) |
| `metodo_auth` / `nombre_parametro_auth` | Cómo viaja la key (query, cabecera, bearer, body, HTTP Basic) |
| `parametros_fijos` | Constantes que se envían siempre |
| `inputs` | Por cada tipo aceptado: dónde va el valor y qué parámetros extra fijar — clave para el enrutado de las búsquedas |
| `tipos_input` | Lista plana derivada de `inputs` (para filtrar y pintar) |
| `categoria` | IP, DNS, email, malware, persona, empresa, otro |
| `ultimo_test*` | Resultado de la última prueba (fecha, ok, status, detalle) |
| `activo` | Habilitado o no |

## Rutas principales

| Ruta | Descripción |
|------|-------------|
| `/` | Listado de servicios |
| `/nuevo/`, `/<id>/editar/` | Alta y edición de una fuente |
| `/<id>/probar/` | Probar la API |
| `/buscar/` | Búsqueda OSINT multi-fuente + informe |
| `/historico/` | Histórico de búsquedas guardadas |
| `/login/`, `/logout/` | Sesión |
| `/admin/` | Administración de Django |

## Notas de seguridad (mejoras futuras)

- La `api_key` se guarda **en texto plano** en la base de datos, aceptable para
  un prototipo local. En producción debería cifrarse en reposo.
- El botón "Probar" hace que el **servidor** lance peticiones a URLs guardadas en
  la base de datos (patrón SSRF). Aceptable con fuentes dadas de alta por el
  propio administrador; en un despliegue real convendría restringirlo.
