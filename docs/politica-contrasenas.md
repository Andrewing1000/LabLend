# Política de contraseñas de LabLend

Este documento describe las reglas que debe cumplir toda contraseña del sistema, dónde se aplican y cómo se protegen. La política está configurada en `AUTH_PASSWORD_VALIDATORS` (`backend/app/app/settings.py`) y se valida en el servidor: la aplicación Flutter no puede saltársela.

## 1. Reglas

Una contraseña es válida solo si cumple **todas** estas reglas:

| Regla | Requisito | Mensaje si no se cumple |
| --- | --- | --- |
| Letras | Al menos 12 letras | La contraseña debe tener al menos 12 letras. |
| Mayúsculas | Al menos 1 letra mayúscula | La contraseña debe tener al menos 1 mayúscula. |
| Minúsculas | Al menos 1 letra minúscula | La contraseña debe tener al menos 1 minúscula. |
| Dígitos | Al menos 1 dígito | La contraseña debe tener al menos 1 dígito. |
| Caracteres especiales | Al menos 1 de estos: `~ ! @ # $ % ^ & * ( ) _ + { } " : ; ' [ ]` | La contraseña debe tener al menos 1 caracter especial. |
| No es común | No puede estar en la lista de unas 20 000 contraseñas comunes de Django | Esta contraseña es demasiado común. |
| No es solo numérica | No puede tener solo dígitos | Esta contraseña es completamente numérica. |
| No se parece a los datos del usuario | No puede ser demasiado parecida al código de usuario ni al correo | La contraseña es demasiado similar a la de email. |
| Longitud | Al menos 12 caracteres | Asegúrese de que este campo tenga al menos 12 caracteres. |
| Historial | No puede ser igual a la contraseña actual ni a las 4 anteriores de la cuenta, es decir, a ninguna de las últimas 5. Una contraseña más antigua sí se puede volver a usar | La contraseña no puede ser igual a la actual ni a las 4 anteriores. |

**Longitud mínima real: 14 caracteres.** Las 12 letras, más un dígito y un caracter especial, suman al menos 14. La regla de longitud (12 caracteres) y el mínimo de 8 caracteres de Django nunca son las que deciden.

**Ejemplo válido:** `Laboratorio#2026Ucb` (14 letras, mayúsculas, minúsculas, un dígito y `#`).

| Ejemplo inválido | Regla que incumple |
| --- | --- |
| `laboratorio#2026ucb` | No tiene mayúsculas |
| `Laboratorio2026Ucb` | No tiene caracter especial |
| `Laboratorio-2026-Ucb` | `-` no cuenta como caracter especial |
| `Laborator#2026Uc` | Tiene 11 letras |
| `Password1234` | Es común, tiene menos de 12 letras y no tiene caracter especial |

> **Limitación conocida:** solo cuentan como especiales los símbolos de la lista. Otros comunes, como `-`, `.`, `?`, `/`, `=` o el espacio, no cuentan, aunque la contraseña los tenga. Ampliar la lista está previsto en la gestión de contraseñas (módulo 5).

## 2. Dónde se aplica

| Situación | Endpoint o comando | Resultado si la contraseña no cumple |
| --- | --- | --- |
| Activar una cuenta nueva con su enlace de activación (D26) | `/user/password-link/` | 400 con las reglas incumplidas; el enlace sigue sirviendo hasta que se use o venza |
| Cambiar la contraseña propia, con el botón de llave de la barra superior | `/user/me/`, con la contraseña actual en `current_password` (D14) | 400 con las reglas incumplidas; se mantiene la contraseña anterior. Si falta la contraseña actual o es incorrecta, 400 en `current_password`, antes de revisar la política |
| Renovar una contraseña vencida (D21) | `/user/me/`, igual que el cambio propio: pide la actual y una nueva | Igual que el cambio propio; mientras no la cambie, el servidor rechaza cualquier otra acción |
| Elegir una contraseña nueva con un enlace de restablecimiento (D24) | `/user/password-link/` | 400 con las reglas incumplidas; el enlace sigue sirviendo hasta que se use o venza |
| Crear la cuenta inicial | `python manage.py create_initial_admin` | La contraseña la genera el sistema al azar (24 caracteres) y siempre cumple la política |
| Recuperar la contraseña del administrador desde el servidor | `python manage.py changepassword` | El comando rechaza la contraseña y la vuelve a pedir |

