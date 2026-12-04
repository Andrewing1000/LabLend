# Correcciones OWASP en LabLend — dónde y cómo se hicieron

Este documento recorre las categorías del [OWASP Top 10:2025](https://top10.owasp.org/2025) y, para cada deficiencia de LabLend clasificada en ellas, explica **qué problema había**, **qué se hizo** y **en qué archivo y línea está la corrección**, junto con la prueba automática que la verifica cuando existe.

Complementa a otros dos documentos: [owasp-top10.md](owasp-top10.md) describe cada categoría, y [proyecto-seguridad.md](proyecto-seguridad.md) (sección 8) tiene la tabla completa de deficiencias con todos los detalles de implementación. Aquí el foco está en **ubicar** cada cambio en el código.

Los enlaces apuntan al archivo y a la línea; las líneas corresponden al estado actual de la rama `seguridad`.

## Resumen

| Código | Categoría | Deficiencias corregidas |
| --- | --- | --- |
| A01 | Control de acceso roto (Broken Access Control) | D6, D13, D15, D16, D17, D18, D19, D27 |
| A02 | Configuración de seguridad incorrecta (Security Misconfiguration) | D2, D5, D7, D9, D35 |
| A03 | Fallas en la cadena de suministro de software (Software Supply Chain Failures) | D10, D36 |
| A04 | Fallas criptográficas (Cryptographic Failures) | D1, D8, D25 |
| A05 | Inyección (Injection) | Ninguna encontrada |
| A06 | Diseño inseguro (Insecure Design) | D26, D31 |
| A07 | Fallas de autenticación (Authentication Failures) | D3, D4, D12, D14, D20, D21, D22, D23, D24, D30 |
| A08 | Fallas de integridad del software o de los datos (Software or Data Integrity Failures) | Ninguna encontrada |
| A09 | Fallas en el registro y las alertas de seguridad (Security Logging and Alerting Failures) | D28, D34 |
| A10 | Manejo incorrecto de condiciones excepcionales (Mishandling of Exceptional Conditions) | D29 |

En total se corrigieron 30 deficiencias clasificadas en ocho categorías. D11 (código de usuario) no figura porque es un requisito del curso, no una categoría OWASP.

---

## A01 — Control de acceso roto

El servidor debe verificar, en cada petición, que quien la hace tiene permiso para esa función. En LabLend los permisos se decidían comparando nombres de rol fijos en cada vista, había un superusuario fuera de todo control y el administrador de laboratorio podía tocar cuentas ajenas.

### D6 — CORS aceptaba credenciales desde cualquier origen

- **Problema:** cualquier sitio web podía hacer peticiones a la API con la sesión del usuario.
- **Qué hicimos:** solo se aceptan los orígenes definidos en la variable de entorno `CORS_ALLOWED_ORIGINS`. Sin `DEBUG`, el servidor no arranca si la variable falta.
- **Dónde:** [settings.py:281](../backend/app/app/settings.py#L281) (lectura de `CORS_ALLOWED_ORIGINS` y error si falta).
- **Prueba:** [test_cors.py](../backend/app/core/tests/test_cors.py) (`test_other_origin_is_rejected`).

### D13 — El administrador de laboratorio podía editar cualquier cuenta

- **Problema:** desde `/user/manage/` podía cambiar datos y contraseñas de cualquier cuenta, incluida la del superadministrador.
- **Qué hicimos:** la gestión de cuentas exige permisos del área de seguridad (`ver_usuarios`, `modificar_usuarios`), que el rol de laboratorio no tiene, así que recibe 403. Además ningún administrador escribe contraseñas ajenas: genera un enlace (D24).
- **Dónde:** [user/views.py:308](../backend/app/user/views.py#L308) (`ManageUserView` y su `required_permission`), [user/serializers.py:192](../backend/app/user/serializers.py#L192) (rechaza el campo `password`).
- **Prueba:** [test_rbac.py](../backend/app/user/tests/test_rbac.py).

### D15 — Roles fijos en el código

- **Problema:** solo había dos roles programados y no se podían crear, editar ni eliminar.
- **Qué hicimos:** RBAC con roles y permisos en la base de datos, varios roles por usuario, un catálogo de 11 permisos en dos áreas y la pantalla "Roles" en la aplicación.
- **Dónde:**
  - Modelos `Permission` y `Role`: [core/models.py:24](../backend/app/core/models.py#L24) y [core/models.py:51](../backend/app/core/models.py#L51).
  - Catálogo de permisos y roles por defecto: [core/rbac.py:26](../backend/app/core/rbac.py#L26) y [core/rbac.py:58](../backend/app/core/rbac.py#L58).
  - API de roles: [user/views.py:484](../backend/app/user/views.py#L484) (`RoleViewSet`) y [user/serializers.py:326](../backend/app/user/serializers.py#L326) (`RoleSerializer`).
  - Migraciones: [0016_rbac_roles.py](../backend/app/core/migrations/0016_rbac_roles.py), [0017_rbac_copy_roles.py](../backend/app/core/migrations/0017_rbac_copy_roles.py), [0018_rbac_remove_legacy_roles.py](../backend/app/core/migrations/0018_rbac_remove_legacy_roles.py).
  - Pantallas: [RolesPage.dart](../frontend/lib/screens/RolesPage.dart) y [role_edit_screen.dart](../frontend/lib/screens/role_edit_screen.dart).
- **Prueba:** [test_roles.py](../backend/app/user/tests/test_roles.py).

### D16 — Cada vista verificaba el rol por su cuenta

- **Problema:** clases como `IsLabAdmin` comparaban el nombre del rol vista por vista; olvidarse de una dejaba la vista abierta.
- **Qué hicimos:** una única clase de permiso, `RolePermission`, es la predeterminada de **todas** las vistas. Cada vista declara el permiso que exige; si no lo declara, falla en lugar de quedar abierta.
- **Dónde:**
  - `RolePermission`: [core/permissions.py:49](../backend/app/core/permissions.py#L49).
  - Error si una vista no declara su permiso: [core/permissions.py:30](../backend/app/core/permissions.py#L30) (`required_permission`).
  - Configurada como predeterminada: [settings.py:221](../backend/app/app/settings.py#L221).
  - Ejemplos de declaración: [item/views.py:13](../backend/app/item/views.py#L13), [loan/views.py:14](../backend/app/loan/views.py#L14), [user/views.py:492](../backend/app/user/views.py#L492).
- **Prueba:** [test_rbac.py](../backend/app/user/tests/test_rbac.py) recorre todas las rutas y comprueba que cada una declara un permiso del catálogo o es pública.

### D17 — El menú de la aplicación usaba nombres de rol fijos

- **Problema:** la aplicación mostraba opciones que el servidor después rechazaba.
- **Qué hicimos:** el inicio de sesión y `/user/me/` devuelven los permisos de la cuenta, y cada opción del menú y cada botón se muestran según el permiso, no según el nombre del rol.
- **Dónde:** [User.dart:48](../frontend/lib/models/User.dart#L48) (`can(permission)`), [app_nav.dart:27](../frontend/lib/widgets/app_nav.dart#L27) (visibilidad de cada opción), [Session.dart:46](../frontend/lib/models/Session.dart#L46) (verificación antes de cada petición), [Permissions.dart](../frontend/lib/models/Permissions.dart) (catálogo en la aplicación).

### D18 — Un mismo administrador gestionaba inventario y cuentas

- **Problema:** sin segregación de funciones, quien gestionaba cuentas también movía el inventario.
- **Qué hicimos:** un rol de administrador de seguridad separado del de laboratorio. Un rol no mezcla permisos de las dos áreas, una cuenta no tiene roles de las dos áreas, y los roles de seguridad solo se asignan al crear la cuenta.
- **Dónde:** [core/models.py:74](../backend/app/core/models.py#L74) (`roles_area`, la regla de áreas), [user/serializers.py:211](../backend/app/user/serializers.py#L211) (`validate_roles`), [user/serializers.py:34](../backend/app/user/serializers.py#L34) (`SecurityRoleSegregation`, 400 al asignar o quitar un rol de seguridad a una cuenta existente).
- **Prueba:** [test_roles.py](../backend/app/user/tests/test_roles.py).

### D19 — No existía una matriz de accesos

- **Problema:** no había forma de verificar qué rol accede a qué función.
- **Qué hicimos:** la matriz en el documento del proyecto (sección 8.3) y la vista "Matriz de accesos" en la aplicación, armada con los roles y permisos reales del servidor.
- **Dónde:** [access_matrix.dart](../frontend/lib/widgets/access_matrix.dart), [proyecto-seguridad.md, sección 8.3](proyecto-seguridad.md#matriz-de-accesos-d19).
- **Prueba:** [test_rbac.py](../backend/app/user/tests/test_rbac.py) comprueba que los roles por defecto tienen exactamente los permisos de la matriz.

### D27 — El superusuario pasaba todas las comprobaciones

- **Problema:** el superusuario de Django tenía todos los permisos y el código le agregaba excepciones explícitas.
- **Qué hicimos:** se eliminó el superusuario (campos `is_superuser` e `is_staff`), se deshabilitó `createsuperuser`, el rol de administrador de seguridad no se puede eliminar, un administrador de seguridad no puede modificar la cuenta de otro y no se puede desactivar al último activo.
- **Dónde:**
  - Comando deshabilitado: [createsuperuser.py](../backend/app/core/management/commands/createsuperuser.py).
  - Último administrador activo: [core/models.py:238](../backend/app/core/models.py#L238) (`User.save`).
  - Rol protegido y roles con usuarios: [core/signals.py:17](../backend/app/core/signals.py#L17) (`protect_roles`).
  - Migración que quita los campos: [0009_remove_user_is_staff_remove_user_is_superuser_and_more.py](../backend/app/core/migrations/0009_remove_user_is_staff_remove_user_is_superuser_and_more.py).
- **Prueba:** [test_models.py](../backend/app/core/tests/test_models.py), [test_commands.py](../backend/app/core/tests/test_commands.py).

---

## A02 — Configuración de seguridad incorrecta

El sistema estaba expuesto por su configuración: depuración activa, credenciales en el código, cookies sin protecciones y el panel de administración abierto.

### D2 — Credenciales de Gmail y de base de datos en el código

- **Problema:** la contraseña de Gmail estaba en `settings.py` y `docker-compose.yml` usaba las credenciales de ejemplo (`changeme`).
- **Qué hicimos:** las credenciales de la base de datos se leen del archivo `.env`, fuera del repositorio, y Docker Compose no arranca si faltan. Se eliminó la configuración de correo, que el sistema no usaba. Cuando el sistema volvió a enviar correos, para los enlaces de contraseña (D32), el servidor de correo y sus credenciales pasaron a leerse también del `.env`.
- **Dónde:** [docker-compose.yml:32](../backend/docker-compose.yml#L32) (`DB_NAME`, `DB_USER`, `DB_PASS` obligatorias), [.env.example](../backend/.env.example) (plantilla sin valores reales).

### D5 — `DEBUG=True`

- **Problema:** ante un error, el servidor mostraba el código, la configuración y las rutas.
- **Qué hicimos:** `DEBUG` está apagado salvo que `DJANGO_DEBUG` valga `true`, `1` o `yes`. Sin `DEBUG`, el servidor no arranca si faltan los dominios permitidos.
- **Dónde:** [settings.py:41](../backend/app/app/settings.py#L41) (`DEBUG`), [settings.py:44](../backend/app/app/settings.py#L44) (`ALLOWED_HOSTS` obligatorio).
- **Prueba:** [test_settings.py](../backend/app/core/tests/test_settings.py) (`test_debug_off_by_default`, `test_missing_allowed_hosts_error`).

### D7 — Cookie de sesión legible desde JavaScript

- **Problema:** `SESSION_COOKIE_HTTPONLY=False` permitía robar la sesión con un XSS.
- **Qué hicimos:** cookie `HttpOnly`, `Secure` y `SameSite=Lax`, con la aplicación y la API servidas desde el mismo dominio.
- **Dónde:** [settings.py:346](../backend/app/app/settings.py#L346).

### D9 — Panel `/admin/` de Django activo

- **Problema:** permitía gestionar usuarios fuera de la aplicación, sin sus permisos ni sus bitácoras.
- **Qué hicimos:** se quitaron la ruta y la aplicación `django.contrib.admin` en todos los entornos; `/admin/` responde 404.
- **Dónde:** [app/urls.py:26](../backend/app/app/urls.py#L26) (sin ruta `admin/`), [settings.py:53](../backend/app/app/settings.py#L53) (`INSTALLED_APPS` sin `django.contrib.admin`).
- **Prueba:** [test_urls.py](../backend/app/core/tests/test_urls.py).

### D35 — Sin cabeceras de seguridad de navegador

- **Problema:** sin CSP ni protección contra clickjacking, que OWASP ZAP marcó como las dos alertas de riesgo medio. Además, las páginas de error de nginx publicaban su versión, de una rama ya sin parches.
- **Qué hicimos:** una CSP estricta (`default-src 'self'`), sin scripts en línea y con los estilos de Flutter autorizados por un nonce que cambia en cada carga. También `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `nosniff`, `Permissions-Policy`, `Referrer-Policy`, COOP/COEP/CORP, `server_tokens off` y nginx 1.30. Las carpetas responden 404.
- **Dónde:**
  - Cabeceras y nonce: [hosting/nginx.conf](../hosting/nginx.conf).
  - Página sin scripts en línea: [frontend/web/index.html](../frontend/web/index.html) y [frontend/web/flutter_bootstrap.js](../frontend/web/flutter_bootstrap.js).
  - Versión de nginx: [hosting/compose.yml](../hosting/compose.yml).
  - Recarga de nginx en cada despliegue: [hosting/deploy.sh](../hosting/deploy.sh).
- **Prueba:** escaneos de ZAP antes y después ([docs/escaneos/](escaneos/)), sección 13 de [proyecto-seguridad.md](proyecto-seguridad.md).

---

## A03 — Fallas en la cadena de suministro de software

### D10 — Dependencias sin soporte de seguridad

- **Problema:** Django 3.2 y Pillow 8.2 ya no recibían parches.
- **Qué hicimos:** Django 5.2 LTS con Python 3.12 y PostgreSQL 17, y versiones con soporte de las demás librerías, con rangos que admiten parches pero no saltos de versión mayor.
- **Dónde:** [requirements.txt](../backend/requirements.txt), [Dockerfile](../backend/Dockerfile).

### D36 — El motor de la aplicación se cargaba desde un CDN de terceros

- **Problema:** CanvasKit, el motor de render de Flutter (unos 37 MB de WebAssembly), se descargaba en cada visita desde `www.gstatic.com`: un tercero ejecutaba código en el origen de la aplicación.
- **Qué hicimos:** se compila con `flutter build web --no-web-resources-cdn --csp`, y CanvasKit se sirve desde el propio dominio.
- **Dónde:** [hosting/deploy.sh](../hosting/deploy.sh) (compilación) y [hosting/up.sh](../hosting/up.sh) (se detiene si la compilación no trae CanvasKit local).

---

## A04 — Fallas criptográficas

### D1 — `SECRET_KEY` publicada en GitHub

- **Problema:** la clave que firma sesiones y tokens estaba escrita en `settings.py`.
- **Qué hicimos:** se lee de `DJANGO_SECRET_KEY`, sin valor por defecto: el servidor no arranca sin ella. Cada instalación genera la suya.
- **Dónde:** [settings.py:27](../backend/app/app/settings.py#L27).

### D8 — Tráfico por HTTP con el servidor de desarrollo

- **Problema:** las contraseñas y la cookie de sesión viajaban en claro, servidas por `runserver`.
- **Qué hicimos:** HTTPS con redirección y HSTS de un año, aplicados en Django y en nginx (que sirve la aplicación Flutter), y Gunicorn como servidor de producción.
- **Dónde:** [settings.py:363](../backend/app/app/settings.py#L363) (redirección y HSTS, activados con `DJANGO_HTTPS`), [hosting/nginx.conf:20](../hosting/nginx.conf#L20) (redirección y cabecera HSTS), [hosting/compose.backend.yml:22](../hosting/compose.backend.yml#L22) (Gunicorn).

### D25 — Algoritmo de hash de contraseñas no definido

- **Problema:** se usaba PBKDF2-SHA256 por omisión, sin decidirlo ni documentarlo.
- **Qué hicimos:** Argon2id como único algoritmo aceptado, el que recomienda OWASP en su *Password Storage Cheat Sheet*. El historial (D22) usa PBKDF2-SHA256 con 1 000 000 de iteraciones fijas, porque el paquete del historial no admite Argon2.
- **Dónde:** [settings.py:129](../backend/app/app/settings.py#L129) (`PASSWORD_HASHERS`), [core/passwords.py:23](../backend/app/core/passwords.py#L23) (`PasswordHistoryHasher`), [politica-contrasenas.md](politica-contrasenas.md).
- **Prueba:** [test_password_hashing.py](../backend/app/user/tests/test_password_hashing.py).

---

## A05 — Inyección

**No se encontraron casos.** LabLend no construye SQL a mano: todas las consultas pasan por el ORM de Django, que envía los datos del usuario como parámetros y no como parte de la consulta. Los filtros de búsqueda usan `django-filter` ([user/filters.py](../backend/app/user/filters.py), [item/filters.py](../backend/app/item/filters.py), [loan/filters.py](../backend/app/loan/filters.py)), que también arma las consultas con el ORM.

---

## A06 — Diseño inseguro

### D26 — Sin procedimiento para generar ni resguardar contraseñas

- **Problema:** el administrador escribía a mano la contraseña de cada cuenta nueva, así que la conocía.
- **Qué hicimos:** las cuentas se crean sin contraseña y el sistema genera un enlace de activación de un solo uso (24 horas) que se envía al correo de la persona (D32); la persona elige su propia contraseña. La cuenta inicial se crea con un comando que genera una contraseña al azar para guardarla en un gestor de contraseñas.
- **Dónde:**
  - Creación sin contraseña: [user/views.py:145](../backend/app/user/views.py#L145) (`CreateUserView`) y [user/serializers.py:192](../backend/app/user/serializers.py#L192).
  - Enlaces (solo se guarda su hash SHA-256): [core/models.py:396](../backend/app/core/models.py#L396) (`PasswordLink`), [core/passwords.py:71](../backend/app/core/passwords.py#L71) (`create_password_link`).
  - Cuenta inicial: [create_initial_admin.py](../backend/app/core/management/commands/create_initial_admin.py).
  - Pantalla de activación: [PasswordLinkPage.dart](../frontend/lib/screens/PasswordLinkPage.dart).
- **Prueba:** [test_activation_link.py](../backend/app/user/tests/test_activation_link.py).

### D31 — Botón de Google que no autenticaba

- **Problema:** la pantalla de login mostraba un botón de Google que solo abría `accounts.google.com`: sugería un segundo método de ingreso inexistente y acostumbraba a escribir credenciales en una página externa.
- **Qué hicimos:** se quitó el botón; el único método de ingreso es el código de usuario y la contraseña.
- **Dónde:** [LoginPage.dart](../frontend/lib/screens/LoginPage.dart) (ya no contiene el botón).

---

## A07 — Fallas de autenticación

Es la categoría con más correcciones: la identidad se verificaba mal en casi todos los caminos (cuentas compartidas, mensajes que revelaban usuarios, contraseñas sin política, sin bloqueo ni recuperación).

### D3 — Superusuario con contraseña fija creado en cada migración

- **Problema:** el correo y la contraseña del superusuario estaban escritos en el código.
- **Qué hicimos:** se eliminó la creación automática. La cuenta inicial es un administrador de seguridad creado con `create_initial_admin`, que genera una contraseña al azar con `secrets`, la muestra una sola vez y se niega a ejecutarse si ya existe un administrador de seguridad.
- **Dónde:** [create_initial_admin.py:45](../backend/app/core/management/commands/create_initial_admin.py#L45).
- **Prueba:** [test_commands.py](../backend/app/core/tests/test_commands.py) (`test_migrations_create_no_users`, `test_passwords_are_unique`, `test_admin_already_exists_error`).

### D4 — La aplicación iniciaba sesión sola como superadministrador

- **Problema:** la contraseña estaba en `main.dart` y todos los usuarios compartían la misma cuenta.
- **Qué hicimos:** se eliminó el inicio automático; cada persona entra por la pantalla de login. Las vistas previas de desarrollo reciben una cuenta con `--dart-define`, sin credenciales en el código.
- **Dónde:** [main.dart](../frontend/lib/main.dart) (sin inicio automático), [preview_credentials.dart:4](../frontend/lib/screens/previews/preview_credentials.dart#L4).

### D12 — El login revelaba qué usuarios existían

- **Problema:** respondía 404 si el correo no existía y 401 si la contraseña era incorrecta.
- **Qué hicimos:** un único 401 "Código de usuario o contraseña incorrectos" para código inexistente, contraseña incorrecta, cuenta desactivada o bloqueada. La contraseña se verifica también para códigos inexistentes, para que el tiempo de respuesta no los delate.
- **Dónde:** [user/views.py:60](../backend/app/user/views.py#L60) (mensaje único), [user/views.py:199](../backend/app/user/views.py#L199) (`CreateTokenView.post`), [user/serializers.py:246](../backend/app/user/serializers.py#L246) (`AuthTokenSerializer`, usa `authenticate()`).
- **Prueba:** [test_user_api.py](../backend/app/user/tests/test_user_api.py), [test_lockout.py](../backend/app/user/tests/test_lockout.py).

### D14 — Cambio de contraseña sin confirmar la actual

- **Problema:** con una sesión robada se podía cambiar la contraseña y el correo de la cuenta.
- **Qué hicimos:** cambiar la contraseña propia exige la actual, con un límite de 3 intentos por minuto. El correo no se puede cambiar.
- **Dónde:** [user/serializers.py:162](../backend/app/user/serializers.py#L162) (`check_current_password`), [user/serializers.py:103](../backend/app/user/serializers.py#L103) (`validate_email`), [core/utils.py:24](../backend/app/core/utils.py#L24) (`CurrentPasswordThrottle`).
- **Prueba:** [test_current_password.py](../backend/app/user/tests/test_current_password.py).

### D20 — La política no se validaba al cambiar la contraseña

- **Problema:** el cambio de contraseña aceptaba cualquier valor.
- **Qué hicimos:** la política (longitud, mayúsculas, minúsculas, dígitos, caracteres especiales, contraseñas comunes, similitud con los datos del usuario e historial) se valida en **toda** creación y cambio, con 400 y la lista de requisitos incumplidos.
- **Dónde:** [settings.py:137](../backend/app/app/settings.py#L137) (`AUTH_PASSWORD_VALIDATORS`), [user/serializers.py:110](../backend/app/user/serializers.py#L110) (`validate_password`).
- **Prueba:** [test_password_policy.py](../backend/app/user/tests/test_password_policy.py).

### D21 — Las contraseñas no vencían

- **Qué hicimos:** vencen a los 90 días. Un middleware revisa **cada petición** y, con la contraseña vencida, solo deja cambiarla o cerrar la sesión; la aplicación muestra una pantalla que no se puede cerrar.
- **Dónde:** [core/models.py](../backend/app/core/models.py) (`password_expires_at`, que lee la vigencia de `SecurityParameters`, D33), [core/middleware.py:35](../backend/app/core/middleware.py#L35) (`PasswordExpiredMiddleware`), [core/models.py:250](../backend/app/core/models.py#L250) (`set_password` reinicia el plazo), [ChangePasswordPage.dart](../frontend/lib/screens/ChangePasswordPage.dart).
- **Prueba:** [test_password_expiry.py](../backend/app/user/tests/test_password_expiry.py).

### D22 — Historial de contraseñas sin configurar

- **Qué hicimos:** no se pueden reutilizar las últimas 5 contraseñas (la actual y las 4 anteriores) en ningún camino de cambio.
- **Dónde:** [core/passwords.py](../backend/app/core/passwords.py) (`PasswordHistoryValidator`, que lee cuántas contraseñas guardar de `SecurityParameters`, D33).
- **Prueba:** [test_password_history.py](../backend/app/user/tests/test_password_history.py).

### D23 — Sin bloqueo de cuenta

- **Problema:** solo había un límite de 3 intentos por minuto que se reiniciaba solo, así que se podían probar contraseñas indefinidamente.
- **Qué hicimos:** la cuenta se bloquea al tercer intento fallido seguido. El contador se actualiza en la base de datos, así que los intentos simultáneos también cuentan. Una cuenta bloqueada no entra ni con la contraseña correcta y se desbloquea con un enlace de restablecimiento.
- **Dónde:** [core/passwords.py](../backend/app/core/passwords.py) (`register_failed_login`, que lee el número de intentos de `SecurityParameters`, D33, e `is_locked`), [user/views.py:207](../backend/app/user/views.py#L207) (rechazo en el login).
- **Prueba:** [test_lockout.py](../backend/app/user/tests/test_lockout.py).

### D24 — Sin desbloqueo ni recuperación de contraseña

- **Problema:** el botón "Recuperar contraseña" no hacía nada.
- **Qué hicimos:** el administrador de seguridad genera un enlace de restablecimiento de un solo uso (24 horas). Al generarlo se invalida la contraseña anterior y se cierran las sesiones abiertas. El servidor guarda solo el hash SHA-256 del enlace, y el enlace viaja en el cuerpo de la petición, no en la URL.
- **Dónde:** [user/views.py:393](../backend/app/user/views.py#L393) (`ResetLinkView`), [user/views.py:450](../backend/app/user/views.py#L450) (`PasswordLinkUseView`), [core/passwords.py:115](../backend/app/core/passwords.py#L115) (`use_link`), [PasswordReset.dart](../frontend/lib/screens/PasswordReset.dart).
- **Prueba:** [test_reset_link.py](../backend/app/user/tests/test_reset_link.py).

### D30 — HTTP Basic aceptado en cualquier endpoint

- **Problema:** Django REST Framework acepta Basic por omisión, y esa verificación ocurría antes del límite de intentos del login, así que se podían probar contraseñas sin tropezar con él.
- **Qué hicimos:** la única autenticación aceptada es la sesión que se obtiene en `/user/token/`.
- **Dónde:** [settings.py:215](../backend/app/app/settings.py#L215) (`DEFAULT_AUTHENTICATION_CLASSES`).
- **Prueba:** [test_authentication.py](../backend/app/user/tests/test_authentication.py) (`test_basic_auth_rejected`).

---

## A08 — Fallas de integridad del software o de los datos

**No se encontraron casos.** El sistema no descarga ni ejecuta código, complementos ni actualizaciones de terceros en tiempo de ejecución, y no deserializa objetos enviados por el cliente: la API solo acepta JSON validado por los serializadores.

---

## A09 — Fallas en el registro y las alertas de seguridad

### D28 — Solo se registraban el inicio y el cierre de sesión

- **Problema:** los intentos fallidos, los bloqueos y los cambios de roles no dejaban rastro.
- **Qué hicimos:** una bitácora de seguridad en una tabla propia que **solo crece**: los eventos no se pueden modificar ni eliminar, ni desde la API ni desde el código. Cada evento guarda fecha, tipo, quién actuó, la cuenta afectada, la IP y el detalle. Se registran inicios de sesión (exitosos, fallidos, rechazados por el límite), bloqueos y desbloqueos, cambios de cuentas, roles y contraseñas, enlaces generados y usados, y toda acción rechazada por permisos. Nunca se guardan contraseñas.
- **Dónde:**
  - Modelo inmutable: [core/models.py:303](../backend/app/core/models.py#L303) (`AppendOnlyQuerySet`), [core/models.py:314](../backend/app/core/models.py#L314) (`EventLog`, la base común de las dos bitácoras) y [core/models.py:347](../backend/app/core/models.py#L347) (`SecurityEvent`).
  - Registro de eventos: [core/audit.py:30](../backend/app/core/audit.py#L30) (`record_event`), [core/audit.py:88](../backend/app/core/audit.py#L88) (no guarda un texto que pueda ser una contraseña escrita en el campo de usuario).
  - Acciones rechazadas por permisos: [core/exceptions.py:19](../backend/app/core/exceptions.py#L19) (`record_denied_action`).
  - Consulta: [user/views.py:186](../backend/app/user/views.py#L186) (`/user/events/`) y [SecurityEventsPage.dart](../frontend/lib/screens/SecurityEventsPage.dart).
- **Prueba:** [test_security_events.py](../backend/app/user/tests/test_security_events.py).

### D34 — Las operaciones del laboratorio no dejaban rastro

- **Problema:** un préstamo registrado o devuelto, o un equipo creado, modificado o eliminado, solo cambiaba los datos: no se podía saber quién lo hizo.
- **Qué hicimos:** una **bitácora de aplicación**, separada de la de seguridad porque la revisa el personal del laboratorio y no el administrador de seguridad (segregación de roles). Registra los préstamos registrados y devueltos, y la creación, modificación y eliminación de equipos, marcas y categorías, con quién actuó, la IP y el detalle (los equipos y cantidades prestados, o los campos que cambiaron con su valor anterior y el nuevo). Solo crece, como la de seguridad. Cada operación y su evento se guardan en la misma transacción: si el evento falla, la operación se deshace.
- **Dónde:**
  - Modelo: [core/models.py:413](../backend/app/core/models.py#L413) (`ApplicationEvent`).
  - Registro: [core/audit.py:51](../backend/app/core/audit.py#L51) (`record_app_event`), [loan/views.py:40](../backend/app/loan/views.py#L40) (préstamos) y [item/views.py:17](../backend/app/item/views.py#L17) (`InventoryLogMixin`, inventario).
  - Consulta: [user/views.py:198](../backend/app/user/views.py#L198) (`/user/app-events/`, permiso `ver_bitacora_aplicacion`) y la pantalla "Bitácora de aplicación" ([SecurityEventsPage.dart](../frontend/lib/screens/SecurityEventsPage.dart)).
- **Prueba:** [test_application_events.py](../backend/app/user/tests/test_application_events.py).

---

## A10 — Manejo incorrecto de condiciones excepcionales

### D29 — Errores de validación que terminaban en 500 con la traza

- **Problema:** un préstamo con la fecha de devolución anterior a la de préstamo provocaba un error 500 y, con `DEBUG` activo, mostraba la traza completa.
- **Qué hicimos:** las validaciones de los modelos se convierten en respuestas 400 con un mensaje claro; el préstamo se crea dentro de una transacción, así que si falla se revierte entero, sin dejar el stock a medias; los errores inesperados se registran en el servidor sin mostrar detalles internos.
- **Dónde:**
  - Manejador de errores de la API: [core/exceptions.py:39](../backend/app/core/exceptions.py#L39) (`api_exception_handler`), configurado en [settings.py:225](../backend/app/app/settings.py#L225).
  - Validación y transacción del préstamo: [loan/serializers.py:42](../backend/app/loan/serializers.py#L42) (validaciones), [loan/serializers.py:63](../backend/app/loan/serializers.py#L63) (`transaction.atomic`), [loan/serializers.py:97](../backend/app/loan/serializers.py#L97) (`select_for_update` sobre el stock).
- **Prueba:** [loan/tests.py](../backend/app/loan/tests.py) (`test_return_date_in_the_past_returns_400`, `test_insufficient_stock_rolls_back_whole_loan`, `test_unexpected_error_hides_details`).
