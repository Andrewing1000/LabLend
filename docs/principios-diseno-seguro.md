# Principios de diseño seguro en LabLend

El enunciado del proyecto (punto 10) pide aplicar siete principios de diseño seguro: segregación de roles, mínimo privilegio, menos asombro, mecanismo menos común, seguridad por defecto, mediación completa y economía del mecanismo.

Estos principios provienen del trabajo de Jerome Saltzer y Michael Schroeder, *The Protection of Information in Computer Systems* (1975), la base clásica del diseño seguro, anterior a OWASP. Este documento explica cada principio, cómo se aplicó en LabLend, qué deficiencias lo demuestran y en qué archivo y línea está la implementación.

Complementa a otros documentos: [proyecto-seguridad.md](proyecto-seguridad.md) (sección 10) resume los principios dentro del documento del proyecto, y [owasp-correcciones.md](owasp-correcciones.md) ubica en el código cada corrección por categoría del OWASP Top 10. Las deficiencias (D1 a D31) están detalladas en la sección 8 del documento del proyecto.

## Resumen

| Principio | Nombre original (inglés) | Idea central | Deficiencias que lo demuestran |
| --- | --- | --- | --- |
| Segregación de roles | Separation of privilege | Ninguna cuenta concentra funciones que deberían controlarse entre sí | D18, D27 |
| Mínimo privilegio | Least privilege | Cada cuenta tiene solo los permisos que su función necesita | D13, D15, D27, D9 |
| Menos asombro | Psychological acceptability | El sistema se comporta como el usuario espera y no promete lo que no hace | D17, D31, D24, D20 |
| Mecanismo menos común | Least common mechanism | No se comparten cuentas, credenciales ni mecanismos entre usuarios | D3, D4, D26 |
| Seguridad por defecto | Fail-safe defaults | Si nadie configura nada, el resultado es seguro; lo inseguro hay que pedirlo | D1, D5, D6, D16, D26 |
| Mediación completa | Complete mediation | Toda petición se verifica, siempre, sin excepciones ni atajos | D16, D27, D30, D21 |
| Economía del mecanismo | Economy of mechanism | Un mecanismo de seguridad simple y único, en lugar de varios parecidos | D16, D30, D24, D26 |

Una misma corrección puede sostener más de un principio; en ese caso se cita en todos los que refuerza.

---

## 1. Segregación de roles (Separation of privilege)

**Qué dice el principio.** Las funciones que deben controlarse entre sí no se asignan a la misma persona. Si quien administra las cuentas también opera el negocio, puede darse permisos a sí mismo, actuar y borrar su rastro sin que nadie lo note.

**Cómo estaba LabLend.** Un mismo administrador gestionaba el inventario, los préstamos y las cuentas de usuario (D18), y el superusuario de Django concentraba todo (D27).

**Qué hicimos.**

- **Dos áreas separadas.** Los permisos se agrupan en un área de seguridad (cuentas, roles, enlaces, bitácoras) y un área de laboratorio (inventario y préstamos). Un rol no puede mezclar permisos de las dos áreas, y una cuenta no puede tener roles de las dos.
- **Roles de seguridad solo al crear la cuenta.** El rol de administrador de seguridad no se puede asignar ni quitar a una cuenta existente (la API responde 400). Así nadie convierte una cuenta de laboratorio en una de seguridad, ni al revés.
- **Los administradores de seguridad no se controlan entre sí.** Uno no puede modificar ni desactivar la cuenta de otro; cada uno cambia solo sus propios datos desde su perfil.
- **La bitácora la lee quien no opera.** El administrador de seguridad consulta la bitácora, pero no puede mover el inventario; el administrador de laboratorio mueve el inventario, pero no puede ver ni tocar la bitácora. Nadie puede encubrir sus propias acciones.

**Dónde.**