El administrador de seguridad no escribe la contraseña de ninguna cuenta: al crear una cuenta (`/user/create/`, `/user/create/admin/`) y al editarla (`/user/manage/`) el servidor responde 400 si la petición trae una contraseña. Una cuenta nueva recibe un enlace de activación y una existente, uno de restablecimiento (sección 5).

El historial se aplica en todos los cambios de esta tabla, también con un enlace. Un camino nuevo para elegir contraseñas debe validarla con la cuenta (`validate_password(contraseña, user=cuenta)`) para que el historial lo cubra.

La respuesta 400 indica las reglas incumplidas en el campo `password`. Si la contraseña tiene menos de 12 caracteres, solo se informa la longitud. Con 12 o más, se informan todas las demás reglas incumplidas a la vez, para que el usuario pueda corregirlas en un solo intento.

## 3. Almacenamiento

Las contraseñas nunca se guardan en texto plano. Django guarda solo su hash con **Argon2id** (D25), con una sal aleatoria distinta para cada contraseña. La configuración está en `PASSWORD_HASHERS` (`backend/app/app/settings.py`).

| Parámetro | Valor | Motivo |
| --- | --- | --- |
| Algoritmo | Argon2id | Primera opción de OWASP (Password Storage Cheat Sheet) y algoritmo recomendado por Django; ganador de la Password Hashing Competition, estandarizado en RFC 9106 |
| Memoria | 100 MiB por hash | Cada intento ocupa esa memoria, lo que encarece los ataques con GPU o hardware dedicado (OWASP pide al menos 19 MiB) |
| Pasadas | 2 | Valor de Django, igual al de OWASP |
| Paralelismo | 8 | Valor de Django |

Calcular un hash tarda unos 100 ms, lo que no se nota al iniciar sesión pero limita los intentos de quien robe la base de datos.

**Historial (D22):** para comparar una contraseña nueva con las anteriores, el historial guarda un hash de cada una de las últimas 5 contraseñas de la cuenta, incluida la actual; las más antiguas se borran. Usa **PBKDF2-SHA256 con 1 000 000 de iteraciones** (el valor de Django, por encima de las 600 000 que pide OWASP) y una sal aleatoria por usuario, definido en `DPV_DEFAULT_HISTORY_HASHER` (`backend/app/core/passwords.py`). No usa Argon2id porque el paquete del historial compara hashes con un número de iteraciones guardado, que Argon2 no tiene. Las iteraciones están fijas en el código, para que una actualización de Django no las cambie y deje de reconocer las contraseñas anteriores. Calcular cada hash tarda unos 0,4 segundos, así que cambiar una contraseña tarda cerca de un segundo.

**Único algoritmo aceptado:** antes de D25 se usaba PBKDF2-SHA256, el algoritmo por omisión de Django. No se mantiene para verificar hashes anteriores, porque el sistema entra en producción con la base de datos vacía. Un hash guardado con otro algoritmo no se acepta, aunque la contraseña sea correcta.

Nadie puede ver la contraseña de una cuenta, tampoco los administradores. Por eso la contraseña de la cuenta inicial se muestra una sola vez y debe guardarse en el gestor de contraseñas.

## 4. Protección del inicio de sesión

