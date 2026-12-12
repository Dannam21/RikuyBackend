# Rikuy Backend

Rikuy es un proyecto del equipo D^2 para DevFest Lima. El objetivo es acompañar a las familias en la prevención del dengue mediante inspecciones de vivienda, IA multimodal y recomendaciones basadas en fuentes oficiales.

La versión 0.3.0 incorpora validación de Firebase ID Tokens y operaciones sobre perfiles, viviendas, ambientes, ubicación opcional, consentimientos e inspecciones iniciales. FastAPI, Uvicorn, Pydantic, Firebase Admin SDK 7.8.0 y Google Cloud Firestore 2.34.2 forman la base de ejecución. [Contrato API](docs/API_CONTRACT.md) · [Registro de cambios](CHANGELOG.md)

El único directorio activo de desarrollo es `D:\RIKUY\backend`. El equipo usa Git y GitHub para revisar y versionar cambios de cada bloque.

## Instalación en Windows

Desde la carpeta `backend`, usa PowerShell y Python 3.11 o superior. La instalación de referencia usa Python 3.14.3. Ejecuta la creación del entorno cuando aún no exista `.venv`.

```powershell
Set-Location D:\RIKUY\backend
python --version
if (-not (Test-Path -LiteralPath .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

`requirements-dev.txt` instala también las dependencias del servicio. Para una instalación de ejecución únicamente, usa `-r requirements.txt`. Los comandos usan el intérprete del entorno directamente y funcionan sin activar scripts de PowerShell.

## Configuración y ejecución

El servicio incluye valores locales. Para personalizarlos, copia la plantilla junto a este README y edita `.env`. Las variables del proceso tienen precedencia.

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

| Variable | Valor predeterminado |
| --- | --- |
| `APP_NAME` | `Rikuy Backend` |
| `APP_VERSION` | `0.3.0` |
| `APP_ENV` | `development`. También admite `test`, `staging` y `production`. |
| `DEBUG` | `false` |
| `API_HOST` | `127.0.0.1` |
| `API_PORT` | `8000`, dentro del intervalo 1–65535 |
| `CORS_ORIGINS` | `["http://localhost:3000","http://127.0.0.1:3000"]` |
| `FIREBASE_ENABLED` | `false`. Habilita Firebase si se configura el proyecto. |
| `FIREBASE_PROJECT_ID` | Vacío. Usa `demo-rikuy` con el emulador. |
| `FIREBASE_CREDENTIALS_PATH` | Vacío. Una ruta local autorizada debe ser absoluta y externa al espacio de trabajo. |
| `FIREBASE_DATABASE_ID` | `(default)` |
| `FIRESTORE_EMULATOR_HOST` | Vacío. Ejemplo `127.0.0.1:8080` para `development` o `test`. |
| `FIREBASE_REQUIRED` | `false`. Exige habilitar e inicializar Firebase al arrancar. |
| `FIRESTORE_TIMEOUT_SECONDS` | `5`, mayor que cero y como máximo `30`. |
| `FIREBASE_AUTH_TIMEOUT_SECONDS` | `10`, mayor que cero y como máximo `30`. |
| `PRIVACY_NOTICE_VERSION` | `mvp-1`, identificador de la versión del aviso que muestra el frontend. |

Inicia Uvicorn con el comando que aplica `API_HOST` y `API_PORT`. Detén el servidor con Ctrl+C.

```powershell
.\.venv\Scripts\python.exe -m app
```

| Método y ruta | Función |
| --- | --- |
| `GET /` | Nombre, versión, descripción y ruta de documentación |
| `GET /health` | Estado del proceso y versión. HTTP 200 mientras atiende solicitudes. |
| `GET /ready` | Estado de Firestore. HTTP 200 en `disabled` o `available`, HTTP 503 en `unavailable`. |
| `GET /docs` | Swagger UI |
| `GET /redoc` | ReDoc |
| `GET /openapi.json` | Contrato OpenAPI |

Abre [Swagger UI](http://127.0.0.1:8000/docs) o [ReDoc](http://127.0.0.1:8000/redoc). Las páginas interactivas cargan sus recursos de un CDN.

La preparación de un proyecto externo, las credenciales y el emulador se explican en la [guía de Firebase](docs/FIREBASE_SETUP.md). Consulta el [registro de cambios](CHANGELOG.md) para conocer la validación efectuada.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest -ra --basetemp ".pytest_tmp_$([guid]::NewGuid().ToString('N'))" -p no:cacheprovider
.\.venv\Scripts\python.exe -m pip check
```

Las pruebas unitarias y de regresión usan FastAPI TestClient, archivos temporales y dobles del SDK. La prueba de integración requiere un emulador local y activación explícita. [Comandos de integración](docs/FIREBASE_SETUP.md#firestore-emulator-en-windows)

## Estructura

```text
backend/
├── app/
│   ├── api/          Rutas del sistema
│   ├── core/         Configuración, ciclo de vida de Firebase y seguridad
│   ├── infrastructure/firestore/  Cliente, repositorio y sonda de lectura
│   ├── modules/      Usuarios, viviendas, ambientes, GPS, consentimientos e inspecciones
│   ├── __main__.py   Arranque local
│   └── main.py       Aplicación FastAPI
├── tests/            Contratos HTTP, CORS, configuración, SDK y prueba del emulador
├── docs/             Arquitectura, roadmap y políticas
├── .env.example
├── .gitignore
├── firebase.json
├── firestore.rules
├── firestore.indexes.json
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
├── AGENTS.md
├── CHANGELOG.md
└── README.md
```

## Seguridad

Mantén las credenciales de servicio fuera del espacio de trabajo y deja `.env` fuera de Git. CORS admite orígenes HTTP(S) explícitos, `Authorization` y `Content-Type` para los métodos de la API. El envío de cookies por CORS está deshabilitado. La configuración local usa loopback y `DEBUG=false`. [Controles y pendientes](docs/SECURITY.md)

## Privacidad y uso de IA

Rikuy prohíbe almacenar fotografías, videos, audios y fotogramas de viviendas. Las futuras inspecciones los procesarán de forma temporal y guardarán únicamente reportes estructurados autorizados. La verificación de correcciones partirá del hallazgo previo y la acción recomendada. Cualquier comparación directa se realizará con ambas fotos en una sola solicitud temporal.

La evaluación del proveedor, la autorización informada y las pruebas de privacidad y seguridad serán requisitos para habilitar los flujos correspondientes. La demostración se limitará a contenido sintético o preparado por el equipo, sin datos personales identificables ni información confidencial.

Consulta las políticas de [privacidad](docs/PRIVACY.md), [uso responsable de IA](docs/RESPONSIBLE_AI.md) y [seguridad](docs/SECURITY.md), la [arquitectura](docs/ARCHITECTURE.md), el [roadmap](docs/ROADMAP.md) y el [registro de cambios](CHANGELOG.md).
