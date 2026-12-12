# Configurar Firebase y Cloud Firestore

El Bloque 02 usa el cliente Firestore de servidor y Firebase Authentication. Ejecuta los comandos desde `D:\RIKUY\backend`. El proyecto existente informado por el equipo es **Rikuy**, ID `rikuy-55955`, plan Spark y Firestore Standard con base `(default)`. Las secciones de creación son aplicables a futuros ambientes de desarrollo autorizados. Para el proyecto existente, confirma la configuración en la consola.

## 1. Abrir Firebase Console

Abre Firebase Console e inicia sesión con la cuenta autorizada por el equipo. [Firebase Console](https://console.firebase.google.com/)

## 2. Confirmar el proyecto

Selecciona el proyecto **Rikuy** en la consola. Confirma el ID `rikuy-55955` en **Configuración del proyecto → General** y abre **Firestore Database** para confirmar **Standard** y `(default)`. [Configuración del Admin SDK](https://firebase.google.com/docs/admin/setup)

## 3. Google Analytics

En un futuro entorno de desarrollo, Google Analytics es opcional. El Bloque 02 usa Firestore y Firebase Authentication.

## 4. Crear la base de datos

1. En el menú **Build**, abre **Firestore Database** y selecciona **Create database**.
2. Selecciona **Standard edition**, **modo nativo de Firestore** y la base `(default)`.
3. Acordar la ubicación antes de confirmar. La región o multirregión incide en latencia, disponibilidad, costos, transferencias internacionales y la ubicación futura de Cloud Run. Cambiar la ubicación de una base existente puede requerir migración.
4. Para las reglas iniciales selecciona **Start in production mode**, que deniega lecturas y escrituras desde clientes web y móviles. Confirma la creación.
5. En la pestaña **Rules** verifica que la política efectiva deniegue todo acceso directo. Si hay que cambiarla, solicita autorización antes de publicar manualmente el contenido de `firestore.rules` para la base seleccionada. El archivo local también se usa en el emulador. Las bibliotecas de servidor usan IAM y FastAPI debe controlar la autorización de sus usuarios en las etapas de negocio. [Inicio de Firestore Standard](https://firebase.google.com/docs/firestore/quickstart) · [Ubicaciones](https://firebase.google.com/docs/firestore/locations) · [Reglas de seguridad](https://firebase.google.com/docs/firestore/security/get-started)

## 5. Consultar el Project ID

Abre **Configuración del proyecto → General → ID del proyecto**. Copia ese identificador en `FIREBASE_PROJECT_ID` de tu `.env`. Para el emulador, usa `demo-rikuy`.

## 6. Elegir credenciales

- **Desarrollo con ADC.** Con Google Cloud CLI disponible y autorización, `gcloud auth application-default login` sirve para comprobar Firestore con la identidad autorizada. Firebase Authentication requiere una identidad de servicio o ADC de usuario mediante un cliente OAuth de escritorio propio y autorización del equipo. El SDK usa ADC con `FIREBASE_CREDENTIALS_PATH` vacío. Si se usa `GOOGLE_APPLICATION_CREDENTIALS`, debe apuntar a un archivo externo con ruta absoluta. [Cómo funciona ADC](https://cloud.google.com/docs/authentication/application-default-credentials) · [Restricción de Firebase Authentication con ADC de usuario](https://firebase.google.com/docs/admin/setup#test-with-gcloud-end-user-credentials)
- **Archivo de cuenta de servicio autorizado.** En **Configuración del proyecto → Cuentas de servicio** identifica la cuenta. Para una cuenta existente y de privilegio mínimo, en Google Cloud Console abre **IAM y administración → Cuentas de servicio → cuenta autorizada → Claves → Agregar clave → Crear nueva clave → JSON**, únicamente si el equipo autorizó generar la clave y la política de la organización lo permite. Guarda el archivo en una carpeta privada fuera de `D:\RIKUY`, restringe su lectura a la identidad de desarrollo y configura su ruta absoluta. Evita compartir el archivo por chat, correo o GitHub. Si se expone, revoca la clave y sigue el procedimiento de incidentes. [Administración de claves](https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys)
- **Cloud Run en su etapa.** Asocia una identidad de servicio dedicada a la instancia. Configura `APP_ENV=production`, `FIREBASE_ENABLED=true` y `FIREBASE_REQUIRED=true`. Deja sin definir `FIRESTORE_EMULATOR_HOST`, `FIREBASE_CREDENTIALS_PATH` y `GOOGLE_APPLICATION_CREDENTIALS`. El código usa ADC. La sonda usa `BatchGetDocuments`, que requiere `datastore.entities.get`. El equipo debe asignar solo permisos necesarios para las operaciones autorizadas. [Identidad de servicio](https://docs.cloud.google.com/run/docs/configuring/services/service-identity) · [Permisos de Firestore](https://docs.cloud.google.com/firestore/native/docs/security/iam)

## 7. Preparar `.env`

Desde `D:\RIKUY\backend`, crea `.env` si todavía falta. Edita las variables después de copiar la plantilla. Las variables de proceso tienen precedencia. `ID_DEL_PROYECTO_AUTORIZADO` es un marcador que debes reemplazar.

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

```dotenv
APP_ENV=development
FIREBASE_ENABLED=true
FIREBASE_PROJECT_ID=ID_DEL_PROYECTO_AUTORIZADO
FIREBASE_CREDENTIALS_PATH=
FIREBASE_DATABASE_ID=(default)
FIRESTORE_EMULATOR_HOST=
FIREBASE_REQUIRED=false
FIRESTORE_TIMEOUT_SECONDS=5
FIREBASE_AUTH_TIMEOUT_SECONDS=10
PRIVACY_NOTICE_VERSION=mvp-1
```

Para la sonda del proyecto autorizado sustituye el marcador por `rikuy-55955`. Asegúrate de que `FIRESTORE_EMULATOR_HOST` esté ausente del entorno de proceso y quita cualquier valor de emulador de `.env`. Para desarrollo exclusivamente HTTP usa `FIREBASE_ENABLED=false` y `FIREBASE_REQUIRED=false`. Para la ruta de una clave autorizada puedes usar `C:/ruta-privada/archivo.json` como formato de ejemplo. Mantén `.env`, credenciales y trazas fuera de Git.

## 8. Ejecutar el backend en Windows

Usa la `.venv` existente desde `backend`. La instalación requiere acceso al índice de paquetes o ruedas compatibles de una fuente autorizada.

```powershell
Set-Location D:\RIKUY\backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "from importlib.metadata import version; from firebase_admin import firestore_async; print(version('firebase-admin'), version('google-cloud-firestore'))"
.\.venv\Scripts\python.exe -m app
```

Si la sesión de desarrollo deniega la conexión TCP a PyPI con `WinError 10013`, ejecuta los comandos de instalación y verificación en una sesión normal de PowerShell con acceso autorizado a PyPI. Puedes comprobar DNS y TCP 443 con `Test-NetConnection pypi.org -Port 443` y `Test-NetConnection files.pythonhosted.org -Port 443`. Mantén la validación TLS activa. [Códigos de Winsock](https://learn.microsoft.com/es-es/windows/win32/winsock/windows-sockets-error-codes-2)

## 9. Verificar FastAPI

En otra terminal de PowerShell, consulta los endpoints. Usa el puerto configurado si cambiaste `API_PORT`.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
Start-Process 'http://127.0.0.1:8000/docs'
```

| Ruta | Resultado esperado |
| --- | --- |
| `GET /health` | HTTP 200 con `status=ok`, `service=rikuy-backend` y `version=0.4.0` con la configuración predeterminada |
| `GET /ready` | HTTP 200 con `status=ready` y `dependencies.firestore=disabled` o `available` |
| `GET /ready` con fallo | HTTP 503 con `status=not_ready` y `dependencies.firestore=unavailable` |
| `GET /docs` | Swagger UI con ambos contratos |

`available` exige que una lectura termine con éxito, incluso si el documento consultado está ausente. La sonda funciona sin preparar documentos. El resultado interno se reutiliza durante dos segundos por proceso. La inicialización obligatoria fallida impide iniciar el servidor. Una caída de Firestore tras inicializar el cliente se refleja en `/ready` y permite seguir consultando `/health`.

Para validar un proyecto de desarrollo autorizado, confirma su Project ID, que la base `(default)` exista en modo nativo, que **Rules** deniegue el acceso directo y qué método de autenticación está autorizado. Con ADC activo, arranca el backend con el proyecto configurado y comprueba que `/health` retorne HTTP 200 y `/ready` retorne HTTP 200 con `dependencies.firestore=available`. Esa lectura acredita el permiso de la sonda. Las operaciones de escritura, actualización y eliminación en un proyecto real requieren autorización separada y un documento temporal sin datos personales.

## 10. Resolver problemas

| Síntoma o causa | Comprobación |
| --- | --- |
| Project ID incorrecto | Compara el ID de **Configuración → General** y verifica si el proceso está usando un valor anterior. |
| Firestore ausente o base distinta | Abre Firestore Database y comprueba el ID configurado y el modo nativo. |
| Credenciales ausentes o ruta inválida | Verifica ADC o confirma que la ruta absoluta externa exista y sea legible. Consulta errores de arranque sin compartir datos del proveedor. |
| IAM insuficiente | Haz que la persona responsable compruebe la identidad efectiva y `datastore.entities.get` en el entorno autorizado. Las reglas de cliente son independientes. |
| Inicialización duplicada | Usa el `FirebaseRuntime` del `lifespan` de FastAPI. Reutiliza `get_firestore_client()` dentro del mismo proceso. |
| Emulador inaccesible | Revisa Java, la salida de Firebase CLI, el puerto y que el backend use `demo-rikuy` y loopback. |
| Variables incorrectas | Revisa `.env` y los valores de proceso. En modo remoto, elimina `FIRESTORE_EMULATOR_HOST` del entorno de proceso, incluso si su valor fuera vacío. Reinicia tras cambiar la configuración o corregir un fallo de inicialización. |
| Red, timeout o cuota | Verifica el estado del servicio, red y cuota. Con el SDK ya inicializado, `/ready` vuelve a intentar la lectura al vencer la caché. |

## 11. Preparar Firebase Authentication

1. En **Firebase Console → Rikuy → Authentication**, selecciona **Comenzar** si aún aparece esa opción.
2. Abre **Método de inicio de sesión → Correo electrónico/contraseña**, habilita **Correo electrónico/contraseña** y selecciona **Guardar** cuando el equipo lo autorice.
3. Abre **Configuración del proyecto → General → Tus apps**. Selecciona la app web existente o **Añadir app → Web** para registrarla con autorización. Usa la configuración cliente en Next.js. Mantén separadas las credenciales privadas de Admin SDK.
4. En **Firestore Database → Rules**, revisa las reglas efectivas de `(default)`. En **Firestore Database → Indexes**, revisa el índice y la exención descritos en el modelo. La aplicación de la configuración local requiere autorización separada.
5. En **Google Cloud Console → IAM y administración → IAM**, identifica la cuenta del backend. Revisa permisos de Firestore para las operaciones autorizadas y de lectura de cuentas de Auth, incluida `firebaseauth.users.get` para comprobar revocación. Para la validación real, usa una cuenta sintética autorizada y un ID Token del SDK web. Evita mostrar el token o la respuesta privada en logs. Confirma que el flujo de autenticación y la sonda operan antes de autorizar escrituras de integración.

La verificación de revocación consulta Firebase Authentication en cada solicitud autenticada. El modo de emulador de Firestore se usa con dobles de identidad en las pruebas. El backend rechaza Auth si existe `FIREBASE_AUTH_EMULATOR_HOST`. [Proveedor de correo y contraseña](https://firebase.google.com/docs/auth/web/password-auth) · [Modelo de datos](FIRESTORE_SCHEMA.md)

## 12. Revisar costos

Consulta los planes Spark y Blaze y las cuotas vigentes de Firestore. La sonda remota realiza lecturas y puede consumir cuota según la frecuencia y el número de procesos. Mantén los cambios de facturación, el plan y los métodos de pago bajo aprobación del equipo. [Precios de Firebase](https://firebase.google.com/pricing) · [Cuotas de Firestore](https://firebase.google.com/docs/firestore/quotas)

## Firestore Emulator en Windows

Usa Node.js 22 y Java JDK 21 o superior para preparar el emulador. La guía general indica JDK 11 como mínimo y la documentación de Firestore anuncia el requisito de JDK 21. Java 8 queda por debajo de ambos. La configuración usa Firestore en `127.0.0.1:8080` y Emulator UI en `127.0.0.1:4000`. `npx.cmd` ejecuta la CLI bajo demanda sin instalarla globalmente. Puede descargar la CLI y el JAR en el primer arranque. Los proyectos `demo-*` son locales y no requieren iniciar sesión para este emulador. [Firebase CLI](https://firebase.google.com/docs/cli) · [Configuración de Emulator Suite](https://firebase.google.com/docs/emulator-suite/install_and_configure) · [Conexión al emulador de Firestore](https://firebase.google.com/docs/emulator-suite/connect_firestore)

Ejecuta estos comandos desde `backend` en la primera terminal.

```powershell
node --version
java -version
npx.cmd --yes firebase-tools emulators:start --only firestore --project demo-rikuy
```

Configura `.env` con este bloque y arranca FastAPI en otra terminal.

```dotenv
APP_ENV=development
FIREBASE_ENABLED=true
FIREBASE_PROJECT_ID=demo-rikuy
FIREBASE_CREDENTIALS_PATH=
FIREBASE_DATABASE_ID=(default)
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080
FIREBASE_REQUIRED=false
FIRESTORE_TIMEOUT_SECONDS=5
```

Ejecuta la prueba de integración de forma explícita. Usa un documento temporal sin datos personales en `_integration_tests`, verifica la creación, lectura y actualización y lo borra en `finally`. Se confirma su ausencia mediante una lectura posterior. Detén el emulador con Ctrl+C cuando termines.

```powershell
.\.venv\Scripts\python.exe -m pytest -m 'not integration'
$env:RIKUY_TEST_FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
try {
    .\.venv\Scripts\python.exe -m pytest -m integration
} finally {
    Remove-Item Env:RIKUY_TEST_FIRESTORE_EMULATOR_HOST
}
```