| Medida | Estado |
| --- | --- |
| Límite de 3 intentos de inicio de sesión por minuto por código de usuario, exista o no (respuesta 429) | Implementado |
| El inicio de sesión solo se acepta en `/user/token/`, que aplica el límite; la API rechaza credenciales enviadas por HTTP Basic en otros endpoints (D30) | Implementado |
| La sesión expira a los 15 minutos | Implementado |
| Mensaje genérico que no revela si la cuenta existe (D12) | Implementado |
| La cuenta se bloquea al tercer inicio de sesión fallido seguido; un inicio exitoso reinicia el conteo. Bloqueada, no entra ni con la contraseña correcta y recibe la misma respuesta genérica, que no revela el bloqueo. Se desbloquea al elegir una contraseña nueva con un enlace de restablecimiento (sección 5) o, si es de administrador de seguridad, en el servidor: con `changepassword` si también olvidó la contraseña, o con `unlock_account` si la recuerda y solo la escribió mal (D23) | Implementado |
| La contraseña vence a los 90 días de elegida (valor por omisión, configurable, ver sección 6), también si se eligió con un enlace. Con la contraseña vencida se puede iniciar sesión, pero el servidor responde 403 (`password_expired`) a todo salvo el cambio de contraseña en `/user/me/`, el cierre de sesión y la verificación de estado, hasta que el usuario la cambie. La aplicación muestra "Su contraseña venció" y no deja hacer otra cosa (D21) | Implementado |
| Cambiar la contraseña propia exige la contraseña actual, con un límite de 3 intentos por minuto por usuario (respuesta 429); un intento con la contraseña actual incorrecta queda en la bitácora de seguridad. El correo de una cuenta no se puede cambiar. Así una sesión robada no basta para tomar la cuenta, ni para adivinar la contraseña fuera del límite del login (D14) | Implementado |

## 5. Cuentas nuevas y contraseñas olvidadas: enlaces de activación y de restablecimiento (D26, D24)

Ninguna contraseña viaja por correo ni por otro medio, y el administrador nunca la conoce. La persona elige su contraseña con un enlace que genera el administrador de seguridad y que el sistema envía a su correo (D32):

- **Cuenta nueva (D26):** al crear la cuenta, el sistema genera automáticamente un **enlace de activación**. La cuenta queda sin contraseña, "pendiente de activación", y no puede iniciar sesión hasta que su dueño elija la contraseña con el enlace. Si el enlace vence antes, el administrador abre la cuenta y pulsa **Generar enlace de activación** para obtener otro.
- **Contraseña olvidada o cuenta bloqueada (D24, D23):** la persona se lo pide al administrador de seguridad, que abre la cuenta y pulsa **Generar enlace de restablecimiento** (`/user/manage/reset-link/`). En ese momento la contraseña actual deja de funcionar y se cierran las sesiones abiertas de la cuenta, por si estaba comprometida.

El mismo botón genera uno u otro según el estado de la cuenta. Los dos enlaces funcionan igual:

1. Generar un enlace anula el anterior que no se haya usado.
2. El sistema envía el enlace **al correo de la cuenta**, que es el único que lo recibe: el administrador solo ve a qué correo se envió y si el envío funcionó. El correo lleva el enlace, el código de usuario y el vencimiento, nunca una contraseña. El servidor guarda solo un hash SHA-256 del enlace, así que quien lea la base de datos no puede usar los enlaces pendientes. Si el envío falla, la aplicación lo avisa y el administrador genera otro enlace.
3. La persona abre el enlace en el navegador. La aplicación web muestra "Activar su cuenta" o "Elegir una contraseña nueva", con su código de usuario, y le pide la contraseña dos veces (`/user/password-link/check/` y `/user/password-link/`). La contraseña debe cumplir la política, historial incluido.
4. El enlace deja de funcionar al usarse, a las 24 horas o si la cuenta se desactiva. En esos casos la página dice "El enlace no es válido o venció. Pida uno nuevo al administrador de seguridad.", sin distinguir el motivo.

No se generan enlaces para cuentas de administrador de seguridad (D27) ni para cuentas desactivadas. Un administrador de seguridad que olvidó su contraseña la recupera en el servidor con `python manage.py changepassword` (ver README), que desbloquea la cuenta de paso. Si no la olvidó y solo quedó bloqueado por escribirla mal tres veces, `python manage.py unlock_account <código de usuario o correo>` desbloquea la cuenta sin tocar la contraseña, así que los 90 días de vigencia siguen contando desde la fecha original. Las dos cosas quedan en la bitácora.

