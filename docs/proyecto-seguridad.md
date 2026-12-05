# Proyecto de Seguridad de Sistemas 2-2026 — LabLend

## 1. Carátula

**Universidad Católica Boliviana "San Pablo"**

Ingeniería de Sistemas

**SIS 321 Seguridad de Sistemas**

Evaluación final basada en proyectos

**Proyecto: Reingeniería de seguridad del sistema LabLend**

Sistema de inventario y préstamo de equipos de laboratorio

**Docente:** Mgr. Ing. Lourdes Peredo Quiroga

**Grupo:** [PENDIENTE (equipo): nombre del grupo]

**Integrantes:** [PENDIENTE (equipo): nombre y apellido de cada integrante]

**Lugar y fecha:** [PENDIENTE (equipo): ciudad y fecha de entrega]

> **PENDIENTE (equipo) — verificar la sigla.** El enunciado final está
> encabezado como **SIS 321 Seguridad de Sistemas**; la versión anterior de
> este documento decía SIS-325 Ética y Seguridad de Sistemas. Aquí se puso la
> del enunciado. Confirmar cuál corresponde antes de entregar.

## 2. Introducción

LabLend es un sistema que digitaliza el inventario y el préstamo de equipos de un laboratorio universitario, y este proyecto aplica sobre él una reingeniería de seguridad. Cuando el préstamo se controla en cuadernos u hojas de cálculo, se pierde la trazabilidad de quién tiene cada equipo, cuántas unidades quedan y cuándo deben volver.

El sistema se desarrolló en 2024 como una API REST en Django con una aplicación Flutter para web y móvil. Se construyó priorizando la funcionalidad, por lo que presenta debilidades de seguridad: credenciales escritas en el código fuente, roles fijos programados en lugar de administrables, una política de contraseñas incompleta y cookies de sesión sin protecciones suficientes.

Este documento describe el sistema en las secciones 3 a 7. Las secciones 8 a 14 documentan la reingeniería de seguridad realizada en el marco de SIS 321:

- la sección 8 presenta las deficiencias encontradas y su corrección;
- la 9, el esquema de seguridad: usuarios, roles, contraseñas y el usuario con rol de Oficial de Seguridad de la Información (OSI);
- la 10, los principios de diseño seguro y las reglas de oro de OWASP;
- la 11, la evaluación del sistema frente al OWASP Top 10;
- las secciones 12 y 13, el escaneo de vulnerabilidades con OWASP ZAP, Nikto y SQLmap, y los controles aplicados para corregir sus hallazgos;
- la 14, las bitácoras de aplicación y de seguridad.

Cada punto se acompaña de capturas del sistema en funcionamiento. La sección 15 reúne los enlaces al código fuente, al sistema publicado y al video, y la 16, la bibliografía.

## 3. Nombre y descripción del sistema

**Nombre:** LabLend (de *Lab*, laboratorio, y *Lend*, prestar).

LabLend es un sistema web y móvil para administrar el inventario de equipos de un laboratorio y registrar sus préstamos y devoluciones. Está orientado al Laboratorio de Física de la UCB, cuyo correo institucional aparece en la configuración del sistema.

Tiene dos partes: una API REST en Django que guarda los datos en PostgreSQL, y una aplicación Flutter que se compila para navegador web, Android, iOS y escritorio. Ambas se comunican por HTTP con mensajes JSON, una cookie de sesión y un token CSRF.

**Usuarios del sistema**

| Rol | Quién es | Qué puede hacer |
| --- | --- | --- |
| Visitante (sin sesión) | Estudiante, docente o cualquier persona | Consultar el catálogo de equipos y buscar por nombre, marca y categoría |
| Asistente de laboratorio | Auxiliar que atiende el laboratorio | Iniciar sesión, registrar préstamos, ver y cerrar sus propios préstamos, editar su perfil |
| Administrador de laboratorio | Encargado del laboratorio | Lo anterior, más gestionar equipos, marcas y categorías, ver todos los préstamos y consultar la bitácora de aplicación (D34) |
| Administrador de seguridad (OSI) | Oficial de Seguridad de la Información, responsable de las cuentas; la cuenta inicial se crea al instalar el sistema | Crear, modificar y desactivar cuentas; crear, modificar y eliminar roles y asignarlos a las cuentas (D15); generar enlaces de activación y de restablecimiento (D24, D26); configurar los parámetros de seguridad (D33); consultar la bitácora de sesiones y la bitácora de seguridad (D28). No gestiona el inventario ni los préstamos (D18) |

**Funcionamiento general**

1. El visitante abre la aplicación y consulta el catálogo sin iniciar sesión.
2. El personal inicia sesión con su código de usuario (por ejemplo, `usr.jperez`) y su contraseña; el servidor abre una sesión de 15 minutos (duración configurable, D33) y registra la hora de ingreso.
3. Para prestar, el usuario agrega equipos y cantidades a un carrito y define las fechas de préstamo y devolución.
4. El servidor verifica que haya unidades disponibles (cantidad total menos cantidad prestada) y, si las hay, registra el préstamo y aumenta la cantidad prestada.
5. Al marcar el préstamo como devuelto, las unidades vuelven a quedar disponibles.
6. Al cerrar sesión se registra la hora de salida, que el administrador puede consultar.

## 4. Objetivo del sistema

**Objetivo general:** controlar el inventario y los préstamos de equipos del laboratorio en un sistema centralizado, de modo que en todo momento se sepa qué equipos existen, cuántas unidades están prestadas, a quién y hasta qué fecha.

**Objetivos específicos:**

1. Mantener un catálogo de equipos con marca, categorías, número de serie, imagen, enlace a ficha técnica y cantidad disponible.
2. Registrar cada préstamo con responsable, fecha de préstamo, fecha de devolución y cantidades, validando la disponibilidad antes de aceptarlo.
3. Actualizar automáticamente las unidades prestadas al registrar un préstamo y al marcarlo como devuelto.
4. Restringir las operaciones según el rol del usuario y permitir la consulta pública del catálogo.
5. Registrar el inicio y cierre de sesión de cada usuario y las operaciones del laboratorio, para fines de auditoría.
6. Ofrecer la misma funcionalidad en navegador web y en dispositivos móviles.

## 5. Tecnología utilizada

LabLend usa una arquitectura cliente-servidor de tres capas: un cliente Flutter, una API REST en Django y una base de datos PostgreSQL, con el servidor y la base de datos en contenedores Docker.

![Arquitectura de LabLend · 3 capas](img/arquitectura.png)

La aplicación Flutter nunca accede directamente a la base de datos: cada operación pasa por la API, que aplica CORS, sesión, CSRF y permisos por rol antes de tocar los datos. Solo la consulta del catálogo es pública.

| Capa | Tecnología | Uso en LabLend |
| --- | --- | --- |
| Servidor | Python 3.12 | Lenguaje del servidor |
| Servidor | Django 5.2 LTS | Framework web: ORM, autenticación, sesiones, protección CSRF y panel de administración |
| Servidor | Django REST Framework 3.18 | API REST, clases de permiso por rol y limitación de solicitudes (throttling) |
| Servidor | django-filter 26.2 | Filtros de búsqueda de equipos, préstamos y usuarios |
| Servidor | django-password-validators 1.7 | Reglas de complejidad e historial de contraseñas |
| Servidor | argon2-cffi 25.1 | Hash de contraseñas con Argon2id |
| Servidor | django-cors-headers 4.9 | Control de orígenes cruzados (CORS) para el cliente web |
| Servidor | drf-spectacular 0.30 | Documentación OpenAPI y Swagger en /api/docs/ |
| Servidor | Pillow 12.3 | Validación y manejo de las imágenes de los equipos |
| Base de datos | PostgreSQL 17 (psycopg2 2.9) | Almacenamiento; búsqueda por similitud de texto con la extensión pg_trgm |
| Cliente | Flutter con Dart 3.3 o superior | Una sola base de código para web, Android, iOS, Windows, Linux y macOS |
| Cliente | dio 5.1, cookie_jar 4.0, dio_cookie_manager 3.1 | Cliente HTTP y manejo de la cookie de sesión y el token CSRF |
| Cliente | flutter_secure_storage 5.0 | Almacenamiento cifrado del token CSRF en móviles |
| Cliente | provider 6.1 | Manejo del estado de la aplicación |
| Cliente | file_picker 5.0 | Selección de imágenes al registrar equipos |
| Infraestructura | Docker y Docker Compose | Contenedor de la API (Alpine Linux) y contenedor de PostgreSQL |
| Infraestructura | Gunicorn | Servidor de producción de la API en el entorno publicado (D8) |
| Infraestructura | nginx 1.30 | Puerta de entrada del entorno publicado: sirve la aplicación web compilada, reenvía las rutas de la API y aplica la redirección a HTTPS y HSTS (D8) |
| Infraestructura | Servidor SMTP | Envío de los enlaces de activación y de restablecimiento al correo de cada cuenta (D32). En desarrollo, Mailpit los recibe sin enviarlos |
| Herramientas | Git y GitHub | Control de versiones del código |
| Herramientas | flake8 7 | Análisis estático de estilo del código Python |
| Herramientas | OWASP ZAP 2.17, Nikto 2.6 y SQLmap 1.10 | Escaneo de vulnerabilidades: aplicación web y API (ZAP), configuración del servidor (Nikto) e inyección SQL (SQLmap). Secciones 12 y 13 |

## 6. Problemas o necesidades que el sistema resuelve

LabLend reemplaza el control manual del préstamo de equipos, que no permite saber con certeza qué está disponible, quién tiene cada equipo ni quién hizo cada registro.

| Problema o necesidad | Cómo lo resuelve LabLend |
| --- | --- |
| Los préstamos se anotan en cuadernos u hojas sueltas, fáciles de perder o alterar | Cada préstamo queda en la base de datos con responsable, fechas, equipos y cantidades |
| No se sabe cuántas unidades de un equipo quedan disponibles | El sistema lleva la cantidad total y la prestada de cada equipo, y rechaza un préstamo que excede lo disponible |
| Hay equipos que no se devuelven a tiempo | La fecha de devolución es obligatoria y posterior a la de préstamo; se pueden filtrar los préstamos no devueltos por rango de fechas |
| Estudiantes y docentes deben ir al laboratorio para preguntar qué equipos existen | Catálogo público con búsqueda por nombre, marca y categoría, con imagen y enlace a la ficha técnica |
| Cualquiera con acceso al cuaderno puede registrar o modificar un préstamo | Cuentas personales con contraseña y permisos según el rol |
| No queda constancia de quién operó el sistema ni cuándo | Bitácora de sesiones, bitácora de seguridad y bitácora de aplicación, que registra cada préstamo y cada cambio del inventario con quién lo hizo |
| El personal atiende desde distintos dispositivos | La misma aplicación funciona en navegador, móvil y escritorio |

## 7. Funcionalidad del sistema (módulos y funciones)

Después de la reingeniería, LabLend tiene 9 módulos: 7 que ya existían y 2 nuevos, gestión de roles y gestión de contraseñas. La columna Estado indica el avance al 29 de noviembre de 2026.

| Módulo | Funciones | Roles con acceso | Ruta en la API | Estado |
| --- | --- | --- | --- | --- |
| 1. Autenticación y sesión | Inicio de sesión con código de usuario (User ID) y contraseña; cierre de sesión; expiración de la sesión a los 15 minutos (configurable, D33); mensaje de error genérico que no revela si el usuario existe | Todos los usuarios registrados | /user/token/, /user/logout/ | Implementado |
| 2. Perfil de usuario | Ver los datos propios y editar el nombre (el correo no se puede cambiar); cambiar la contraseña propia pidiendo la actual y validando la política | Todos los usuarios registrados | /user/me/ | Parcial: la contraseña propia se cambia desde el botón de llave de la barra superior, pidiendo la actual y validando la política; la aplicación aún no tiene una pantalla para editar el nombre propio |
| 3. Gestión de usuarios (ABM) | Listar usuarios con filtros por rol, estado y correo; crear, modificar y desactivar usuarios; código de usuario (User ID) con formato estándar | Administrador de seguridad | /user/list/, /user/create/, /user/create/admin/, /user/manage/ | Implementado |
| 4. Gestión de roles | Crear, modificar y eliminar roles; asignar permisos por función; asignar y quitar roles a usuarios; matriz de accesos | Administrador de seguridad | /user/roles/, /user/permissions/, /user/create/ y /user/manage/ (campo roles) | Implementado (D15, D16, D19): pantalla "Roles" para listar, crear, modificar y eliminar roles y elegir sus permisos, selección de roles en la creación y edición de cuentas, y vista de matriz de accesos |
| 5. Gestión de contraseñas | Política de complejidad y longitud; vencimiento; historial de contraseñas; bloqueo al tercer intento fallido; desbloqueo y reinicio con un enlace enviado al correo; contraseña de la cuenta inicial generada y guardada en un gestor de contraseñas; parámetros de la política configurables | Administrador de seguridad; cada usuario para su propia contraseña | /user/manage/reset-link/, /user/password-link/, /user/security-parameters/, /user/password-policy/ | Implementado (D20 a D26, D32, D33): regla de complejidad y longitud, vencimiento a los 90 días, historial de las últimas 5 contraseñas, bloqueo al tercer intento fallido, activación de cuentas nuevas y restablecimiento con enlaces enviados al correo, y pantalla "Parámetros" para ajustar estos valores |
| 6. Bitácoras | Consultar las horas de inicio y cierre de sesión de un usuario; consultar la bitácora de seguridad (inicios de sesión fallidos, cambios de cuentas, acciones rechazadas) con filtros por usuario, tipo y fecha; consultar la bitácora de aplicación (préstamos registrados y devueltos, y cambios del inventario) con filtros por usuario o equipo, tipo y fecha | Administrador de seguridad (sesiones y seguridad); administrador de laboratorio (aplicación) | /user/log/, /user/events/, /user/app-events/ | Implementado (D28, D34) |
| 7. Inventario | Alta, edición y baja de equipos (nombre, descripción, enlace, número de serie, cantidad, imagen); gestión de marcas y categorías; búsqueda por similitud de nombre y filtros por marca y categoría | Administrador de laboratorio para editar; todos, incluso visitantes, para consultar | /item/items/, /item/brands/, /item/categories/, /item/list/ | Implementado |
| 8. Préstamos | Carrito de equipos; registro del préstamo con fechas y cantidades; validación de disponibilidad; marcar como devuelto; búsqueda por rango de fechas, estado y correo. El asistente ve solo sus préstamos y el administrador ve todos | Administrador de laboratorio, asistente | /loan/loan/ | Implementado |
| 9. Soporte técnico | Documentación interactiva Swagger y verificación del estado del servidor | Desarrolladores | /api/docs/, /health_check | Implementado; el panel /admin/ de Django se eliminó (D9) |

