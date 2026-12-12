# Rikuy Backend

Rikuy es un proyecto del equipo D^2 para DevFest Lima. El objetivo es acompañar a las familias en la prevención del dengue mediante inspecciones de vivienda, IA multimodal y recomendaciones basadas en fuentes oficiales.

La versión 0.2.0 ofrece la base HTTP en FastAPI y Uvicorn, configuración con Pydantic y Pydantic Settings, pruebas con Pytest y la infraestructura de Firebase Admin y Cloud Firestore. Las políticas de privacidad, seguridad e IA responsable de la Parte 01.1 se aplican a la integración. Firebase Authentication corresponde a la Parte 03.

El único directorio activo de desarrollo es `D:\RIKUY\backend`. La Parte 02 se consolidó allí. Las etapas futuras reutilizan este directorio y guardan sus ZIP acumulativos en `D:\RIKUY\versiones`. La instalación del SDK y la validación externa de Firestore siguen pendientes. [Estado de verificación](CHANGELOG.md)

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
| `APP_VERSION` | `0.2.0` |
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
.\.venv\Scripts\python.exe -m pytest -m 'not integration'
```

Las pruebas unitarias y de regresión usan FastAPI TestClient, archivos temporales y dobles del SDK. La prueba de integración requiere un emulador local y activación explícita. [Comandos de integración](docs/FIREBASE_SETUP.md#firestore-emulator-en-windows)

## Estructura

```text
backend/
├── app/
│   ├── api/          Rutas del sistema
│   ├── core/         Configuración y ciclo de vida de Firebase
│   ├── infrastructure/firestore/  Cliente y sonda de lectura
│   ├── __main__.py   Arranque local
│   └── main.py       Aplicación FastAPI
├── tests/            Contratos HTTP, CORS, configuración, SDK y prueba del emulador
├── docs/             Arquitectura, roadmap y políticas
├── .env.example
├── .gitignore
├── firebase.json
├── firestore.rules
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
├── AGENTS.md
├── CHANGELOG.md
└── README.md
```

## Seguridad

Mantén `.env` y las credenciales fuera del código y los ZIP. Los orígenes CORS se expresan como una lista JSON de orígenes HTTP(S) explícitos, sin barras finales. Actualmente se permite `GET`; el middleware maneja el preflight y admite el encabezado `Authorization`. El envío de credenciales por CORS está deshabilitado. Configuraremos los dominios de producción en su etapa. La configuración local usa loopback y `DEBUG=false`.

## Privacidad y uso de IA

Rikuy prohíbe almacenar fotografías, videos, audios y fotogramas de viviendas. Las futuras inspecciones los procesarán de forma temporal y guardarán únicamente reportes estructurados autorizados. La verificación de correcciones partirá del hallazgo previo y la acción recomendada. Cualquier comparación directa se realizará con ambas fotos en una sola solicitud temporal.

La evaluación del proveedor, la autorización informada y las pruebas de privacidad y seguridad serán requisitos para habilitar los flujos correspondientes. La demostración se limitará a contenido sintético o preparado por el equipo, sin datos personales identificables ni información confidencial.

Consulta las políticas de [privacidad](docs/PRIVACY.md), [uso responsable de IA](docs/RESPONSIBLE_AI.md) y [seguridad](docs/SECURITY.md), la [arquitectura](docs/ARCHITECTURE.md), el [roadmap](docs/ROADMAP.md) y el [registro de cambios](CHANGELOG.md).