La cuenta inicial es la excepción: se crea antes de que exista la aplicación, así que `create_initial_admin` genera su contraseña al azar y la muestra una sola vez, para guardarla en un gestor de contraseñas (por ejemplo Bitwarden o KeePassXC).

La cuenta guarda cuándo eligió su contraseña (`password_changed_at`): vacío significa "pendiente de activación", y de esa fecha se contarán los 90 días del vencimiento (D21).

La creación de la cuenta, cada enlace generado, la activación y la contraseña restablecida quedan en la bitácora de seguridad, sin el enlace. El enlace usa la dirección de la aplicación web definida en `FRONTEND_URL` (ver README). El botón "Recuperar contraseña" de la pantalla de inicio de sesión explica que se debe pedir el enlace al administrador de seguridad.

## 6. Parámetros configurables (D33)

Los números de esta política son los valores por omisión. El administrador de seguridad los cambia desde la pantalla **Parámetros** de la aplicación (permiso `configurar_parametros`), sin modificar el código ni reiniciar el servidor. Cada parámetro tiene un rango: el mínimo impide configurar una política más débil que la de este documento, y el máximo impide valores absurdos.

| Parámetro | Por omisión | Rango |
| --- | --- | --- |
| Vigencia de la contraseña | 90 días | 30 a 365 |
| Aviso antes del vencimiento | 7 días | 1 a 30, siempre menos que la vigencia |
| Contraseñas que no se pueden repetir (la actual incluida) | 5 | 5 a 24 |
| Mínimo de letras | 12 | 12 a 64, nunca menos que minúsculas más mayúsculas |
| Mínimo de minúsculas, de mayúsculas, de dígitos y de caracteres especiales | 1 de cada uno | 1 a 10 |
| Vigencia de los enlaces de activación y de restablecimiento | 24 horas | 1 a 72 |
| Intentos fallidos antes del bloqueo | 3 | 1 a 10 |
| Intentos de inicio de sesión por minuto | 3 | 1 a 10 |
| Intentos con la contraseña actual por minuto | 3 | 1 a 10 |
| Duración de la sesión | 15 minutos | 5 a 120 |

Cómo se aplica cada cambio:

- Rige de inmediato: el servidor lee los parámetros cada vez que valida una contraseña, cuenta un intento o abre una sesión.
- Las reglas de complejidad y el historial se exigen desde la próxima contraseña que se elija; las contraseñas actuales no se invalidan.
- La vigencia se recalcula para todas las contraseñas desde la fecha en que se eligieron: acortarla puede dejar vencidas algunas al instante.
- Los enlaces y las sesiones que ya existen conservan la duración con la que se crearon.
- Si se sube el historial, cuenta desde entonces, porque el sistema solo guardaba las contraseñas que exigía el valor anterior.
- La aplicación muestra en sus textos y reglas los valores vigentes, que pide al servidor (`/user/password-policy/`).
- Cada cambio queda en la bitácora de seguridad con los valores anteriores y los nuevos.

Quedan fijos, a propósito: el algoritmo Argon2id y sus parámetros, las iteraciones del hash del historial y la lista de caracteres especiales.

## 7. Pendiente

- Ampliar la lista de caracteres especiales.

## 8. Verificación

Las pruebas de `backend/app/user/tests/test_password_policy.py` comprueban cada regla por separado: cada contraseña de prueba incumple una sola regla y debe rechazarse solo por ella. También comprueban el límite de 11 y 12 letras, los símbolos que no cuentan como especiales y la creación de cuentas con contraseñas débiles. Si una regla se quitara de la configuración, su prueba fallaría.

Las pruebas de `backend/app/user/tests/test_password_hashing.py` comprueban que una contraseña nueva se guarda con Argon2id y que no se acepta un hash de otro algoritmo (PBKDF2), aunque la contraseña sea correcta.

