# Configurar Gemini para la demostración

Fuentes y catálogo consultados el **12 de diciembre de 2026**. La integración usa el SDK oficial de Python `google-genai==3.9.0` con `generate_content` asíncrono para fotos y video. En Windows se verificaron CPython 3.14.3, Pillow 13.0.0, PyAV 19.1.0, python-multipart 0.0.34 y httpx2 2.18.1. Para repetir la instalación en Windows x64 usa Python 3.12 o superior compatible con las ruedas fijadas. PyAV incluye las bibliotecas FFmpeg que usa el proyecto. [SDK de Google](https://pypi.org/project/google-genai/3.9.0/) · [Ruedas de PyAV](https://pypi.org/project/av/19.1.0/) · [Documentación de Gemini](https://aistudio.google.com/docs/get-started)

| Uso | Variable | Modelo predeterminado | Evidencia |
| --- | --- | --- | --- |
| Fotos | `GEMINI_MODEL_IMAGE` | `gemini-3.8-flash` | El catálogo documenta entradas de imagen y respuesta estructurada con JSON Schema. |
| Video grabado | `GEMINI_MODEL_VIDEO` | `gemini-3.8-flash` | El catálogo documenta entrada de video y respuesta estructurada. Rikuy usa video MP4 inline sin audio. |
| Live | `GEMINI_LIVE_MODEL` | `gemini-4-live` | Identificador oficial confirmado. Corresponde al WebSocket Live con salida de audio nativa. |

El catálogo documenta las capacidades generales. El acceso y las modalidades reales de la clave del equipo siguen pendientes de una prueba autorizada. [Gemini 3.8 Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash) · [Imágenes](https://aistudio.google.com/docs/image-understanding) · [Video](https://aistudio.google.com/docs/video-understanding) · [Salidas estructuradas](https://aistudio.google.com/docs/structured-output) · [Gemini 4 Live](https://aistudio.google.com/docs/models/gemini-4-live)

## Google AI Studio y clave local

1. Abre **Google AI Studio → API Keys**. Selecciona el proyecto de Gemini acordado con el equipo. Comprueba su ID en **Projects**. El proyecto que contiene la clave de Gemini y el proyecto Firebase `rikuy-55955` pueden ser distintos y tienen cuotas independientes. [Google AI Studio](https://aistudio.google.com/) · [API Keys](https://aistudio.google.com/apikey)
2. Confirma en **Usage / Rate limits** el proyecto, el plan y el saldo de cuota. En **Google Cloud Console → Billing → My projects** comprueba el estado de facturación sin modificarlo. Consulta las condiciones oficiales para la región desde la que hará las llamadas el backend. Perú figura en la lista de regiones elegibles. La cuota concreta del equipo se confirma en AI Studio. [Cuotas activas](https://aistudio.google.com/rate-limit) · [Regiones admitidas](https://aistudio.google.com/docs/available-regions)
3. Usa una clave nueva autorizada para el backend. Si necesitas rotar una expuesta, configura la sustituta en privado, reinicia y verifica la clave nueva. Después, revoca la anterior desde la administración de claves con autorización del equipo. [Gestión y restricciones de claves](https://aistudio.google.com/docs/api-key)
4. Desde `D:\RIKUY\backend` crea `.env` solamente si falta. Si ya existe, agrega o cambia solo sus variables GEMINI. Introduce la clave directamente en el archivo, fuera del chat, de Git, de logs y de toda variable `NEXT_PUBLIC`.

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-dev.txt
```

```dotenv
GEMINI_ENABLED=true
GEMINI_API_KEY=
GEMINI_MODEL_IMAGE=gemini-3.8-flash
GEMINI_MODEL_VIDEO=gemini-3.8-flash
GEMINI_LIVE_MODEL=gemini-4-live
GEMINI_DEMO_MODE=true
GEMINI_PRIVATE_MEDIA_ALLOWED=false
```

Pon la clave en el valor vacío de la segunda línea localmente. Conserva las variables de Firebase. Las rutas HTTP requieren Firebase Authentication y Firestore, mientras que los diagnósticos de Gemini son independientes. Usa el modo demo solo en un entorno de desarrollo o pruebas. El backend únicamente admite para análisis los bytes exactos que genera para la demostración.

## Diagnóstico sin cuota y pruebas autorizadas

```powershell
.\.venv\Scripts\python.exe -m scripts.check_gemini
.\.venv\Scripts\python.exe -m scripts.check_gemini_live
```

Los comandos anteriores comprueban la configuración local sin peticiones externas. Tras la autorización explícita del equipo para consumir cuota, y con la clave configurada, usa los comandos siguientes. Cada capacidad se verifica de forma independiente y usa contenido sintético.

```powershell
.\.venv\Scripts\python.exe -m scripts.check_gemini --remote
.\.venv\Scripts\python.exe -m scripts.check_gemini --remote --images
.\.venv\Scripts\python.exe -m scripts.check_gemini --remote --video
.\.venv\Scripts\python.exe -m scripts.check_gemini_live --remote --frame
```

El catálogo puede confirmar credencial y acciones anunciadas. Las pruebas de generación validan la respuesta contra el esquema del proyecto. La prueba Live abre y cierra una sesión y comprueba la recepción de audio. Con `--frame` envía una imagen, aunque recibir audio por sí solo no verifica la exactitud de la interpretación visual. Ningún script imprime contenido del modelo o credenciales.

## Costos, límites y tratamiento

- En la fecha de revisión, la tabla oficial ofrece nivel gratuito para Gemini 3.8 Flash estándar y Gemini 4 Live sujeto a elegibilidad y cuota. Flash estándar publicaba USD 0,75 de entrada y USD 3,75 de salida por millón de tokens hasta el 31 de diciembre de 2026. Live publicaba, entre otras tarifas, USD 1,00 por millón de tokens de entrada de imagen/video y USD 12,00 por millón de tokens de audio de salida en el nivel de pago. No se verificaron cargos ni cupos del equipo. [Precios oficiales](https://aistudio.google.com/docs/pricing) · [Límites oficiales](https://aistudio.google.com/docs/rate-limits)
- Google publica para `gemini-4-live` una referencia de 65 000 tokens por minuto para el nivel gratuito estándar. AI Studio muestra los límites efectivos del proyecto. Los límites internos de Rikuy son distintos. [Cuotas oficiales de Gemini 4 Live](https://aistudio.google.com/docs/rate-limits#gemini-4-live) · [Límites internos](AI_ARCHITECTURE.md)
- La petición inline de video debe quedar por debajo de 20 MB, incluido el texto y la codificación. Rikuy limita bytes binarios a 12 MiB como máximo para dejar espacio a Base64 y al JSON. La implementación no usa Files API. [Video inline](https://aistudio.google.com/docs/video-understanding)
- Los términos del nivel gratuito permiten uso de entradas y salidas para mejoras y revisión humana en los supuestos aplicables. La política general de abuso publica 55 días de retención de prompts, contexto y salidas. El alcance concreto del monitoreo y las transferencias del proyecto requiere revisión antes de usar datos privados. El consentimiento de la persona no sustituye esa revisión. [Términos](https://aistudio.google.com/docs/terms) · [Monitoreo](https://aistudio.google.com/docs/usage-policies) · [Retención](https://aistudio.google.com/docs/zdr)