## 8. Alcance de la reingeniería del sistema

La revisión del código del servidor (backend/app) y de la aplicación (frontend/lib) encontró 36 deficiencias de seguridad, y la reingeniería las corrige todas. Cada fila indica la deficiencia, su corrección, la sección donde se demuestra y su categoría en el [OWASP Top 10:2025](https://top10.owasp.org/2025); la columna Estado indica el avance al 29 de noviembre de 2026. La sección 11 resume esta clasificación por categoría.

Categorías OWASP usadas: A01 Control de acceso roto, A02 Configuración de seguridad incorrecta, A03 Fallas en la cadena de suministro de software, A04 Fallas criptográficas, A06 Diseño inseguro, A07 Fallas de autenticación, A09 Fallas en el registro y las alertas de seguridad, A10 Manejo incorrecto de condiciones excepcionales. La revisión no encontró casos de A05 Inyección ni de A08 Fallas de integridad del software o de los datos: el código no usa SQL directo, y todas las consultas pasan por el ORM de Django, que trata los datos del usuario como parámetros. La descripción de cada categoría, en español y en inglés, y las deficiencias que le corresponden están en [owasp-top10.md](owasp-top10.md).

### 8.1 Configuración, secretos y despliegue

| N.º | Deficiencia encontrada | Corrección | Se demuestra en | OWASP | Estado |
| --- | --- | --- | --- | --- | --- |
| D1 | La clave secreta de Django (SECRET_KEY) está escrita en settings.py y publicada en GitHub | Leerla de la variable de entorno DJANGO_SECRET_KEY, sin valor por defecto (el servidor no arranca sin ella), y generar una nueva por instalación | 11 y 10 (seguridad por defecto) | A04 | Implementado |
| D2 | La contraseña del correo Gmail está en settings.py, y docker-compose.yml usa las credenciales de base de datos de ejemplo (changeme) | Credenciales de base de datos en variables de entorno (archivo .env fuera del repositorio); eliminar la configuración de Gmail, que el sistema no usa; cambiar las contraseñas expuestas, que siguen en el historial de git. Cuando el sistema volvió a enviar correos (D32), el servidor de correo y sus credenciales se leen de variables de entorno, como las de la base de datos | 11 y 10 (seguridad por defecto, minimizar la superficie de ataque) | A02 | Implementado |
| D3 | Cada migración crea un superusuario con correo y contraseña fijos, escritos en core/models.py y core/signals.py | Eliminar la creación automática; la cuenta inicial es un administrador de seguridad creado con un comando (create_initial_admin), con una contraseña generada y guardada en el gestor de contraseñas | 9.3 y 10 (mecanismo menos común) | A07 | Implementado |
| D4 | La aplicación Flutter inicia sesión como superadministrador al arrancar, con esa contraseña escrita en frontend/lib/main.dart, así que todos los usuarios comparten la misma cuenta | Eliminar el inicio automático: cada persona entra por la pantalla de login con su propia cuenta; las vistas previas de desarrollo reciben la cuenta con --dart-define | 10 (mecanismo menos común) | A07 | Implementado |
| D5 | DEBUG=True: ante un error, el servidor muestra el código, la configuración y las rutas | DEBUG desactivado por defecto (solo se activa con DJANGO_DEBUG en desarrollo) y ALLOWED_HOSTS limitado al dominio del hosting (DJANGO_ALLOWED_HOSTS); sin DEBUG, el servidor no arranca si faltan los dominios permitidos o los orígenes de CORS | 11 y 10 (fallar de forma segura, seguridad por defecto) | A02 | Implementado |
| D6 | CORS acepta peticiones con credenciales desde cualquier origen | Aceptar solo el dominio del sistema, configurado en la variable de entorno CORS_ALLOWED_ORIGINS | 10 (minimizar la superficie de ataque) | A01 | Implementado |
| D7 | La cookie de sesión se puede leer desde JavaScript (SESSION_COOKIE_HTTPONLY=False) | Cookie HttpOnly y SameSite=Lax, sirviendo la aplicación y la API desde el mismo dominio | 11 y 10 (defensa en profundidad) | A02 | Implementado |
| D8 | El sistema funciona por HTTP con el servidor de desarrollo de Django (runserver) | HTTPS del hosting con HSTS y redirección, y un servidor de producción (Gunicorn) | 11 y 10 (seguridad por defecto) | A04 | Implementado |
| D9 | El panel de administración de Django está activo en /admin/ y permite gestionar usuarios fuera de la aplicación | Eliminar el panel en todos los entornos, no solo en producción: se quitan la ruta /admin/ y la aplicación django.contrib.admin, así que /admin/ responde 404. Usuarios y roles se gestionan solo desde la aplicación, donde pasan por los permisos y el registro de sesiones | 11 y 10 (minimizar la superficie de ataque) | A02 | Implementado |
| D10 | Django 3.2 y Pillow 8.2 ya no reciben parches de seguridad (Django 3.2 perdió soporte en abril de 2024) | Actualizar a Django 5.2 LTS con Python 3.12 y PostgreSQL 17, y a versiones con soporte de las demás librerías | 11 y 10 (seguridad por defecto) | A03 | Implementado |
| D35 | El servidor no envía ninguna cabecera de seguridad de navegador. Sin `Content-Security-Policy`, el navegador ejecuta scripts, estilos y conexiones de cualquier origen, así que una inyección de HTML se ejecutaría sin obstáculo. Sin protección contra *clickjacking*, la aplicación puede incrustarse en un `<iframe>` de otro sitio que le superponga una interfaz falsa para capturar clics sobre acciones reales. Además, las páginas de error de nginx publican su versión, 1.29.8, de una rama que ya no recibe parches. OWASP ZAP las detectó como las dos únicas alertas de riesgo medio (secciones 12 y 13) | CSP estricta en `hosting/nginx.conf` con `default-src 'self'`. La página ya no tiene scripts en línea (`frontend/web/index.html` carga `flutter_bootstrap.js`), así que no hace falta `'unsafe-inline'` ni autorizar scripts por hash, que había que recalcular en cada compilación. Los estilos que inserta Flutter se aceptan solo con un *nonce*: un valor aleatorio que nginx genera en cada carga, escribe en la CSP y en `index.html`, y que `flutter_bootstrap.js` entrega a Flutter. Contra clickjacking, `frame-ancestors 'none'` y `X-Frame-Options: DENY`. También se agregan `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy` (cámara, micrófono, ubicación, pagos y USB apagados) y las tres cabeceras de aislamiento entre orígenes. `server_tokens off` deja de publicar la versión, y nginx pasa a la rama estable 1.30. Las carpetas de la aplicación responden 404, como cualquier ruta inexistente. `hosting/deploy.sh` recarga nginx en cada despliegue, porque nginx no vuelve a leer su configuración solo | 11, 12 y 13 | A02 | Implementado |
| D36 | CanvasKit, el motor de render de Flutter (unos 37 MB de WebAssembly), se descarga en cada visita desde `https://www.gstatic.com`. Un tercero ejecuta código en el origen de la aplicación, y una interrupción o un compromiso de ese CDN afecta al sistema. Además, la visita queda registrada en un servidor ajeno, y la CSP de D35 tendría que autorizar un origen externo | Compilar con `flutter build web --no-web-resources-cdn --csp`: el motor viene dentro del paquete y se sirve desde el propio dominio, sin código generado en tiempo de ejecución. La aplicación dejó de depender de terceros para arrancar y la CSP pudo quedar en `default-src 'self'`. `hosting/deploy.sh` compila con esos flags, y `hosting/up.sh` se detiene si la compilación no trae CanvasKit local | 11, 12 y 13 | A03 | Implementado |

### 8.2 Usuarios y autenticación

| N.º | Deficiencia encontrada | Corrección | Se demuestra en | OWASP | Estado |
| --- | --- | --- | --- | --- | --- |
| D11 | No existe un código de usuario: se inicia sesión con el correo | Código de usuario (User ID) con formato estándar, generado al crear la cuenta y usado para iniciar sesión: prefijo + inicial del primer nombre + apellido paterno, en minúsculas y sin tildes ni ñ. El administrador de seguridad usa `adm.` (`adm.jperez`) y los demás usuarios `usr.` (`usr.mquispe`); si el código ya existe se agrega un número (`usr.mquispe2`). El nombre se guarda en tres campos (nombres, apellido paterno y apellido materno) para no confundir apellidos compuestos (`usr.jdelacruz`). El código no se puede elegir ni cambiar, y el correo deja de servir para iniciar sesión | 9.1 | — (requisito del curso) | Implementado |
| D12 | El login responde distinto si el correo no existe (404) o si la contraseña es incorrecta (401), lo que permite averiguar qué correos están registrados | Un solo mensaje genérico para ambos casos: el login responde 401 con "Código de usuario o contraseña incorrectos" si el código no existe, si la contraseña es incorrecta, si la cuenta está desactivada o si está bloqueada (D23). El servidor verifica la contraseña también para códigos inexistentes, así el tiempo de respuesta no los delata, y el límite de 3 intentos por minuto se aplica a cualquier código, exista o no | 10 (fallar de forma segura) | A07 | Implementado |
| D13 | Un administrador de laboratorio puede editar cualquier cuenta, incluida la del superadministrador, y cambiarle la contraseña (/user/manage/) | Solo el administrador de seguridad gestiona cuentas (resuelto con D18): el administrador de laboratorio recibe 403 en /user/manage/ y en los demás endpoints de cuentas. Como hay un único nivel de administración de cuentas, no existen cuentas con más privilegios que el administrador de seguridad; la protección de las cuentas de administrador de seguridad entre sí y la eliminación del superusuario quedan en D27 | 9.1 y 10 (mínimo privilegio) | A01 | Implementado |
| D14 | Un usuario puede cambiar su correo y su contraseña sin confirmar la contraseña actual (/user/me/) | Pedir la contraseña actual para cambiar la contraseña. El correo no se puede cambiar: se fija al crear la cuenta, como el código de usuario, y ni el usuario ni el administrador de seguridad lo modifican, así que una sesión robada o un administrador no pueden cambiar los datos que identifican a la persona. El administrador de seguridad ya no escribe contraseñas ajenas: para una cuenta ajena genera un enlace de restablecimiento (D24). Implementación: /user/me/ y /user/manage/ responden 400 "El correo no se puede cambiar." si la petición trae un correo distinto del actual (enviar el mismo se acepta, porque la aplicación envía la cuenta completa; la pantalla de edición ya mostraba el correo sin permitir editarlo). /user/me/ exige el campo `current_password` cuando la petición cambia la contraseña (cambiar solo el nombre no lo pide); sin él responde 400 "Ingrese su contraseña actual para cambiar la contraseña." y, si es incorrecta, 400 "La contraseña actual es incorrecta." y lo registra en la bitácora de seguridad. La contraseña actual se verifica antes que la política, porque el historial (D22) respondería si una contraseña probada es la actual. Para que /user/me/ no sirva para adivinar contraseñas fuera del límite del login, se aceptan 3 intentos por minuto con `current_password` por usuario (429 al cuarto). /user/manage/ responde 400 si la petición trae una contraseña y la pantalla de edición ya no muestra el campo; en su lugar tiene el botón para generar el enlace (D24) | 9.3 | A07 | Implementado |
| D30 | La API acepta credenciales HTTP Basic en cualquier endpoint (configuración por defecto de Django REST Framework), y esa verificación ocurre antes del límite de intentos, así que se pueden probar contraseñas sin pasar por el login ni su límite de 3 intentos por minuto | Aceptar solo la autenticación por sesión que se obtiene en /user/token/ | 10 (economía del mecanismo, mediación completa) | A07 | Implementado |
| D31 | La pantalla de login muestra un botón con el logo de inicio de sesión de Google que no autentica: solo abre accounts.google.com en otra pestaña, lo que hace creer que existe un segundo método de ingreso y acostumbra a los usuarios a escribir sus credenciales en una página a la que los envía la aplicación | Quitar el botón: el único método de ingreso es el código de usuario y la contraseña | 10 (menos asombro, minimizar la superficie de ataque) | A06 | Implementado |

### 8.3 Roles y permisos

| N.º | Deficiencia encontrada | Corrección | Se demuestra en | OWASP | Estado |
| --- | --- | --- | --- | --- | --- |
| D15 | Solo hay dos roles fijos en el código (core/models.py), y no se pueden crear, editar ni eliminar roles | Control de acceso basado en roles (RBAC): roles guardados en la base de datos, con permisos por función, administrados desde la aplicación; un usuario puede tener uno o varios roles. Implementación: tablas de permisos y de roles, y una relación de varios roles por usuario; los permisos del usuario son la unión de los de sus roles, y no hay permisos ni grupos asignados al usuario directamente. El catálogo tiene 11 permisos, uno por función, en dos áreas: seguridad (ver, crear y modificar usuarios, asignar roles, generar enlaces, ver bitácoras, ver roles, gestionar roles) y laboratorio (gestionar inventario, registrar préstamos, ver todos los préstamos). Las migraciones crean los tres roles anteriores con sus permisos y cada usuario conserva su rol. El administrador de seguridad lista, crea, modifica y elimina roles en /user/roles/, consulta el catálogo en /user/permissions/, y asigna y quita roles en /user/manage/ (campo roles) o al crear la cuenta. Reglas: un rol no mezcla permisos de seguridad y de laboratorio; un rol con usuarios no se elimina ni puede ganar o perder permisos de seguridad; los nombres no se repiten. Cada creación, cambio y eliminación de un rol queda en la bitácora de seguridad (D28). En la aplicación, la opción "Roles" del menú (permiso ver_roles) lista los roles con su área, sus permisos y cuántas cuentas los tienen; quien tiene gestionar_roles crea, modifica y elimina roles marcando sus permisos agrupados por área. La pantalla aplica las mismas reglas que el servidor: al marcar un permiso de un área se deshabilitan los de la otra, el rol protegido se muestra de solo lectura, y los mensajes de rechazo del servidor (por ejemplo, eliminar un rol con usuarios) se muestran tal cual. En la creación y edición de cuentas, los roles se eligen de una lista (varios a la vez); los de seguridad solo al crear la cuenta, y nunca junto a uno de laboratorio. Se eliminaron los restos del modelo anterior: el campo role_field, el filtro is_admin y la ruta /user/create/admin/; una cuenta se crea en /user/create/ con los roles indicados, o sin roles | 9.2 | A01 | Implementado |
| D16 | Cada vista compara el nombre del rol por su cuenta (IsLabAdmin), y los permisos declarados en el modelo LabAdmin no se usan | Un único mecanismo que verifica, en cada petición, el permiso de la función solicitada. Implementación: una sola clase de permiso (RolePermission, en core/permissions.py) es la de todas las vistas por defecto; exige una sesión abierta y el permiso que cada vista declara, con uno para leer y otro para escribir cuando hace falta. Una vista que no declara su permiso no se puede usar (falla de forma segura). Solo las vistas públicas (catálogo, inicio de sesión, enlaces de contraseña, verificación de estado y documentación) la reemplazan, y una prueba recorre todas las rutas de la API para comprobarlo. Se eliminaron IsLabAdmin, IsSecurityAdmin, IsLabStaff y las comparaciones de nombres de rol: el administrador de laboratorio ve todos los préstamos por el permiso ver_todos_prestamos, no por el nombre de su rol. Un cambio en los permisos de un rol rige desde la siguiente petición | 9.2 y 10 (economía del mecanismo, mediación completa) | A01 | Implementado |
| D17 | La aplicación Flutter arma su menú con nombres de rol fijos (frontend/lib/models/User.dart) y muestra opciones que el servidor luego rechaza, como marcas y categorías al asistente | Menú construido a partir de los permisos que devuelve el servidor. Implementación: el inicio de sesión y /user/me/ devuelven los roles y los permisos de la cuenta, y la aplicación decide cada opción del menú y cada botón (agregar, editar y eliminar equipos; carrito de préstamos; buscar entre los préstamos de todos; crear cuentas; generar enlaces) por el permiso de su función, no por el nombre del rol. Así el asistente ya no ve marcas y categorías, el administrador de seguridad ya no ve el carrito, y una cuenta con un rol creado desde la aplicación inicia sesión y ve exactamente lo que sus permisos permiten (antes la aplicación la trataba como visitante). Antes de cada petición la aplicación también verifica el permiso, pero quien decide es el servidor (D16). Al verificar la sesión, la aplicación lee de nuevo los permisos, así que un cambio en los roles de la cuenta se refleja en el menú sin volver a iniciar sesión | 9.2 y 10 (menos asombro) | A01 | Implementado |
| D18 | El mismo administrador gestiona el inventario y las cuentas de usuario | Rol de administrador de seguridad, separado del administrador de laboratorio, y una regla que impide asignar ambos roles al mismo usuario. El administrador de seguridad gestiona las cuentas y consulta la bitácora de sesiones, pero no el inventario ni los préstamos; el administrador de laboratorio gestiona el inventario y ve todos los préstamos, pero ya no las cuentas. El rol de administrador de seguridad no se puede asignar ni quitar a una cuenta existente (la API responde 400): lo tienen la cuenta inicial (create_initial_admin) y las cuentas creadas con ese rol desde la aplicación (D15), siempre con el prefijo `adm.`. Así nadie tiene a la vez ese rol y uno del laboratorio. Con varios roles por usuario (D15) la regla se mantiene por áreas: los roles con permisos de seguridad solo se dan al crear la cuenta, y la API rechaza con 400 cualquier combinación de roles de seguridad y de laboratorio en una cuenta | 9.2 y 10 (segregación de roles) | A01 | Implementado |
| D19 | No existe una matriz de accesos documentada | Matriz de accesos por rol y función, verificable en la aplicación. Implementación: la matriz de esta sección, con la ruta de la API que exige cada permiso, y la vista "Matriz de accesos" de la pantalla "Roles", que la arma con los roles y el catálogo de permisos del servidor, así que también muestra los roles creados desde la aplicación | 9.2 | A01 | Implementado |
| D27 | El superusuario de Django pasa todas las comprobaciones de permisos, y el código le agrega excepciones explícitas (isAdmin e IsLogged en core/models.py) | Eliminar el superusuario: ninguna cuenta queda fuera de RBAC. El rol de administrador de seguridad queda protegido: no se puede eliminar; un administrador de seguridad no puede modificar ni desactivar la cuenta de otro administrador de seguridad (cada uno cambia solo sus propios datos, desde su perfil), y no se puede desactivar al último administrador de seguridad activo, para que el sistema nunca quede sin quien gestione las cuentas. Implementación: se eliminan los campos is_superuser e is_staff, el método create_superuser y las excepciones para superusuarios en isAdmin e IsLogged; el comando createsuperuser se reemplaza por uno que se niega a ejecutarse. /user/manage/ responde 403 a cualquier cambio sobre una cuenta de administrador de seguridad, la propia incluida. El modelo rechaza desactivar al último administrador de seguridad activo, también desde la consola del servidor. Borrar el rol de administrador de seguridad se rechaza siempre, y borrar un rol con usuarios falla en lugar de borrar a sus usuarios en cascada | 9.2 y 10 (mínimo privilegio, mediación completa) | A01 | Implementado |

#### Matriz de accesos (D19)

La matriz muestra qué funciones puede usar cada rol por defecto. Cada función de la API corresponde a un permiso del catálogo (backend/app/core/rbac.py), y la columna Rutas indica dónde lo exige el servidor (D16). En la aplicación, la pantalla "Roles", opción "Matriz de accesos", muestra la misma matriz con los datos del servidor, incluidos los roles creados desde la aplicación.

| Función | Permiso | Rutas de la API | Visitante (sin sesión) | Administrador de seguridad | Administrador de laboratorio | Asistente de laboratorio |
| --- | --- | --- | --- | --- | --- | --- |
| Consultar el catálogo de equipos, marcas y categorías | Público | /item/list/items/, /item/list/brands/, /item/list/categories/ | Sí | Sí | Sí | Sí |
| Elegir la contraseña con un enlace de activación o de restablecimiento | Público, con el enlace | /user/password-link/check/, /user/password-link/ | Sí | Sí | Sí | Sí |
| Iniciar sesión | Público | /user/token/ | Sí | Sí | Sí | Sí |
| Ver y editar el perfil propio, cambiar la contraseña propia, cerrar sesión | Sesión abierta | /user/me/, /user/logout/ | — | Sí | Sí | Sí |
| Ver la lista de usuarios y los datos de cada cuenta | ver_usuarios | /user/list/; /user/manage/ (lectura) | — | Sí | — | — |
| Crear cuentas de usuario | crear_usuarios | /user/create/ | — | Sí | — | — |
| Modificar, desactivar y reactivar cuentas | modificar_usuarios | /user/manage/ (escritura) | — | Sí | — | — |
| Asignar y quitar roles a los usuarios | asignar_roles | Campo roles de /user/create/ y /user/manage/ | — | Sí | — | — |
| Generar enlaces de activación y de restablecimiento | generar_enlaces | /user/manage/reset-link/ | — | Sí | — | — |
| Consultar la bitácora de sesiones y la bitácora de seguridad | ver_bitacoras | /user/log/, /user/events/ | — | Sí | — | — |
| Ver los roles, sus permisos y el catálogo de permisos | ver_roles | /user/roles/ (lectura), /user/permissions/ | — | Sí | — | — |
| Crear, modificar y eliminar roles | gestionar_roles | /user/roles/ (escritura) | — | Sí | — | — |
| Ver y cambiar los parámetros de seguridad | configurar_parametros | /user/security-parameters/ | — | Sí | — | — |
| Crear, modificar y eliminar equipos, marcas y categorías | gestionar_inventario | /item/items/, /item/brands/, /item/categories/ | — | — | Sí | — |
| Registrar préstamos, y consultar y cerrar los propios | registrar_prestamos | /loan/loan/ | — | — | Sí | Sí |
| Ver y cerrar los préstamos de todos los usuarios | ver_todos_prestamos | /loan/loan/ (amplía la consulta a todos los préstamos) | — | — | Sí | — |
| Consultar la bitácora de aplicación: préstamos e inventario | ver_bitacora_aplicacion | /user/app-events/ | — | — | Sí | — |

Reglas que acompañan la matriz:

- Ninguna fila de seguridad comparte un rol con una de laboratorio: un rol no combina permisos de las dos áreas, y una cuenta no tiene roles de las dos áreas (D18).
- El rol de administrador de seguridad está protegido: siempre tiene todos los permisos de seguridad y no se modifica ni se elimina (D27). Los roles de laboratorio se pueden cambiar desde la aplicación, y la matriz de la pantalla "Roles" refleja esos cambios.
- La verificación de estado (/health_check) y la documentación de la API (/api/docs/, /api/schema/) son públicas y no devuelven datos del sistema.
- Las pruebas automáticas verifican la matriz: toda ruta declara un permiso del catálogo o es una de las públicas de esta tabla, y los roles por defecto tienen exactamente los permisos marcados (user/tests/test_rbac.py).

### 8.4 Contraseñas

| N.º | Deficiencia encontrada | Corrección | Se demuestra en | OWASP | Estado |
| --- | --- | --- | --- | --- | --- |
| D20 | Al cambiar una contraseña no se valida la política (UserSerializer.update en user/serializers.py) | Validar la política en toda creación y cambio de contraseña, respondiendo 400 con los requisitos que no se cumplen | 9.3 | A07 | Implementado |
| D21 | Las contraseñas no vencen | Vencimiento a los 90 días. El usuario la renueva por su cuenta, sin intervención del administrador: inicia sesión con la contraseña vencida y el sistema le exige cambiarla antes de cualquier otra acción, ingresando la actual y una nueva. Mientras no la cambie, el servidor solo acepta el cambio de contraseña y el cierre de sesión, así que una aplicación modificada no puede saltarse el paso. Los 90 días se cuentan desde que el usuario eligió su contraseña, también cuando la definió con un enlace (D24, D26). Implementación: la vigencia es un parámetro de seguridad (`password_max_age_days`, 90 días por omisión, D33), contada desde `password_changed_at` (D26), que se actualiza con cada contraseña elegida. El inicio de sesión responde `password_expired: true` y queda en la bitácora de seguridad. Un middleware (PasswordExpiredMiddleware) revisa cada petición, no cada vista, y mientras la contraseña esté vencida responde 403 con el código `password_expired` a todo salvo el inicio de sesión, el cierre de sesión, la verificación de estado (sin datos, la aplicación la usa para saber si hay conexión) y /user/me/; en /user/me/ solo acepta el cambio de contraseña, con la actual (D14) y respetando el historial (D22). Al cambiar la contraseña propia la sesión actual sigue abierta y se cierran las demás. En la aplicación, la pantalla "Su contraseña venció" aparece al iniciar sesión y no se puede cerrar: solo cambiarla o cerrar la sesión. La misma pantalla, como "Cambiar contraseña", se abre en cualquier momento con el botón de llave de la barra superior. Al probarlo se corrigió un error previo de la aplicación web: usaba el token CSRF anterior al inicio de sesión, así que la primera escritura tras iniciar sesión fallaba | 9.3 | A07 | Implementado |
| D22 | El historial de contraseñas está instalado pero no configurado, así que se puede reutilizar una contraseña anterior | Impedir reutilizar las últimas 5 contraseñas, en todo cambio: el propio (D14), por vencimiento (D21) y con un enlace (D24, D26). Las últimas 5 son la actual y las 4 anteriores; una más antigua sí se puede volver a usar. Se aplica hoy al cambio propio (/user/me/), al que hace el administrador de seguridad (/user/manage/) y al comando changepassword, con el mensaje "La contraseña no puede ser igual a la actual ni a las 4 anteriores."; D21, D24 y D26 lo heredan al validar con la misma política. El historial guarda solo hashes PBKDF2-SHA256 de 1 000 000 de iteraciones con una sal por usuario (el paquete no admite Argon2), con las iteraciones fijas en el código para que una actualización de Django no deje de reconocer las contraseñas anteriores | 9.3 | A07 | Implementado |
| D23 | No hay bloqueo de cuenta, solo un límite de 3 intentos por minuto que se reinicia solo | Bloquear la cuenta al tercer intento fallido; se desbloquea con un enlace de restablecimiento generado por el administrador de seguridad (D24). Implementación: se cuentan los inicios de sesión fallidos seguidos de cada cuenta (`failed_login_attempts`, en la base de datos, así que los intentos simultáneos también cuentan) y se bloquea al tercero (`locked_at`; el número de intentos es el parámetro de seguridad `login_max_failed_attempts`, 3 por omisión, D33); un inicio de sesión exitoso reinicia el conteo. Una cuenta bloqueada no entra ni con la contraseña correcta, y recibe exactamente la misma respuesta que un código inexistente ("Código de usuario o contraseña incorrectos"), porque un mensaje de "cuenta bloqueada" revelaría qué códigos existen (D12); la pantalla "Recuperar contraseña" explica que hay que pedir un enlace. Elegir una contraseña nueva desbloquea la cuenta: con el enlace de restablecimiento o, para un administrador de seguridad (que no recibe enlaces, D27), con `changepassword` en el servidor, o sin cambiarla con `unlock_account`. La edición de la cuenta muestra al administrador de seguridad que está bloqueada. El bloqueo, los intentos sobre una cuenta bloqueada y el desbloqueo quedan en la bitácora de seguridad. Riesgo aceptado: como los códigos de usuario son predecibles (`usr.jperez`), cualquiera puede bloquear una cuenta ajena con tres intentos; lo exige la política, y el desbloqueo con un enlace lo resuelve. Las sesiones abiertas de una cuenta no se cierran al bloquearla, porque el bloqueo detiene a quien prueba contraseñas, no a quien ya inició sesión | 9.3 | A07 | Implementado |
| D24 | No se puede desbloquear una cuenta ni reiniciar una contraseña, y el botón "Recuperar contraseña" no hace nada | Si el usuario olvidó su contraseña o su cuenta está bloqueada, lo solicita al administrador de seguridad, que genera un enlace de restablecimiento de un solo uso con vencimiento de 24 horas. Al generarlo, la contraseña anterior deja de funcionar y se cierran las sesiones abiertas de la cuenta, por si estaba comprometida. El usuario abre el enlace, ve su código de usuario y elige una nueva contraseña que cumpla la política; el enlace deja de funcionar al usarse. Ninguna contraseña viaja por correo ni por otro medio, y el administrador nunca la conoce. El botón "Recuperar contraseña" indica que se debe pedir el enlace al administrador de seguridad. Implementación: modelo PasswordLink, que guarda solo el hash SHA-256 del enlace (quien lea la base de datos no puede usar los enlaces pendientes). El administrador de seguridad lo genera desde la edición de la cuenta (/user/manage/reset-link/), y el sistema lo envía al correo de la cuenta (D32); generar uno nuevo anula el anterior. Para cerrar las sesiones basta con invalidar la contraseña: Django compara en cada petición un hash de la contraseña guardado en la sesión. La persona abre el enlace en la aplicación web (`?enlace=…`), que lo revisa en /user/password-link/check/ y guarda la contraseña en /user/password-link/; el enlace viaja en el cuerpo de la petición, no en la dirección de la API, para que no quede en los registros del servidor. Un enlace usado, vencido o de una cuenta desactivada recibe el mismo mensaje. No se generan enlaces para cuentas de administrador de seguridad (D27; esas cuentas se recuperan en el servidor con changepassword) ni para cuentas desactivadas. La generación y el restablecimiento quedan en la bitácora de seguridad, sin el enlace. El enlace se arma con la variable FRONTEND_URL, obligatoria en producción. El desbloqueo de cuentas se agrega con D23 | 9.3 y 10 (menos asombro) | A07 | Implementado |
| D25 | El algoritmo de hash de contraseñas no está definido ni documentado (se usa PBKDF2-SHA256 por omisión) | Argon2id, el algoritmo que recomiendan OWASP (Password Storage Cheat Sheet) y Django, ganador de la Password Hashing Competition (RFC 9106). Requiere mucha memoria en cada intento (100 MiB, 2 pasadas, paralelismo 8, los valores de Django, superiores al mínimo de OWASP), lo que encarece los ataques con GPU o hardware dedicado. Definido en `PASSWORD_HASHERS` (settings.py) como el único algoritmo aceptado, y documentado en la política de contraseñas. No se mantiene PBKDF2-SHA256 para hashes anteriores: el sistema entra en producción con la base de datos vacía, así que no existen contraseñas guardadas con otro algoritmo | 9.3 | A04 | Implementado |
| D26 | No hay un procedimiento para generar ni resguardar las contraseñas de los usuarios: el administrador las escribe a mano | Las cuentas nuevas no reciben una contraseña: al crearlas, el sistema genera automáticamente un enlace de activación de un solo uso con vencimiento de 24 horas y lo envía al correo de la persona (D32). Al abrirlo, la persona ve su código de usuario y elige su contraseña. Si el enlace vence, el administrador genera otro. No se envían contraseñas por correo, porque quedarían legibles en la bandeja de entrada: el correo lleva solo el enlace, que sirve una vez y vence. La excepción es la cuenta inicial, que se crea antes de que exista la aplicación: create_initial_admin genera su contraseña al azar y la muestra una sola vez, para guardarla en un gestor de contraseñas (por ejemplo Bitwarden o KeePassXC). Implementación: /user/create/ y /user/create/admin/ responden 400 si la petición trae una contraseña, crean la cuenta sin contraseña utilizable y envían el enlace de activación al correo de la cuenta (D32); al terminar el registro, la aplicación muestra a qué correo se envió. El enlace usa el mismo mecanismo que el de restablecimiento (D24): se guarda solo su hash, vence a las 24 horas, sirve una vez y la página de la aplicación lo presenta como "Activar su cuenta". La cuenta guarda cuándo eligió su contraseña (`password_changed_at`, que usará el vencimiento de D21); mientras está vacío la cuenta está pendiente de activación, no puede iniciar sesión y la edición de la cuenta ofrece "Generar enlace de activación" en lugar del de restablecimiento. Las cuentas que ya existían al aplicar la migración se marcan como activadas. La creación, el enlace de activación y la activación quedan en la bitácora de seguridad | 9.3 | A06 | Implementado |
| D32 | El administrador de seguridad recibe en pantalla los enlaces de activación (D26) y de restablecimiento (D24) y debe entregarlos él mismo a cada persona: los conoce, así que podría usarlos para elegir la contraseña de otra cuenta, y el enlace viaja por canales improvisados (chat, papel) que no dejan rastro | Enviar el enlace al correo de la cuenta, que es el único que lo recibe. El administrador solo ve a qué correo se envió y si el envío funcionó; ni él ni la aplicación conocen el enlace. El correo lleva el enlace, el código de usuario y el vencimiento, nunca una contraseña. Como el correo de una cuenta no se puede cambiar (D14), ni una sesión robada ni un administrador pueden desviar el enlace a otra dirección. Implementación: `issue_password_link` (user/views.py), el único punto por el que pasan los dos enlaces, llama a `send_link_email` (core/passwords.py), que envía un correo de texto en español con el servidor SMTP de Django. La respuesta trae `email` y `email_sent`, no la dirección del enlace. El servidor de correo y sus credenciales vienen de variables de entorno (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL`) y nunca se escriben en el código (D2); la conexión usa STARTTLS por omisión, y en producción el servidor no arranca sin `EMAIL_HOST` ni `DEFAULT_FROM_EMAIL`. Si el servidor de correo falla, el error se registra sin el enlace, la aplicación avisa al administrador y este genera otro desde la edición de la cuenta. El resultado del envío (`correo: enviado` o `fallido`) queda en el detalle del evento de enlace generado de la bitácora de seguridad (D28). En desarrollo, el servidor de correo de pruebas Mailpit (docker-compose.yml) recibe los correos sin enviarlos y los muestra en http://localhost:8025; el entorno publicado no lo inicia. Riesgo aceptado: quien controle el buzón de una persona recibe sus enlaces; por eso el correo de cada cuenta debe ser el institucional | 9.3 | A07 | Implementado |
| D33 | Los valores de la política (vigencia de 90 días, historial de 5, 12 letras, bloqueo al tercer intento, enlaces de 24 horas, sesión de 15 minutos, límites por minuto) están escritos en el código del servidor y repetidos a mano en los textos de la aplicación: cambiar uno exige modificar el código, volver a desplegar y buscar cada texto, y el cambio no deja rastro | Convertirlos en parámetros de seguridad que el administrador de seguridad ve y cambia desde la pantalla "Parámetros", con un permiso propio (`configurar_parametros`). Cada parámetro tiene un mínimo y un máximo: los mínimos impiden configurar una política más débil que la exigida (no menos de 12 letras ni de 5 contraseñas en el historial, al menos uno de cada tipo de carácter) y los máximos, valores absurdos. Cada cambio queda en la bitácora de seguridad con los valores anteriores y los nuevos, y la pantalla muestra quién hizo el último cambio y cuándo. La aplicación ya no tiene los números escritos: los pide al servidor y los usa en todos sus textos y en las reglas que revisa al elegir una contraseña. Implementación: modelo `SecurityParameters` (core/models.py), una sola fila que no se puede eliminar, con estos parámetros y sus rangos: vigencia de la contraseña (90 días; de 30 a 365), aviso antes del vencimiento (7 días; de 1 a 30, siempre menor que la vigencia), contraseñas que no se pueden repetir (5; de 5 a 24), mínimo de letras (12; de 12 a 64, nunca menor que la suma de minúsculas y mayúsculas), mínimos de minúsculas, mayúsculas, dígitos y caracteres especiales (1; de 1 a 10), vigencia de los enlaces (24 horas; de 1 a 72), intentos fallidos antes del bloqueo (3; de 1 a 10), intentos de inicio de sesión y con la contraseña actual por minuto (3; de 1 a 10) y duración de la sesión (15 minutos; de 5 a 120). Los valores por omisión son los de la política. /user/security-parameters/ (GET y PATCH, con `configurar_parametros`) devuelve también el rango de cada parámetro, y responde 400 con el motivo si un valor está fuera de rango. /user/password-policy/ es público y devuelve los valores que muestran las pantallas, sin los límites por minuto; la pantalla de contraseña vencida también lo puede leer. El servidor lee los parámetros en cada uso, así que un cambio rige de inmediato y sin reiniciar: los validadores de contraseña (`PasswordCharacterValidator` y `PasswordHistoryValidator` en core/passwords.py), el vencimiento, el bloqueo, los límites por minuto (core/utils.py), la vigencia de los enlaces nuevos y la duración de las sesiones nuevas. Un enlace o una sesión ya creados conservan su duración. Si se sube el historial, se aplica a las contraseñas que se elijan desde entonces, porque solo se guardaban las que exigía el valor anterior. Quedan fijos, a propósito, el algoritmo Argon2id y sus parámetros, las iteraciones del historial (cambiarlas haría que no se reconozcan las contraseñas anteriores) y las opciones de las cookies | 9.3 | A07 | Implementado |

### 8.5 Registro de eventos y manejo de errores

| N.º | Deficiencia encontrada | Corrección | Se demuestra en | OWASP | Estado |
| --- | --- | --- | --- | --- | --- |
| D28 | Solo se registran el inicio y el cierre de sesión: los intentos fallidos, los bloqueos, los desbloqueos y los cambios de roles y permisos no dejan rastro | Registrar estos eventos de seguridad con fecha, usuario y acción, consultables por el administrador de seguridad. Bitácora de seguridad en una tabla propia, separada de la bitácora de sesiones, que solo crece: los eventos no se pueden modificar ni eliminar, ni desde la API ni desde el código, así que quien actúa no puede borrar su rastro. Cada evento guarda fecha, tipo, quién actuó, la cuenta afectada, la IP y el detalle (por ejemplo, qué campos cambiaron y sus valores anteriores y nuevos). Se registran hoy: inicio y cierre de sesión, inicio de sesión fallido, inicio de sesión rechazado por el límite de intentos, creación de cuentas (también la inicial), cambios hechos por el administrador (rol, estado y nombre), cambios del propio perfil y de la propia contraseña, la contraseña actual incorrecta al cambiar la contraseña propia (D14), los enlaces de restablecimiento generados y las contraseñas restablecidas con un enlace (D24), los enlaces de activación generados y las cuentas activadas (D26), los bloqueos por intentos fallidos y los desbloqueos (D23), los inicios de sesión con la contraseña vencida (D21), y toda acción rechazada por permisos. Nunca se guardan contraseñas: de un inicio de sesión fallido con un código inexistente solo se guarda el texto si tiene la forma de un código de usuario, por si alguien escribió su contraseña en ese campo. El administrador de seguridad la consulta en /user/events/ y en la pantalla "Bitácora de seguridad", filtrando por código de usuario, tipo de evento y fechas. También se registran la creación, modificación y eliminación de roles, con sus permisos anteriores y nuevos, y los roles asignados y quitados a cada cuenta (D15) | 14 | A09 | Implementado |
| D34 | Las operaciones críticas del laboratorio no dejan rastro: un préstamo registrado o devuelto, o un equipo creado, modificado o eliminado, solo cambia los datos, así que no se puede saber quién prestó un equipo, quién bajó su cantidad ni quién lo eliminó | Bitácora de aplicación, separada de la de seguridad porque la revisan personas distintas: el personal del laboratorio revisa sus operaciones y el administrador de seguridad, las cuentas (segregación de roles, D18). Registra el préstamo registrado y el devuelto (quién lo registró o cerró, de quién es, qué equipos y cuántas unidades, y la fecha de devolución), y la creación, modificación y eliminación de equipos, marcas y categorías (sus datos al crearlos o eliminarlos y, al modificarlos, solo los campos que cambiaron, con su valor anterior y el nuevo). Igual que la de seguridad, solo crece: sus eventos no se pueden modificar ni eliminar. Cada operación y su evento se guardan juntos, en una transacción: si el evento no se puede guardar, la operación tampoco queda, así que no hay préstamos sin rastro. Una operación rechazada (por ejemplo, un préstamo sin stock) no genera evento, porque no cambió nada. Implementación: modelo `ApplicationEvent` (core/models.py), que comparte con `SecurityEvent` la base `EventLog` y su bloqueo de modificaciones; se registra con `record_app_event` (core/audit.py) desde las vistas de préstamos (loan/views.py) y de inventario (item/views.py). Guarda el número y el nombre del registro como texto, sin clave foránea, para que el evento se siga leyendo después de eliminar el equipo. Se consulta en /user/app-events/ y en la pantalla "Bitácora de aplicación", buscando por código de usuario o por nombre del equipo, marca o categoría, y filtrando por tipo de evento y fechas. Requiere el permiso nuevo `ver_bitacora_aplicacion`, que tiene el rol AdministradorLaboratorio; el asistente y el administrador de seguridad no lo tienen | 14 | A09 | Implementado |
| D29 | Si una validación del modelo falla, por ejemplo un préstamo con la fecha de devolución anterior a la de préstamo, la API responde con error 500 en lugar de 400 y, con DEBUG activo, muestra la traza completa | Convertir los errores de validación en respuestas 400 con un mensaje claro, revertir el préstamo completo si falla, y registrar los errores inesperados sin mostrar detalles internos | 11 y 10 (fallar de forma segura) | A10 | Implementado |

## 9. Esquema de seguridad

Esta sección describe cómo quedó el sistema después de la reingeniería. La sección 8 enumera las deficiencias y su corrección; aquí se explica el funcionamiento resultante, con la deficiencia que lo originó entre paréntesis.

### 9.1 Gestión de usuarios: altas, bajas y modificaciones

**Identificación.** Se inicia sesión con un **código de usuario** (User ID), no con el correo (D11). El código se genera al crear la cuenta con un formato estándar: prefijo, inicial del primer nombre y apellido paterno, en minúsculas y sin tildes ni ñ. El administrador de seguridad lleva el prefijo `adm.` y las demás cuentas `usr.`; si el código ya existe se le agrega un número. El código **no cambia** aunque después se edite el nombre, así que sirve como identificador estable en las bitácoras.

El **correo tampoco se puede modificar** (D14): se fija al crear la cuenta. Ni el propio usuario ni el administrador de seguridad lo cambian, de modo que una sesión robada no puede desviar los avisos de una cuenta a otra dirección.

**Quién administra las cuentas.** Solo el administrador de seguridad (D13, D18). El administrador de laboratorio recibe 403 en `/user/manage/` y en el resto de los endpoints de cuentas. Como existe un único nivel de administración de cuentas, no hay cuentas con más privilegio que otras a las que un administrador pudiera escalar.

**Ciclo de vida de una cuenta.**

| Paso | Qué ocurre |
| --- | --- |
| Creación | El administrador de seguridad crea la cuenta **sin contraseña** y el sistema genera un enlace de activación de un solo uso, válido 24 horas (D26) |
| Activación | La persona abre el enlace y elige su propia contraseña, validada contra la política (D20) |
| Uso | La cuenta inicia sesión con su código y su contraseña |
| Bloqueo | Al tercer intento fallido seguido, la cuenta queda bloqueada (D23) |
| Restablecimiento | El administrador de seguridad genera un enlace que repone la contraseña y desbloquea la cuenta (D24) |
| Modificación | El administrador de seguridad cambia el nombre, los roles y el estado de la cuenta. El código de usuario y el correo no cambian (D11, D14) |
| Baja | La cuenta se desactiva; no se elimina, para no perder su rastro en las bitácoras. Se puede reactivar |

La cuenta inicial del sistema no se crea desde la aplicación sino con el comando `create_initial_admin` en el servidor, que se niega a ejecutarse si ya existe un administrador de seguridad (D3). Su contraseña se genera al azar y se muestra una sola vez.

> **Captura 9.1.1** — Pantalla de inicio de sesión, mostrando que se pide código de usuario y no correo.
>
> **Captura 9.1.2** — Listado de usuarios con sus filtros, desde la cuenta de administrador de seguridad.
>
> **Captura 9.1.3** — Creación de una cuenta y el aviso de que el enlace de activación se envió a su correo, junto al correo recibido en Mailpit.
>
> **Captura 9.1.4** — Respuesta 403 al intentar entrar a la gestión de cuentas con un rol de laboratorio.

### 9.2 Gestión de roles y matriz de accesos

**Roles en la base de datos.** Antes había dos roles fijos escritos en el código y no se podían crear ni modificar (D15). Ahora los roles viven en la base de datos con sus permisos por función, se administran desde la pantalla "Roles" de la aplicación, y una cuenta puede tener uno o varios.

**Un único punto de verificación.** Cada vista comparaba el nombre del rol por su cuenta (D16). Ahora una sola clase de permiso, `RolePermission` en `core/permissions.py`, es la predeterminada de todas las vistas: exige una sesión abierta y el permiso que la función declara. No hay forma de agregar una vista que quede sin verificar por olvido, porque la verificación es el comportamiento por omisión y no algo que cada vista deba recordar.

**Ninguna cuenta fuera del control de acceso.** Se eliminó el superusuario de Django, que pasaba todas las comprobaciones (D27). El comando `createsuperuser` está deshabilitado y responde con un error. El rol de administrador de seguridad queda protegido: no se puede modificar ni eliminar, y un administrador de seguridad no puede modificar ni desactivar la cuenta de otro.

**Segregación de funciones.** El administrador de seguridad y el administrador de laboratorio son roles distintos y una regla impide asignar los dos a la misma cuenta (D18). Quien gestiona las cuentas y las bitácoras no gestiona el inventario ni los préstamos, y al revés.

**El menú refleja los permisos reales.** La aplicación armaba su menú con nombres de rol fijos y mostraba opciones que el servidor después rechazaba (D17). Ahora el inicio de sesión y `/user/me/` devuelven los roles y los permisos de la cuenta, y la aplicación decide con eso cada opción y cada botón: nadie ve una acción que no puede ejecutar.

**Matriz de accesos.** La matriz por rol y función está en la sección 8.3, con la ruta de la API que exige cada permiso, y la aplicación la reproduce en la vista "Matriz de accesos" de la pantalla "Roles", armada con los roles y el catálogo de permisos que devuelve el servidor (D19). Se mantiene en 8.3 y no se duplica aquí para que el documento tenga una sola versión de la matriz.

**Rastro de los cambios.** Crear, modificar o eliminar un rol, y asignar o quitar un rol a una cuenta, quedan registrados en la bitácora de seguridad (D28).

> **Captura 9.2.1** — Pantalla "Roles" con el listado de roles del sistema.
>
> **Captura 9.2.2** — Creación de un rol y asignación de sus permisos por función.
>
> **Captura 9.2.3** — Vista "Matriz de accesos", que debe coincidir con la matriz de la sección 8.3.
>
> **Captura 9.2.4** — Asignación de un rol a una cuenta y el mismo menú de la aplicación antes y después, para mostrar que las opciones cambian con los permisos.
>
> **Captura 9.2.5** — Bitácora de seguridad con los eventos de rol creado, modificado y asignado.

### 9.3 Gestión de contraseñas

La política completa, con sus reglas y sus mensajes, está en [politica-contrasenas.md](politica-contrasenas.md). Aquí va el resumen de cómo se protege cada contraseña. La tabla relaciona cada política que pide el enunciado con su implementación:

| Política | Cómo se cumple en LabLend | Deficiencia |
| --- | --- | --- |
| Complejidad | Al menos 1 minúscula, 1 mayúscula, 1 dígito y 1 caracter especial; no puede ser común, solo numérica ni parecida al código de usuario o al correo | D20 |
| Longitud | Al menos 12 letras, así que la contraseña tiene como mínimo 14 caracteres | D20 |
| Tiempo de vida útil | Vence a los 90 días; al vencer, el sistema exige cambiarla antes de cualquier otra acción | D21 |
| Control de histórico | No se pueden reutilizar las últimas 5 contraseñas | D22 |
| Bloqueo al tercer intento | La cuenta se bloquea al tercer inicio de sesión fallido seguido | D23 |
| Desbloqueo | Con el enlace de restablecimiento: elegir una contraseña nueva desbloquea la cuenta | D23, D24 |
| Reinicio | Enlace de restablecimiento de un solo uso, válido 24 horas, enviado al correo de la cuenta | D24, D32 |
| Protocolo de encriptación | Hash Argon2id para las contraseñas y SHA-256 para los enlaces; HTTPS con HSTS para el tráfico | D25, D24, D8 |
| Gestor de contraseñas | La única contraseña que genera el sistema es la de la cuenta inicial del OSI, y se guarda en el gestor de contraseñas del equipo, por ejemplo Bitwarden o KeePassXC (sección 9.4). Las demás cuentas eligen la suya con su enlace de activación, así que el sistema no genera otras contraseñas que haya que resguardar | D26 |

Todos los valores numéricos de la tabla son parámetros de seguridad que el administrador de seguridad ajusta desde la aplicación (D33).

**Cómo se guardan.** Con **Argon2id** (D25), el algoritmo que recomiendan OWASP en su *Password Storage Cheat Sheet* y Django, ganador de la Password Hashing Competition y especificado en el RFC 9106. Con los valores de Django, cada verificación exige unos 100 MiB de memoria, 2 pasadas y paralelismo 8. Esa exigencia de memoria es la defensa: encarece el ataque por fuerza bruta con hardware especializado, que es justamente lo que vuelve barato a un algoritmo liviano. Antes no estaba definido y se usaba PBKDF2-SHA256 por omisión, sin documentarlo.

**Qué se exige al elegirla.** La política de complejidad y longitud se valida en **toda** creación y cambio de contraseña, respondiendo 400 con la lista de requisitos que no se cumplen (D20). Antes el cambio de contraseña no validaba nada.

**Historial.** No se pueden reutilizar las **últimas 5** contraseñas —la actual y las 4 anteriores— en ningún camino: el cambio propio, el cambio por vencimiento y los enlaces de activación y de restablecimiento (D22). Una más antigua sí se puede volver a usar.

**Vencimiento.** Las contraseñas vencen a los **90 días** (D21; es un parámetro de seguridad, D33). El usuario la renueva sin intervención del administrador: inicia sesión con la contraseña vencida y el sistema le exige cambiarla antes de cualquier otra acción, pidiendo la actual y una nueva. Mientras no la cambie, el resto de las peticiones se rechazan.

**Cambio propio.** Exige la contraseña actual (D14), con un límite de 3 intentos por minuto por usuario. Así una sesión robada o un equipo dejado abierto no alcanzan para apropiarse de la cuenta.

**Bloqueo por intentos fallidos.** Al **tercer** intento fallido seguido la cuenta se bloquea (D23; el número de intentos es un parámetro de seguridad, D33). Antes solo había un límite por minuto que se reiniciaba solo, lo que permitía probar contraseñas indefinidamente.

**Recuperación.** Si la persona olvidó su contraseña o su cuenta quedó bloqueada, lo solicita al administrador de seguridad, que genera un **enlace de restablecimiento de un solo uso** con vencimiento de 24 horas (D24; la vigencia es un parámetro de seguridad, D33). Al generarlo, la contraseña anterior deja de funcionar y se cierran las sesiones abiertas. El enlace se envía al correo de la cuenta y nadie más lo ve, tampoco el administrador (D32): el servidor guarda únicamente un hash SHA-256, así que ni quien lea la base de datos puede reconstruirlo.

Elegir una contraseña nueva, por cualquiera de estos caminos, **también desbloquea la cuenta y reinicia el plazo de vigencia**: está implementado en un solo lugar, el método `set_password` del modelo de usuario (`core/models.py`), de modo que ningún camino puede olvidarse de hacerlo.

Para las cuentas de administrador de seguridad no se generan enlaces. Se recuperan desde el servidor: si una queda bloqueada pero su dueño recuerda la contraseña, `unlock_account` la desbloquea sin cambiarla y queda en la bitácora; si además olvidó la contraseña, `changepassword` asigna una nueva, que cumple la misma política.

**Parámetros configurables.** Los números de esta sección son los valores por omisión. El administrador de seguridad los cambia desde la pantalla **Parámetros** (D33): la vigencia y el aviso previo, el historial, los mínimos de letras y de cada tipo de carácter, la vigencia de los enlaces, los intentos antes del bloqueo, los límites por minuto y la duración de la sesión. Cada parámetro tiene un mínimo que impide configurar una política más débil que la descrita aquí, y un máximo. El cambio rige de inmediato, la aplicación actualiza sus textos y reglas con los valores nuevos, y queda en la bitácora con los valores anteriores y los nuevos.

**Qué queda registrado.** La bitácora de seguridad guarda el cambio de contraseña propio, el intento con la contraseña actual incorrecta, la generación de cada enlace, el restablecimiento, la activación de la cuenta, el inicio de sesión con contraseña vencida, el bloqueo, el desbloqueo (D28) y cada cambio de los parámetros de seguridad (D33).

> **Captura 9.3.1** — Mensaje de error al elegir una contraseña que no cumple la política, con los requisitos incumplidos.
>
> **Captura 9.3.2** — Cambio de la contraseña propia, mostrando que se pide la actual.
>
> **Captura 9.3.3** — Rechazo por historial al intentar reutilizar una contraseña anterior.
>
> **Captura 9.3.4** — Pantalla de contraseña vencida, que no deja hacer nada más hasta cambiarla.
>
> **Captura 9.3.5** — Cuenta bloqueada tras tres intentos fallidos, vista por el administrador de seguridad.
>
> **Captura 9.3.6** — Enlace de restablecimiento generado: el aviso al administrador con el correo de destino, y el correo recibido en Mailpit.
>
> **Captura 9.3.7** — Hash Argon2id en la base de datos, para mostrar que la contraseña no se guarda en claro. Se obtiene con:
>
> ```
> docker compose -p lablend -f backend/docker-compose.yml -f hosting/compose.backend.yml --env-file backend/.env exec db psql -U lablend -d lablend -c "select username, left(password, 40) from core_user;"
> ```
>
> **Captura 9.3.8** — Pantalla "Parámetros de seguridad" con un valor fuera de rango rechazado, y el evento "Parámetros de seguridad modificados" en la bitácora con los valores anteriores y los nuevos.

### 9.4 Usuario con rol de OSI

El **Oficial de Seguridad de la Información (OSI)** es, en LabLend, la cuenta con el rol **AdministradorSeguridad**. Es el único rol que administra usuarios y roles, y no tiene ningún permiso sobre el inventario ni los préstamos (D18).

**La cuenta inicial.** La primera cuenta OSI no se crea desde la aplicación, porque todavía no hay nadie que pueda crearla. Se crea en el servidor con el comando `create_initial_admin`, que:

- se niega a ejecutarse si ya existe un administrador de seguridad (D3);
- genera el código de usuario con el prefijo `adm.`, por ejemplo `adm.ahinojosa` (D11);
- genera una contraseña aleatoria de 24 caracteres que cumple la política y la muestra **una sola vez**. Esa contraseña se guarda de inmediato en el gestor de contraseñas del equipo; no se escribe en ningún archivo, correo ni chat.

Desde esa cuenta se crean las demás, también otras cuentas OSI si hace falta: el rol de seguridad solo se puede dar al crear la cuenta, nunca a una cuenta existente (D18).

**Inicio de sesión.** El OSI entra como cualquier usuario: con su código `adm.` y su contraseña, en la misma pantalla de inicio de sesión. Le rigen las mismas reglas que a los demás: bloqueo al tercer intento fallido, vencimiento de la contraseña y duración de la sesión.

**Qué puede hacer.** Tiene siempre los 9 permisos del área de seguridad, y la aplicación le muestra solo esas opciones en el menú:

| Opción del menú | Permisos | Qué hace |
| --- | --- | --- |
| Usuarios | ver_usuarios, crear_usuarios, modificar_usuarios, asignar_roles, generar_enlaces | Altas, bajas y modificaciones de cuentas, asignación de roles y enlaces de activación y de restablecimiento (9.1, 9.3) |
| Roles | ver_roles, gestionar_roles | Roles, sus permisos y la matriz de accesos (9.2) |
| Bitácora de seguridad | ver_bitacoras | Eventos de seguridad, incluidos los inicios y cierres de sesión (sección 14) |
| Parámetros | configurar_parametros | Valores de la política de contraseñas, del bloqueo y de las sesiones (9.3) |

**Cómo se protege esta cuenta.**

- **Rol protegido.** El rol AdministradorSeguridad no se puede modificar ni eliminar, y siempre conserva todos los permisos de seguridad (D27).
- **Nadie la modifica desde afuera.** Ni siquiera otro OSI: cada uno cambia solo sus propios datos, desde su perfil (D27).
- **Nunca queda el sistema sin OSI.** No se puede desactivar al último administrador de seguridad activo.
- **No se le generan enlaces.** Si un OSI queda bloqueado, se desbloquea en el servidor con `unlock_account`, sin cambiar su contraseña; si además la olvidó, se repone con `changepassword`, que aplica la misma política. Así, una cuenta OSI no se puede tomar con un enlace enviado a su correo.
- **Sus acciones quedan registradas.** Todo lo que hace queda en la bitácora de seguridad (sección 14), y como no puede modificarla, tampoco puede borrar su rastro.

> **Captura 9.4.1** — Inicio de sesión con la cuenta OSI (`adm.…`) en el sistema publicado.
>
> **Captura 9.4.2** — Menú de la cuenta OSI, con las opciones Usuarios, Roles, Bitácora de seguridad y Parámetros, y sin opciones del inventario.
>
> **Captura 9.4.3** — Entrada de la cuenta OSI en el gestor de contraseñas del equipo, con la contraseña oculta.
>
> **Captura 9.4.4** — Rol AdministradorSeguridad en la pantalla "Roles", mostrado como protegido y de solo lectura.

## 10. Principios de diseño seguro y reglas de oro de OWASP

Las deficiencias de la sección 8 no se corrigieron una por una de forma aislada: cada corrección aplica un principio de diseño seguro. Esta sección agrupa el trabajo por principio y señala en qué deficiencias se demuestra.

Una misma corrección puede sostener más de un principio, y aquí se la cita en todos los que refuerza. La columna "Se demuestra en" de las tablas de la sección 8 indica, en cambio, dónde se demuestra **principalmente** cada deficiencia, para que cada una tenga un lugar único de referencia.

Los siete principios que pide el enunciado están en 10.1 a 10.5, 10.9 y 10.10. Las reglas de oro de OWASP, que completan esos principios, están en 10.6 a 10.8: defensa en profundidad, fallar de forma segura y minimizar la superficie de ataque. Cada principio se desarrolla con más detalle, con el código que lo implementa, en [principios-diseno-seguro.md](principios-diseno-seguro.md).

La bitácora de aplicación (D34) también aplica la segregación de roles: la lee el administrador de laboratorio, no el OSI. Además aplica la defensa en profundidad: cada operación del laboratorio deja rastro aunque las demás barreras fallen.

### 10.1 Mínimo privilegio

Cada cuenta recibe solo los permisos que su función necesita. El administrador de laboratorio dejó de poder editar cuentas ajenas y cambiarles la contraseña (D13), y se eliminó el superusuario de Django, que pasaba todas las comprobaciones de permisos por el simple hecho de ser superusuario (D27). No queda ninguna cuenta por encima del control de acceso.

### 10.2 Segregación de roles

Administrar la seguridad y administrar el negocio son funciones distintas y están en roles distintos, con una regla que impide acumular los dos en una misma cuenta (D18). Quien crea cuentas y lee las bitácoras no puede mover el inventario, así que nadie puede encubrir sus propias acciones.

### 10.3 Mediación completa

Toda petición se verifica, siempre, en un solo lugar. `RolePermission` es la clase de permiso predeterminada de todas las vistas (D16), y ninguna cuenta tiene excepciones (D27). Además se eliminó la autenticación HTTP Basic, que Django REST Framework acepta por omisión en todos los endpoints y que se verificaba **antes** del límite de intentos, dejando una vía para probar contraseñas sin tropezar con el bloqueo (D30).

### 10.4 Economía del mecanismo

Un solo mecanismo, simple, en lugar de varios parecidos. Hay una única forma de autenticarse —la sesión que se obtiene en `/user/token/` (D30)— y una única clase que verifica permisos (D16). Cuanto menos código de seguridad haya, menos lugares donde equivocarse.

### 10.5 Seguridad por defecto

La configuración insegura exige pedirla explícitamente; la segura es la que queda si nadie hace nada. `DEBUG` solo se activa si `DJANGO_DEBUG` vale `true`, `1` o `yes`: cualquier otro valor, un error de tipeo o la ausencia de la variable lo dejan apagado (D5). La clave secreta no tiene valor por omisión y el servidor **no arranca** sin ella (D1). Sin `DEBUG`, el servidor tampoco arranca si faltan los dominios permitidos o los orígenes de CORS. Las dependencias se actualizaron a versiones con soporte de seguridad (D10), y el tráfico va por HTTPS con redirección y HSTS (D8).

### 10.6 Defensa en profundidad

Varias barreras para el mismo riesgo, de modo que una falla no alcance. La cookie de sesión es `HttpOnly`, así que un error de XSS en la aplicación no permitiría leerla y robar la sesión, y es `SameSite=Lax` y `Secure` (D7). Eso se pudo hacer porque la aplicación y la API se sirven desde el mismo dominio. A ello se suman HSTS y la redirección a HTTPS (D8), y la bitácora que deja rastro si algo falla igual (D28).

### 10.7 Fallar de forma segura

Ante un error o una entrada inesperada, el sistema rechaza y no revela. El inicio de sesión responde un único 401 genérico —"Código de usuario o contraseña incorrectos"— si el código no existe, si la contraseña es incorrecta, si la cuenta está desactivada o si está bloqueada, y verifica la contraseña en todos los casos para no delatar nada por el tiempo de respuesta (D12). Las validaciones del modelo que antes provocaban un 500 con la traza completa ahora devuelven 400 con un mensaje claro, el préstamo se revierte entero si falla y los errores inesperados se registran sin mostrar detalles internos (D29). Con `DEBUG` apagado, un error no expone el código ni la configuración (D5).

### 10.8 Minimizar la superficie de ataque

Lo que no se usa, se quita. Se eliminó el panel `/admin/` de Django en todos los entornos, no solo en producción (D9); se quitó la configuración de correo Gmail, que el sistema no usaba (D2), y el correo volvió solo para enviar los enlaces de contraseña, con sus credenciales fuera del código (D32); se restringió CORS a un único origen en lugar de aceptar credenciales desde cualquiera (D6); y se quitó el botón de Google de la pantalla de login (D31). En el entorno publicado, el backend solo es accesible a través del proxy de entrada.

### 10.9 Mecanismo menos común

No se comparten credenciales ni cuentas. Las migraciones creaban un superusuario con correo y contraseña fijos escritos en el código (D3), y la aplicación Flutter iniciaba sesión sola como superadministrador con esa contraseña, de modo que todos los usuarios compartían la misma cuenta (D4). Hoy cada persona entra con su propia cuenta y su propia contraseña, que nadie más conoce.

### 10.10 Menos asombro

La interfaz no promete lo que el sistema no hace. El menú se arma con los permisos reales, así que no aparecen opciones que el servidor vaya a rechazar (D17); se quitó el botón de Google, que sugería un segundo método de ingreso inexistente (D31); y el botón "Recuperar contraseña", que antes no hacía nada, hoy corresponde a un procedimiento real con enlace de un solo uso (D24).

## 11. Aplicación de seguridad de OWASP: evaluación del Top 10

### 11.1 Evaluación

Se revisaron el código del servidor, el de la aplicación y la configuración del despliegue frente a cada categoría del [OWASP Top 10:2025](https://top10.owasp.org/2025). La tabla indica si el sistema original tenía vulnerabilidades de cada categoría, cuáles eran y en qué sección se tratan. La descripción de cada categoría, en español y en inglés, está en [owasp-top10.md](owasp-top10.md), y el detalle de cada corrección, con el archivo y la línea donde se hizo, en [owasp-correcciones.md](owasp-correcciones.md).

| Código | Categoría | ¿La tenía el sistema? | Deficiencias | Dónde se trata |
| --- | --- | --- | --- | --- |
| A01 | Control de acceso roto | Sí | D6, D13, D15, D16, D17, D18, D19, D27 | 9.1 y 9.2 |
| A02 | Configuración de seguridad incorrecta | Sí | D2, D5, D7, D9, D35 | **11.3** y 13 (D35) |
| A03 | Fallas en la cadena de suministro de software | Sí | D10, D36 | **11.4** y 13 (D36) |
| A04 | Fallas criptográficas | Sí | D1, D8, D25 | **11.2** (D1, D8) y 9.3 (D25) |
| A05 | Inyección | No | — | Esta sección |
| A06 | Diseño inseguro | Sí | D26, D31 | 9.3 y 10.10 |
| A07 | Fallas de autenticación | Sí | D3, D4, D12, D14, D20, D21, D22, D23, D24, D30, D32, D33 | 9.1, 9.3 y 9.4 |
| A08 | Fallas de integridad del software o de los datos | No | — | Esta sección |
| A09 | Fallas en el registro y las alertas de seguridad | Sí | D28, D34 | 14 |
| A10 | Manejo incorrecto de condiciones excepcionales | Sí | D29 | **11.5** |

D11, el código de usuario, no tiene categoría OWASP: es un requisito del curso.

**Categorías sin vulnerabilidades.**

- **A05, inyección:** el sistema no construye SQL a mano. Todas las consultas, también las de los filtros de búsqueda, pasan por el ORM de Django, que envía los datos del usuario como parámetros y no como parte de la consulta.
- **A08, integridad:** el sistema no descarga ni ejecuta código, complementos ni actualizaciones de terceros mientras funciona.

**Correcciones de esta sección.** El enunciado pide corregir al menos dos vulnerabilidades del Top 10 que no estén relacionadas con los demás puntos del proyecto. Por eso esta sección no repite las de control de acceso (A01) ni las de autenticación (A07), que se demuestran en la sección 9, ni las de registro (A09), que se demuestran en la 14. Se presentan cuatro categorías que no dependen de usuarios, roles, contraseñas ni bitácoras: A04, A02, A03 y A10.

### 11.2 A04 — Fallas criptográficas (D1 y D8)

**D1. Clave secreta publicada.**

- **Vulnerabilidad:** la `SECRET_KEY` de Django, con la que se firman las sesiones y los tokens CSRF, estaba escrita en `settings.py` y publicada en GitHub.
- **Riesgo:** quien la conociera podía falsificar cookies firmadas.
- **Corrección:** la clave se lee de la variable de entorno `DJANGO_SECRET_KEY`, sin valor por omisión, así que el servidor **no arranca** sin ella. Cada instalación genera la suya, y la de producción es distinta de la de desarrollo.

**D8. Tráfico en claro.**

- **Vulnerabilidad:** el sistema funcionaba por HTTP con `runserver`, el servidor de desarrollo de Django.
- **Riesgo:** las contraseñas y la cookie de sesión viajaban sin cifrar, y cualquiera en la misma red podía leerlas.
- **Corrección:** el sistema publicado se sirve por HTTPS. HTTP redirige a HTTPS, y la cabecera `Strict-Transport-Security` (HSTS) de un año obliga al navegador a usar siempre HTTPS. La API corre con Gunicorn, un servidor de producción.

> **Captura 11.2.1** — `settings.py` antes (con la clave escrita, en el historial de GitHub) y después (leyendo `DJANGO_SECRET_KEY`), y el servidor negándose a arrancar sin la variable.
>
> **Captura 11.2.2** — Cabecera `Strict-Transport-Security` y redirección de HTTP a HTTPS en el sistema publicado. Se obtienen con:
>
> ```
> curl -s -D - -o /dev/null https://lablend.dontrisk.org/ | grep -i strict
> curl -s -o /dev/null -w "%{http_code} -> %{redirect_url}\n" http://lablend.dontrisk.org/
> ```

### 11.3 A02 — Configuración de seguridad incorrecta (D2, D5, D7 y D9)

- **D5, `DEBUG` activo.** Ante cualquier error, el servidor mostraba el código, la configuración y las rutas. Ahora `DEBUG` está apagado salvo que se pida explícitamente con `DJANGO_DEBUG`, y sin `DEBUG` el servidor no arranca si faltan los dominios permitidos o los orígenes de CORS.
- **D9, panel `/admin/` abierto.** Permitía gestionar usuarios fuera de la aplicación, sin sus permisos ni sus bitácoras. Se quitaron la ruta y la aplicación `django.contrib.admin` en todos los entornos, y `/admin/` responde 404.
- **D7, cookie de sesión legible desde JavaScript.** Un XSS podía robar la sesión. La cookie es ahora `HttpOnly`, `Secure` y `SameSite=Lax`, porque la aplicación y la API se sirven desde el mismo dominio.
- **D2, credenciales en el código.** Las credenciales de la base de datos y del correo se leen del archivo `.env`, que está fuera del repositorio.

> **Captura 11.3.1** — Respuesta del servidor con `DEBUG` apagado ante un error, sin traza ni configuración.
>
> **Captura 11.3.2** — `/admin/` respondiendo 404 en el sistema publicado.
>
> **Captura 11.3.3** — Cookie de sesión en las herramientas del navegador, mostrando las marcas `HttpOnly`, `Secure` y `SameSite=Lax`.
>
> **Captura 11.3.4** — Resultado de `python manage.py check --deploy`, con la única advertencia restante (`SECURE_HSTS_PRELOAD`) y su justificación: anunciar `preload` solo sirve si el dominio se inscribe en la lista de los navegadores, y salir de esa lista lleva meses.

### 11.4 A03 — Fallas en la cadena de suministro de software (D10)

- **Vulnerabilidad:** el sistema usaba Django 3.2 y Pillow 8.2, que ya no reciben parches de seguridad; Django 3.2 perdió soporte en abril de 2024.
- **Riesgo:** cualquier vulnerabilidad publicada después en esas versiones quedaba abierta para siempre.
- **Corrección:** se actualizó a Django 5.2 LTS con Python 3.12 y PostgreSQL 17, y a versiones con soporte de las demás librerías. Los rangos de `requirements.txt` admiten parches, pero no saltos de versión mayor que puedan romper el sistema.

> **Captura 11.4.1** — `requirements.txt` antes y después de la actualización.

### 11.5 A10 — Manejo incorrecto de condiciones excepcionales (D29)

- **Vulnerabilidad:** un préstamo con la fecha de devolución anterior a la de préstamo provocaba un error 500, y con `DEBUG` activo mostraba la traza completa.
- **Riesgo:** la traza revelaba detalles internos del sistema. Además, un error a mitad del préstamo podía dejar el stock descontado sin que el préstamo existiera.
- **Corrección:** las validaciones se convierten en respuestas 400 con un mensaje claro. El préstamo se crea dentro de una transacción, así que, si algo falla, se revierte entero, también su efecto en el stock. Los errores inesperados se registran en el servidor y el usuario recibe un mensaje genérico, sin detalles internos.

> **Captura 11.5.1** — Préstamo con una fecha de devolución inválida: la aplicación muestra el mensaje del servidor (respuesta 400), sin error 500 ni traza.


## 12. Escaneo de vulnerabilidades

### 12.1 Herramientas y procedimiento

Se usaron tres herramientas, cada una en su imagen de Docker, para no instalar nada en el equipo:

| Herramienta | Versión | Qué revisa |
| --- | --- | --- |
| **OWASP ZAP** (Zed Attack Proxy) | 2.17.1 | Escáner general de aplicaciones web. Se usó en dos modos: `zap-baseline.py` (rastreo y análisis pasivo de la aplicación web) y `zap-api-scan.py` (ataque activo de cada ruta de la API: inyección SQL, XSS, inyección de comandos, recorrido de rutas, entre otras 119 reglas) |
| **Nikto** | 2.6.1 | Configuración del servidor web: cabeceras, versión, archivos y carpetas expuestos, métodos HTTP |
| **SQLmap** | 1.10.11 | Inyección SQL, en profundidad, sobre los parámetros que llegan a la base de datos |

**Qué se escaneó.** El sistema publicado, https://lablend.dontrisk.org, el 4 de diciembre de 2026, con la versión desplegada en ese momento. Este es el escaneo **inicial**: todavía no incluye los controles de la sección 13.

La aplicación Flutter se dibuja en un lienzo y no tiene enlaces HTML que un rastreador pueda seguir. Por eso ZAP lee además la especificación OpenAPI que publica el propio sistema en `/api/schema/`, para conocer todas las rutas de la API.

En producción, SQLmap se usó solo sobre el **catálogo público** (`/item/list/items/`, parámetros `name`, `marca` y `categories`), con nivel 3 y riesgo 1. El inicio de sesión no se probó ahí, porque el límite real de 3 intentos por minuto (D12, D33) responde 429 a la cuarta prueba. Tampoco las rutas con sesión, para no crear cuentas de prueba en el sistema en uso.

**Comandos**, desde la raíz del repositorio:

```
docker run --rm -v "<reportes>:/zap/wrk:rw" ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t https://lablend.dontrisk.org -I -r zap-antes-web.html
docker run --rm -v "<reportes>:/zap/wrk:rw" ghcr.io/zaproxy/zaproxy:stable zap-api-scan.py -t https://lablend.dontrisk.org/api/schema/ -f openapi -I -r zap-antes-api.html
docker run --rm -v "<reportes>:/out" nikto -h https://lablend.dontrisk.org -Format htm -o /out/nikto-antes.html
docker run --rm sqlmap -u "https://lablend.dontrisk.org/item/list/items/?name=oscilo&marca=1&categories=1" -p "name,marca,categories" --level=3 --risk=1 --batch
```

La imagen de Nikto se construye desde su repositorio oficial (`docker build -t nikto https://github.com/sullo/nikto.git`), y la de SQLmap con el paquete oficial de PyPI (`pip install sqlmap`).

Todos los reportes están en [docs/escaneos/](escaneos/).

### 12.2 Resultados del escaneo inicial

**OWASP ZAP.** Reportes: [zap-antes-web.html](escaneos/zap-antes-web.html) y [zap-antes-api.html](escaneos/zap-antes-api.html).

| Riesgo | Tipos de alerta |
| --- | --- |
| Alto | 0 |
| Medio | 2 |
| Bajo | 7 |
| Informativo | 8 |

| Alerta (código ZAP) | Riesgo | Dónde aparece | CWE |
| --- | --- | --- | --- |
| Content Security Policy (CSP) Header Not Set (10038) | Medio | La aplicación web (`/`) | 693 |
| Missing Anti-clickjacking Header (10020) | Medio | La aplicación web (`/`) | 1021 |
| Cross-Origin-Embedder-Policy Header Missing (90004) | Bajo | La aplicación web | 693 |
| Cross-Origin-Opener-Policy Header Missing (90004) | Bajo | La aplicación web | 693 |
| Cross-Origin-Resource-Policy Header Missing (90004) | Bajo | La aplicación web y las rutas públicas de la API | 693 |
| Permissions Policy Header Not Set (10063) | Bajo | La aplicación web | 693 |
| X-Content-Type-Options Header Missing (10021) | Bajo | Los archivos de la aplicación web | 693 |
| In Page Banner Information Leak (10009) | Bajo | La página de error 404 de nginx (`/sitemap.xml`) muestra `nginx/1.29.8` | 497 |
| Unexpected Content-Type was returned (100001) | Bajo | Rutas inexistentes de la API, que responden 404 en HTML | — |

Las informativas no son vulnerabilidades, sino observaciones:

- comentarios en el HTML (10027);
- aplicación web moderna (10109);
- directivas de caché a revisar (10015);
- contenido que se puede y que no se puede guardar en caché (10049);
- respuestas 4xx a las peticiones de ataque (100000);
- formulario de autenticación detectado (10111);
- correo en la consulta de los filtros de búsqueda (10024).

El escaneo activo de la API no encontró inyección SQL, XSS, inyección de comandos ni recorrido de rutas: pasaron 119 reglas.

**Cloudflare oculta el servidor real.** El dominio está detrás de Cloudflare, que reemplaza la cabecera `Server` por `cloudflare`. Por eso ZAP no vio la versión de nginx en las cabeceras. Sí la encontró en el cuerpo de una página de error, como muestra la tabla.

**SQLmap.** Registro: [sqlmap-antes-catalogo.txt](escaneos/sqlmap-antes-catalogo.txt). Ningún parámetro del catálogo (`name`, `marca`, `categories`) es inyectable, tras 59 técnicas de inyección. Las 640 respuestas 400 del registro son de la propia aplicación, que rechaza valores de filtro inválidos (por ejemplo, una marca que no existe), no de Cloudflare.

**Nikto, bloqueado por Cloudflare.** Reporte: [nikto-antes-bloqueado.html](escaneos/nikto-antes-bloqueado.html). Nikto alcanzó a identificar:

- que el sitio está detrás de Cloudflare;
- el certificado TLS de Let's Encrypt, comodín para `*.dontrisk.org`;
- el anuncio de HTTP/3.

Al 3 % de sus pruebas, Cloudflare empezó a rechazar sus conexiones TLS, y Nikto se detuvo tras 20 errores. Lo mismo pasó en un segundo intento a una petición por segundo: Cloudflare reconoce la huella TLS de la herramienta, no la velocidad. El bloqueo es en sí un resultado: hay una capa de defensa delante del servidor que frena los escáneres automáticos. Para completar el escaneo habría que autorizar la herramienta del lado de Cloudflare.

> **Captura 12.1** — Ejecución del escaneo de ZAP contra el sistema publicado, con el resumen `FAIL-NEW`/`WARN-NEW`/`PASS`.
>
> **Captura 12.2** — Resumen del reporte inicial de ZAP ([zap-antes-web.html](escaneos/zap-antes-web.html)), con el número de alertas por nivel de riesgo.
>
> **Captura 12.3** — Final de la salida de SQLmap sobre el catálogo: "all tested parameters do not appear to be injectable".
>
> **Captura 12.4** — Salida de Nikto con el bloqueo de Cloudflare ("ssl connect failed").

## 13. Controles aplicados y verificación

### 13.1 Controles aplicados

Cada alerta media se corrige con un control en la configuración, y las bajas también, salvo una que se acepta con su justificación. Estos controles son las deficiencias D35 (cabeceras de seguridad) y D36 (CanvasKit servido desde el propio sitio) de la sección 8.1. Los controles de cabeceras están en `hosting/nginx.conf`, la puerta de entrada de todas las respuestas, así que protegen tanto la aplicación web como la API.

**Una primera versión de los controles.** El 1 de diciembre se desplegó y escaneó una primera versión de estas cabeceras, que autorizaba los scripts en línea por su hash y permitía cualquier estilo en línea (`'unsafe-inline'`). Sus reportes están en [docs/evidencia/zap/](evidencia/zap/). Ese escaneo "después" eliminó las dos alertas medias, pero mostró una nueva: `CSP: style-src unsafe-inline` (riesgo medio). Además, los hashes cambiaban con cada compilación de Flutter. La versión final que se describe aquí reemplaza ambas cosas: no hay scripts en línea, y los estilos se aceptan solo con un nonce. Antes del escaneo inicial de la sección 12 se retiró esa primera versión del servidor, para escanear el sistema sin controles.

Antes de desplegarlos, los controles se probaron en una copia local del entorno publicado, con la misma configuración de nginx, Gunicorn y la aplicación compilada para producción. En esa prueba se verificó que la aplicación siguiera funcionando con todas las cabeceras activas:

- la carga;
- el inicio de sesión;
- el registro de equipos y préstamos;
- las bitácoras;
- la escritura con tildes;
- la documentación Swagger.

La consola del navegador no mostró ninguna violación de la política.

| Alerta | Riesgo | Control aplicado | Archivo |
| --- | --- | --- | --- |
| CSP no definida | Medio | Cabecera `Content-Security-Policy`. Solo permite scripts del propio sitio, sin scripts en línea ni `eval()`. Los estilos que inserta Flutter se aceptan solo si llevan un *nonce*, un valor aleatorio que nginx genera en cada carga, en lugar de permitir cualquier estilo en línea. Para lograrlo, la aplicación se compila con su motor (CanvasKit) incluido en lugar de cargarlo del CDN de Google (`--no-web-resources-cdn --csp`), e `index.html` dejó de tener scripts en línea | `hosting/nginx.conf`, `frontend/web/index.html`, `frontend/web/flutter_bootstrap.js` |
| Falta protección contra clickjacking | Medio | `X-Frame-Options: DENY` y `frame-ancestors 'none'` en la CSP: ningún sitio puede mostrar LabLend dentro de un marco | `hosting/nginx.conf` |
| Falta COEP, COOP y CORP | Bajo | `Cross-Origin-Embedder-Policy: require-corp`, `Cross-Origin-Opener-Policy: same-origin` y `Cross-Origin-Resource-Policy: same-origin`: el sitio queda aislado de otras pestañas, y ningún otro sitio puede incrustar sus recursos | `hosting/nginx.conf` |
| Falta Permissions-Policy | Bajo | Se bloquean cámara, micrófono, ubicación, pagos y USB, que la aplicación no usa | `hosting/nginx.conf` |
| Falta X-Content-Type-Options | Bajo | `nosniff` en todas las respuestas | `hosting/nginx.conf` |
| Versión de nginx en las páginas de error | Bajo | `server_tokens off`, y nginx actualizado de la rama 1.29, que ya no recibe parches, a la estable 1.30 | `hosting/nginx.conf`, `hosting/compose.yml` |
| Content-Type inesperado | Bajo | **Riesgo aceptado**: son rutas inexistentes de la API, que Django responde con un 404 genérico en HTML, sin información interna | — |

Además, se agregaron dos controles que surgieron al probar la copia local con el escaneo activo completo de ZAP (`zap-full-scan.py`):

- **Carpetas con 404.** Una carpeta de la aplicación, como `/icons`, respondía distinto que una ruta inexistente, y eso revelaba la estructura del sitio. Ahora responde 404, como cualquier ruta inexistente (`try_files` en `hosting/nginx.conf`).
- **`Referrer-Policy: same-origin`.** Las direcciones internas no se envían a otros sitios.

### 13.2 Escaneo de verificación

Después de desplegar los controles de 13.1, se repitieron los mismos escaneos de ZAP contra https://lablend.dontrisk.org. Antes se comprobó en el sitio que la versión nueva estaba activa:

- la CSP con nonce;
- `Cache-Control: no-store` en la página;
- `/icons` respondiendo 404;
- CanvasKit servido desde el propio sitio;
- la aplicación cargando en el navegador sin violaciones de la política.

Reportes: [zap-despues-web.html](escaneos/zap-despues-web.html) y [zap-despues-api.html](escaneos/zap-despues-api.html).

| Riesgo | Escaneo inicial | Escaneo final |
| --- | --- | --- |
| Alto | 0 | 1 (falso positivo de inyección SQL, ver debajo) |
| Medio | 2 | **0** |
| Bajo | 7 | 1 (Content-Type inesperado, riesgo aceptado) |
| Informativo | 8 | 8 |

**La aplicación web quedó sin alertas.** En el escaneo de la aplicación web no queda ninguna alerta de riesgo bajo o mayor: pasaron 64 reglas, y solo quedan observaciones informativas sobre la caché, en parte agregadas por Cloudflare. Se corrigieron:

- las dos alertas medias: falta de CSP y de protección contra clickjacking;
- las bajas de las cabeceras: COEP, COOP, CORP, `Permissions-Policy` y `nosniff`;
- la versión de nginx en las páginas de error.

**La alerta alta es un falso positivo.**

- **Qué vio ZAP.** Envió en el campo `password` del inicio de sesión (`POST /user/token/`) las condiciones `ZAP AND 1=1 -- ` y `ZAP AND 1=2 -- `, y vio respuestas distintas.
- **De dónde viene la diferencia.** Del límite de 3 intentos de inicio de sesión por minuto (D12, D33), que corta a mitad de camino una de las dos series de pruebas y responde 429. La base de datos no tiene nada que ver.
- **Por qué solo aparece a veces.** No apareció en el escaneo inicial porque depende de en qué momento el límite corta las pruebas. Las dos series siempre reciben respuestas iguales cuando el límite no interviene.
- **Verificación a mano en producción.** Las dos condiciones de ZAP y una contraseña cualquiera, enviadas con un código de usuario inexistente, recibieron exactamente la misma respuesta: 401 "Código de usuario o contraseña incorrectos".
- **Por qué no puede haber inyección.** La contraseña nunca forma parte de una consulta SQL: el servidor busca la cuenta por su código de usuario con el ORM de Django y compara la contraseña en Python contra su hash Argon2id (sección 11.1, A05).
- **SQLmap lo confirma.** Antes del despliegue, en la copia local del entorno publicado y con el límite de intentos desactivado, SQLmap probó el inicio de sesión con el nivel y el riesgo máximos, y ningún parámetro resultó inyectable.

**SQLmap no se repitió en producción.** Entre los dos escaneos, el único cambio del backend es el comando de consola `unlock_account`, que no es una ruta de la API. Las consultas que SQLmap probó en el catálogo son las mismas, y no encontró nada inyectable (12.2).

**Riesgos aceptados:**

- **Content-Type inesperado (bajo):** son respuestas 404 a rutas inventadas por el escáner, sin datos del sistema.
- **Observaciones informativas:**
  - El correo en la consulta de los filtros de búsqueda viaja cifrado por HTTPS, en rutas que exigen sesión y permiso.
  - Las respuestas que se pueden guardar en caché son archivos públicos de la aplicación.
  - Las respuestas 4xx son el sistema rechazando los ataques.

> **Captura 13.1** — Resumen del reporte final de ZAP de la aplicación web ([zap-despues-web.html](escaneos/zap-despues-web.html)), sin alertas de riesgo bajo o mayor.
>
> **Captura 13.3** — Las peticiones de la alerta de inyección SQL repetidas a mano, todas con la misma respuesta 401.
>
> **Captura 13.2** — Cabeceras de seguridad de la respuesta antes y después, con `curl -s -D - -o /dev/null https://lablend.dontrisk.org/`: antes, sin `Content-Security-Policy` ni `X-Frame-Options`; después, con todas las cabeceras.

## 14. Bitácoras (logs)

LabLend tiene dos bitácoras, separadas porque las revisan personas distintas (segregación de roles, D18):

- la **de aplicación** la revisa el administrador de laboratorio;
- la **de usuario o seguridad** la revisa el administrador de seguridad (OSI).

### 14.1 Bitácora de aplicación (D34)

Registra las funcionalidades críticas del laboratorio: los préstamos y los cambios del inventario.

| Evento | Cuándo se registra | Qué guarda además de quién, cuándo y desde qué IP |
| --- | --- | --- |
| Préstamo registrado | Al registrar un préstamo | Número del préstamo, de quién es, equipos y cantidades, fecha de devolución |
| Préstamo devuelto | Al marcarlo como devuelto, quien sea que lo cierre | Lo mismo que al registrarlo |
| Equipo creado | Al agregar un equipo al inventario | Sus datos: nombre, marca, categorías, número de serie, cantidad |
| Equipo modificado | Al cambiar un equipo o su imagen | Solo los campos que cambiaron, con el valor anterior y el nuevo; por ejemplo, "cantidad: de 2 a 4" |
| Equipo eliminado | Al eliminar un equipo sin préstamos en curso | Sus datos al momento de eliminarlo |
| Marca creada, modificada o eliminada | Al gestionar las marcas | Su nombre, o el anterior y el nuevo |
| Categoría creada, modificada o eliminada | Al gestionar las categorías | Su nombre y descripción, o los valores anteriores y los nuevos |

**Cada operación y su evento se guardan juntos.** Se guardan en la misma transacción: si el evento no se puede guardar, la operación se deshace, así que no puede haber un préstamo sin su registro. Una operación rechazada, como un préstamo sin stock suficiente, no genera evento, porque no cambió nada.

**Consulta.** Se consulta en la pantalla **"Bitácora de aplicación"**, con el permiso `ver_bitacora_aplicacion`, que tiene el rol AdministradorLaboratorio. La pantalla permite buscar por código de usuario o por nombre del equipo, marca o categoría, y filtrar por tipo de evento.

### 14.2 Bitácora de usuario o seguridad (D28)

Registra los eventos de las cuentas y de la seguridad. La tabla relaciona cada evento que pide el enunciado con su registro:

| Evento que pide el enunciado | Eventos de LabLend |
| --- | --- |
| Login de usuarios | Inicio de sesión; cierre de sesión |
| Intentos fallidos | Inicio de sesión fallido; inicio de sesión rechazado por el límite de intentos por minuto; contraseña actual incorrecta al cambiar la contraseña propia |
| Bloqueo de contraseñas | Cuenta bloqueada por intentos fallidos, con el número de intentos |
| Desbloqueo de contraseñas | Cuenta desbloqueada con un enlace |
| Reinicio | Enlace de restablecimiento generado (con el resultado del envío al correo); contraseña restablecida con un enlace; inicio de sesión con la contraseña vencida. Al restablecer la contraseña se cierran todas las sesiones abiertas de la cuenta, y la persona debe iniciar sesión de nuevo |

Además, la bitácora de seguridad registra:

- la creación de cuentas y los cambios que les hace el administrador;
- los cambios del propio perfil y de la propia contraseña;
- los enlaces de activación generados y las cuentas activadas;
- la creación, modificación y eliminación de roles;
- los cambios de los parámetros de seguridad;
- toda acción rechazada por falta de permisos.

Se consulta en la pantalla **"Bitácora de seguridad"**, con el permiso `ver_bitacoras` del OSI, buscando por código de usuario y filtrando por tipo de evento. Las horas de inicio y cierre de cada sesión también quedan en la bitácora de sesiones (`/user/log/`).

### 14.3 Protección de las bitácoras

Las dos bitácoras comparten la misma base (`EventLog`, en `core/models.py`) y las mismas protecciones:

- **Solo crecen.** Sus eventos no se pueden modificar ni eliminar, ni desde la API ni desde el código del servidor: el modelo rechaza cualquier intento, también las operaciones masivas. Quien actúa no puede borrar su rastro.
- **No guardan secretos.** Nunca contienen contraseñas ni enlaces. De un inicio de sesión fallido con un código inexistente, solo se guarda el texto si tiene la forma de un código de usuario, por si alguien escribió su contraseña en ese campo.
- **Se leen igual aunque los datos cambien.** Cada evento guarda el código de usuario y el nombre del registro afectado como texto. Así el evento sigue siendo legible aunque después se elimine el equipo o cambie la cuenta.
- **Cada una tiene su lector.** El OSI no ve la bitácora de aplicación, y el administrador de laboratorio no ve la de seguridad.

> **Captura 14.1** — Pantalla "Bitácora de aplicación" con préstamos registrados y devueltos, y un equipo modificado con su valor anterior y el nuevo.
>
> **Captura 14.2** — Pantalla "Bitácora de seguridad" con un inicio de sesión fallido, el bloqueo de la cuenta y su desbloqueo con un enlace.
>
> **Captura 14.3** — Filtro por tipo de evento en la bitácora de aplicación, por ejemplo "Préstamo registrado".

## 15. Enlaces

1. **Código fuente (GitHub):** https://github.com/Andrewing1000/LabLend (rama `seguridad`)
2. **Sistema publicado (hosting):** https://lablend.dontrisk.org
   - **Usuario OSI (administrador de seguridad):** `adm.ahinojosa`
   - **Contraseña del usuario OSI:** [contraseña]
   - **Usuario de consulta:** [código de usuario]
   - **Contraseña del usuario de consulta:** [contraseña]
3. **Video de la exposición:** [enlace al video]

Documentos complementarios: [política de contraseñas](politica-contrasenas.md), [principios de diseño seguro](principios-diseno-seguro.md), [correcciones OWASP](owasp-correcciones.md) y los reportes de ZAP en [docs/zap/](escaneos/).

## 16. Bibliografía

Biryukov, A., Dinu, D., Khovratovich, D., & Josefsson, S. (2021). *Argon2 memory-hard function for password hashing and proof-of-work applications* (RFC 9106). Internet Engineering Task Force. https://doi.org/10.17487/RFC9106

Damele Assumpção Guimarães, B., & Stampar, M. (s. f.). *sqlmap: Automatic SQL injection and database takeover tool*. https://sqlmap.org/

Django Software Foundation. (2025). *Django documentation* (versión 5.2). https://docs.djangoproject.com/en/5.2/

Encode OSS. (2025). *Django REST framework*. https://www.django-rest-framework.org/

Ferraiolo, D. F., & Kuhn, D. R. (1992). Role-based access controls. En *Proceedings of the 15th National Computer Security Conference* (pp. 554–563). National Institute of Standards and Technology.

Google. (s. f.). *Flutter documentation*. https://docs.flutter.dev/

Grassi, P. A., Fenton, J. L., Newton, E. M., Perlner, R. A., Regenscheid, A. R., Burr, W. E., Richer, J. P., Lefkovitz, N. B., Danker, J. M., Choong, Y.-Y., Greene, K. K., & Theofanos, M. F. (2017). *Digital identity guidelines: Authentication and lifecycle management* (NIST Special Publication 800-63B). National Institute of Standards and Technology. https://doi.org/10.6028/NIST.SP.800-63b

Hodges, J., Jackson, C., & Barth, A. (2012). *HTTP Strict Transport Security (HSTS)* (RFC 6797). Internet Engineering Task Force. https://doi.org/10.17487/RFC6797

OWASP Foundation. (2025). *OWASP Top 10:2025*. https://top10.owasp.org/2025

OWASP Foundation. (s. f.-a). *Authentication cheat sheet*. OWASP Cheat Sheet Series. https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html

OWASP Foundation. (s. f.-b). *Logging cheat sheet*. OWASP Cheat Sheet Series. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

OWASP Foundation. (s. f.-c). *Password storage cheat sheet*. OWASP Cheat Sheet Series. https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html

PostgreSQL Global Development Group. (2024). *PostgreSQL 17 documentation*. https://www.postgresql.org/docs/17/

Saltzer, J. H., & Schroeder, M. D. (1975). The protection of information in computer systems. *Proceedings of the IEEE, 63*(9), 1278–1308. https://doi.org/10.1109/PROC.1975.9939

Sullo, C. (s. f.). *Nikto web server scanner*. GitHub. https://github.com/sullo/nikto

ZAP. (s. f.). *ZAP Docker user guide*. https://www.zaproxy.org/docs/docker/