- Regla de áreas: [core/models.py:74](../backend/app/core/models.py#L74) (`roles_area`).
- Validación de los roles de una cuenta: [user/serializers.py:211](../backend/app/user/serializers.py#L211) (`validate_roles`).
- 400 al asignar o quitar un rol de seguridad a una cuenta existente: [user/serializers.py:34](../backend/app/user/serializers.py#L34) (`SecurityRoleSegregation`).
- Catálogo de permisos por área: [core/rbac.py:26](../backend/app/core/rbac.py#L26).
- En la aplicación, al marcar un permiso de un área se deshabilitan los de la otra: [role_edit_screen.dart](../frontend/lib/screens/role_edit_screen.dart).

**Prueba.** [test_roles.py](../backend/app/user/tests/test_roles.py).

---

## 2. Mínimo privilegio (Least privilege)

**Qué dice el principio.** Cada cuenta, proceso o componente recibe solo los permisos que necesita para su función, y nada más. Si una cuenta se ve comprometida, el daño se limita a lo que esa cuenta podía hacer.

**Cómo estaba LabLend.** El administrador de laboratorio podía editar cualquier cuenta y cambiarle la contraseña, incluida la del superadministrador (D13). El superusuario pasaba todas las comprobaciones (D27). Había solo dos roles fijos, así que no se podían dar permisos más acotados (D15).

**Qué hicimos.**

- **Permisos por función.** El catálogo tiene 11 permisos, uno por función (por ejemplo, `ver_usuarios` separado de `modificar_usuarios`, y `registrar_prestamos` separado de `ver_todos_prestamos`). Un rol recibe solo los que necesita.
- **Los permisos vienen solo de los roles.** No se asignan permisos sueltos a un usuario, y una cuenta sin roles no tiene ningún permiso.
- **Sin superusuario.** Se eliminaron los campos `is_superuser` e `is_staff` y el comando `createsuperuser` está deshabilitado. Ninguna cuenta queda por encima del control de acceso.
- **El administrador de laboratorio perdió la gestión de cuentas**, que no necesita para su función: recibe 403 en `/user/manage/`.
- **El asistente ve solo sus préstamos.** Ver los préstamos de todos exige `ver_todos_prestamos`, que solo tiene el administrador de laboratorio.
- **Ningún administrador conoce contraseñas ajenas.** No las escribe ni las ve: genera enlaces para que cada persona elija la suya (D24, D26).
- **Se quitó el panel `/admin/`** (D9), que daba acceso a todos los datos fuera de los permisos de la aplicación.

**Dónde.**

- Catálogo de 11 permisos y roles por defecto: [core/rbac.py:26](../backend/app/core/rbac.py#L26) y [core/rbac.py:58](../backend/app/core/rbac.py#L58).
- Gestión de cuentas protegida por permisos de seguridad: [user/views.py:308](../backend/app/user/views.py#L308) (`ManageUserView`).
- `createsuperuser` deshabilitado: [createsuperuser.py](../backend/app/core/management/commands/createsuperuser.py).
- El administrador no escribe contraseñas: [user/serializers.py:192](../backend/app/user/serializers.py#L192).
- Sin `/admin/`: [app/urls.py:26](../backend/app/app/urls.py#L26).

**Prueba.** [test_rbac.py](../backend/app/user/tests/test_rbac.py) comprueba que cada rol por defecto tiene exactamente los permisos de la matriz de accesos.

---

## 3. Menos asombro (Psychological acceptability)

**Qué dice el principio.** Los mecanismos de seguridad deben comportarse como el usuario espera, y la interfaz no debe prometer lo que el sistema no hace. Un sistema que sorprende lleva al usuario a equivocarse o a esquivar la seguridad.

**Cómo estaba LabLend.** El menú mostraba opciones que el servidor después rechazaba (D17). La pantalla de login tenía un botón de Google que no autenticaba (D31). El botón "Recuperar contraseña" no hacía nada (D24). Una contraseña rechazada no explicaba por qué (D20).

**Qué hicimos.**

- **El menú refleja los permisos reales.** El inicio de sesión devuelve los permisos de la cuenta, y la aplicación muestra cada opción y cada botón solo si la cuenta puede usarlo. Nadie ve una acción que el servidor va a rechazar.
- **Sin el botón de Google**, que sugería un segundo método de ingreso inexistente y acostumbraba a escribir credenciales en una página externa.
- **"Recuperar contraseña" corresponde a un procedimiento real:** explica que hay que pedir un enlace al administrador de seguridad, y ese enlace funciona.
- **Mensajes claros.** Una contraseña rechazada responde con la lista de requisitos que no cumple. Una contraseña vencida muestra una pantalla que explica qué hacer.
- **La pantalla de roles aplica las mismas reglas que el servidor:** deshabilita lo que el servidor rechazaría y muestra el rol protegido como de solo lectura.

Este principio tiene un límite deliberado: el login responde lo mismo si el código no existe, si la contraseña es incorrecta o si la cuenta está bloqueada (D12). Un mensaje más específico sería más cómodo, pero revelaría qué códigos existen. Para no dejar al usuario sin respuesta, la pantalla "Recuperar contraseña" explica qué hacer si la cuenta está bloqueada.

**Dónde.**

- Permisos en la aplicación: [User.dart:48](../frontend/lib/models/User.dart#L48) (`can`) y [app_nav.dart:27](../frontend/lib/widgets/app_nav.dart#L27) (visibilidad de cada opción del menú).
- Login sin botón de Google: [LoginPage.dart](../frontend/lib/screens/LoginPage.dart).
- Recuperación de contraseña: [PasswordReset.dart](../frontend/lib/screens/PasswordReset.dart) y [PasswordLinkPage.dart](../frontend/lib/screens/PasswordLinkPage.dart).
- Contraseña vencida: [ChangePasswordPage.dart](../frontend/lib/screens/ChangePasswordPage.dart).
- Mensajes de la política: [user/serializers.py:110](../backend/app/user/serializers.py#L110) (`validate_password`).

---

## 4. Mecanismo menos común (Least common mechanism)

**Qué dice el principio.** Se minimizan los mecanismos compartidos entre usuarios: cuentas, credenciales o recursos comunes. Todo lo compartido es un canal por el que un usuario puede afectar a otro, y hace imposible saber quién hizo qué.

**Cómo estaba LabLend.** Las migraciones creaban un superusuario con correo y contraseña fijos escritos en el código (D3), y la aplicación Flutter iniciaba sesión sola como superadministrador con esa contraseña, así que todos los usuarios compartían la misma cuenta (D4). El administrador escribía las contraseñas de los demás, así que dos personas conocían cada una (D26).

**Qué hicimos.**

- **Cada persona entra con su propia cuenta.** Se eliminó el inicio automático de la aplicación y la creación automática del superusuario.
- **Cada contraseña la conoce solo su dueño.** Las cuentas se crean sin contraseña y la persona la elige con un enlace de activación. El administrador nunca la ve.
- **La cuenta inicial tiene una contraseña única.** `create_initial_admin` genera una contraseña al azar en cada instalación, en lugar de una fija en el código.
- **Credenciales de desarrollo fuera del código.** Las vistas previas de la aplicación reciben una cuenta con `--dart-define`.
- **Cada acción queda a nombre de una persona.** Como nadie comparte cuenta, la bitácora de seguridad identifica quién hizo cada cosa (D28).

**Dónde.**

- Cuenta inicial con contraseña al azar: [create_initial_admin.py:45](../backend/app/core/management/commands/create_initial_admin.py#L45).
- Credenciales de las vistas previas: [preview_credentials.dart:4](../frontend/lib/screens/previews/preview_credentials.dart#L4).
- Cuentas nuevas sin contraseña: [user/views.py:145](../backend/app/user/views.py#L145) (`CreateUserView`) y [user/serializers.py:192](../backend/app/user/serializers.py#L192).

**Prueba.** [test_commands.py](../backend/app/core/tests/test_commands.py) (`test_migrations_create_no_users`, `test_passwords_are_unique`).

---

## 5. Seguridad por defecto (Fail-safe defaults)

**Qué dice el principio.** El acceso se niega salvo que se conceda explícitamente, y la configuración que queda si nadie hace nada es la segura. Un olvido o un error de tipeo debe dejar el sistema cerrado, no abierto.

**Cómo estaba LabLend.** `DEBUG` estaba activo (D5), la clave secreta tenía un valor escrito en el código (D1), CORS aceptaba cualquier origen (D6) y una vista nueva quedaba abierta si nadie recordaba agregarle un permiso (D16).

**Qué hicimos.**

- **`DEBUG` apagado salvo pedido explícito.** Solo se activa si `DJANGO_DEBUG` vale `true`, `1` o `yes`; cualquier otro valor, un error de tipeo o la falta de la variable lo dejan apagado.
- **Sin valores por omisión para lo sensible.** El servidor no arranca sin `DJANGO_SECRET_KEY` y, sin `DEBUG`, tampoco sin los dominios permitidos, los orígenes de CORS ni la dirección de la aplicación.
- **Una vista sin permiso declarado no se puede usar.** El permiso predeterminado de toda la API exige sesión y un permiso; si una vista no lo declara, falla en lugar de quedar abierta.
- **Una cuenta nueva no puede iniciar sesión** hasta que su dueño elige la contraseña con el enlace de activación (D26), y una cuenta sin roles no tiene permisos.
- **Cookies protegidas por defecto** (`HttpOnly`, `Secure`, `SameSite=Lax`, D7) y HTTPS con HSTS en el entorno publicado (D8).
- **Solo Argon2id** como algoritmo de contraseñas (D25), sin algoritmos más débiles aceptados por compatibilidad.

**Dónde.**

- Clave secreta obligatoria: [settings.py:27](../backend/app/app/settings.py#L27).
- `DEBUG`: [settings.py:41](../backend/app/app/settings.py#L41); dominios permitidos obligatorios: [settings.py:44](../backend/app/app/settings.py#L44).
- CORS obligatorio: [settings.py:281](../backend/app/app/settings.py#L281).
- Permiso predeterminado de la API: [settings.py:221](../backend/app/app/settings.py#L221); error si una vista no declara su permiso: [core/permissions.py:30](../backend/app/core/permissions.py#L30).
- Cookies: [settings.py:346](../backend/app/app/settings.py#L346); HTTPS y HSTS: [settings.py:363](../backend/app/app/settings.py#L363).
- Algoritmo de contraseñas: [settings.py:129](../backend/app/app/settings.py#L129).

**Prueba.** [test_settings.py](../backend/app/core/tests/test_settings.py) (`test_debug_off_by_default`, `test_missing_allowed_hosts_error`, `test_missing_cors_origins_error`) y [test_rbac.py](../backend/app/user/tests/test_rbac.py).

---

## 6. Mediación completa (Complete mediation)

**Qué dice el principio.** Toda petición de acceso se verifica, siempre, en el servidor. No hay cuentas con excepciones, ni caminos alternativos que se salten la verificación, ni decisiones que se toman una vez y se recuerdan para siempre.

**Cómo estaba LabLend.** Cada vista verificaba el rol por su cuenta y una vista podía quedar sin verificar (D16). El superusuario tenía excepciones explícitas en el código (D27). La API aceptaba HTTP Basic en cualquier endpoint, y esa verificación ocurría antes del límite de intentos del login (D30).

**Qué hicimos.**

- **Una verificación en cada petición.** `RolePermission` es la clase de permiso predeterminada de todas las vistas: exige una sesión abierta y el permiso que la vista declara.
- **Sin excepciones.** Se eliminó el superusuario y sus excepciones; todas las cuentas pasan por la misma verificación.
- **Sin caminos alternativos.** Se eliminó HTTP Basic: la única forma de autenticarse es la sesión de `/user/token/`, que pasa por el límite de intentos y el bloqueo.
- **Los permisos se leen en cada petición.** Un cambio en los permisos de un rol rige desde la siguiente petición, sin esperar a que el usuario vuelva a iniciar sesión.
- **La contraseña vencida se verifica en cada petición** con un middleware, no en cada vista, así que una aplicación modificada no puede esquivar el cambio llamando a otro endpoint (D21).
- **El servidor decide, la aplicación solo muestra.** La aplicación oculta lo que la cuenta no puede usar (D17), pero el servidor verifica igual cada petición.

**Dónde.**

- `RolePermission`: [core/permissions.py:49](../backend/app/core/permissions.py#L49), configurada como predeterminada en [settings.py:221](../backend/app/app/settings.py#L221).
- Solo autenticación por sesión: [settings.py:215](../backend/app/app/settings.py#L215).
- Contraseña vencida en cada petición: [core/middleware.py:35](../backend/app/core/middleware.py#L35) (`PasswordExpiredMiddleware`).

**Prueba.** [test_rbac.py](../backend/app/user/tests/test_rbac.py) recorre todas las rutas de la API y comprueba que cada una declara un permiso o es pública; [test_authentication.py](../backend/app/user/tests/test_authentication.py) (`test_basic_auth_rejected`); [test_password_expiry.py](../backend/app/user/tests/test_password_expiry.py).

---

## 7. Economía del mecanismo (Economy of mechanism)

**Qué dice el principio.** El diseño de seguridad debe ser lo más simple y pequeño posible. Cuanto menos código de seguridad haya, y cuantos menos mecanismos parecidos convivan, menos lugares hay donde equivocarse y más fácil es revisarlo.

**Cómo estaba LabLend.** Había varias clases de permiso que comparaban nombres de rol (`IsLabAdmin` y similares), permisos declarados en el modelo que nadie usaba (D16), y dos formas de autenticarse, sesión y HTTP Basic (D30).

**Qué hicimos.**

- **Una sola clase de permiso** (`RolePermission`) en lugar de varias; se eliminaron `IsLabAdmin`, `IsSecurityAdmin`, `IsLabStaff` y las comparaciones de nombres de rol.
- **Una sola forma de autenticarse:** la sesión de `/user/token/`.
- **Un solo mecanismo de enlaces.** La activación de cuentas nuevas (D26) y el restablecimiento de contraseñas (D24) usan el mismo modelo y el mismo código: se guarda solo el hash, vence a las 24 horas y sirve una vez.
- **Un solo lugar para elegir contraseña.** El método `set_password` del modelo de usuario reinicia el plazo de vencimiento y desbloquea la cuenta, así que ningún camino (cambio propio, enlace, comando del servidor) puede olvidarse de hacerlo.
- **Una sola política de contraseñas**, validada con los mismos validadores en toda creación y cambio (D20).

**Dónde.**

- Clase única de permiso: [core/permissions.py:49](../backend/app/core/permissions.py#L49).
- Autenticación única: [settings.py:215](../backend/app/app/settings.py#L215).
- Mecanismo común de enlaces: [core/models.py:396](../backend/app/core/models.py#L396) (`PasswordLink`) y [core/passwords.py:71](../backend/app/core/passwords.py#L71) (`create_password_link`).
- Punto único al elegir contraseña: [core/models.py:250](../backend/app/core/models.py#L250) (`set_password`).
- Política única: [settings.py:137](../backend/app/app/settings.py#L137) (`AUTH_PASSWORD_VALIDATORS`).

**Prueba.** [test_rbac.py](../backend/app/user/tests/test_rbac.py), [test_reset_link.py](../backend/app/user/tests/test_reset_link.py), [test_activation_link.py](../backend/app/user/tests/test_activation_link.py).