Las pruebas de `backend/app/user/tests/test_password_history.py` comprueban que se rechazan la contraseña actual y cada una de las 4 anteriores, que la sexta más reciente se acepta de nuevo, que el historial se aplica al cambio propio, al restablecimiento con un enlace y al comando `changepassword`, y que guarda como máximo 5 hashes por cuenta, nunca la contraseña.

Las pruebas de `backend/app/user/tests/test_current_password.py` comprueban que la contraseña propia no cambia sin la contraseña actual o con una incorrecta, que el intento incorrecto queda registrado, que la contraseña actual se verifica antes que la política, que el nombre se cambia sin ella, que el cuarto intento en un minuto recibe 429 y que ni el usuario ni el administrador de seguridad pueden cambiar el correo.

Las pruebas de `backend/app/user/tests/test_reset_link.py` comprueban que solo el administrador de seguridad genera enlaces, que no se generan para administradores de seguridad ni cuentas desactivadas, que al generarlo la contraseña anterior deja de funcionar y se cierran las sesiones, que el enlace llega solo al correo de la cuenta y no a la respuesta, que el correo no lleva ninguna contraseña, que un fallo del servidor de correo se avisa y queda en la bitácora, que la base de datos y la bitácora no guardan el enlace, que un enlace nuevo anula el anterior, y que el enlace muestra el código de usuario, exige la política, sirve una sola vez y deja de funcionar al vencer o si la cuenta se desactiva. `test_password_policy.py` comprueba que `/user/manage/` rechaza cualquier contraseña.

Las pruebas de `backend/app/user/tests/test_activation_link.py` comprueban que una cuenta nueva nace sin contraseña y no puede iniciar sesión, que el enlace de activación se envía al correo de la cuenta y no viene en la respuesta de creación (sin caché), que la base de datos guarda solo su hash, que la creación y el enlace quedan en la bitácora, que con el enlace la persona elige su contraseña e inicia sesión, que si el enlace vence el administrador genera otro de activación, y que una cuenta ya activada recibe uno de restablecimiento. `test_password_policy.py` comprueba que la creación rechaza cualquier contraseña.

Las pruebas de `backend/app/user/tests/test_lockout.py` comprueban que dos fallos no bloquean y el tercero sí, que bloqueada la cuenta rechaza la contraseña correcta con la misma respuesta que un código inexistente, que un inicio exitoso reinicia el conteo, que el bloqueo queda una sola vez en la bitácora, que un enlace de restablecimiento la desbloquea, que `changepassword` desbloquea a un administrador de seguridad y que el administrador ve el bloqueo.

Las pruebas de `backend/app/user/tests/test_password_expiry.py` comprueban que la contraseña vence después de 90 días y no antes, que una cuenta pendiente de activación no vence, que con la contraseña vencida el inicio de sesión lo informa y queda en la bitácora, que el servidor rechaza las demás peticiones pero permite ver el perfil, verificar la conexión y cerrar la sesión, que el perfil solo acepta el cambio de contraseña, que el cambio pide la actual y respeta el historial, que después del cambio la misma sesión vuelve a usar la API, y que una contraseña elegida con un enlace reinicia los 90 días.

Las pruebas de `backend/app/user/tests/test_security_parameters.py` comprueban que los parámetros empiezan con los valores de esta política, que solo el administrador de seguridad los ve y los cambia, que cada cambio queda en la bitácora con los valores anteriores y los nuevos (y que guardar los mismos valores no deja evento), que se rechazan los valores fuera de rango y los que debilitan la política, que el aviso debe darse antes del vencimiento, que los parámetros no se pueden eliminar, y que la política pública no muestra los límites por minuto y se puede leer con la contraseña vencida. También comprueban que cada parámetro cambia de inmediato lo que hace el sistema: el vencimiento, los mínimos de letras, dígitos y símbolos, el mensaje del historial, los intentos antes del bloqueo, el límite por minuto, la duración de la sesión y la de los enlaces.
