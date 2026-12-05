# Guion del video de la evaluación final — LabLend

**Duración máxima: 15 minutos.** Es un límite, no una meta: un video de 13
minutos bien dicho puntúa mejor que uno de 15 apurado.

## Reglas del enunciado que cuestan puntos si se olvidan

- **Todos los integrantes exponen.** Si alguien no habla, su nota individual
  (30 de los 100 puntos) no tiene de dónde salir.
- **Cámara activa** durante toda la intervención de cada uno.
- **Nombre y apellido visibles** mientras se graba: ponlo en el nombre de
  pantalla de Meet/Zoom, o en un rótulo pegado en la esquina.
- La rúbrica da **30 puntos a la exposición individual** y los define así:
  *"demuestra en su código y en la funcionalidad las competencias adquiridas"*.
  Por eso cada bloque de abajo tiene **demostración en pantalla + código**.
  Hablar solo de teoría deja esos puntos sin justificar.

## Antes de grabar

1. Abrir sesión en https://lablend.dontrisk.org con `adm.ahinojosa` y dejarla
   lista en una pestaña.
2. **Generar datos para la bitácora de aplicación:** registrar un préstamo,
   devolverlo y crear, editar y eliminar un equipo. Sin esto esa pantalla sale
   vacía en el video.
3. Dejar abiertos en el editor: `backend/app/core/models.py`,
   `backend/app/core/passwords.py`, `backend/app/user/views.py`,
   `hosting/nginx.conf`.
4. Abrir `docs/evidencia/zap/zap-antes.html` y `zap-despues.html` en dos
   pestañas.
5. Tener a mano una cuenta de prueba que se pueda bloquear sin consecuencias.
6. Ensayar una vez con cronómetro.

---

## 0:00 – 0:45 · Apertura (todos en cámara)

**Qué decir (uno habla, los demás visibles):**

> Buenas tardes. Somos el grupo [NOMBRE], de SIS 321 Seguridad de Sistemas.
> Nuestro proyecto es **LabLend**, un sistema de inventario y préstamo de
> equipos de laboratorio, al que le hicimos una reingeniería de seguridad.
> Partimos de un sistema que tenía **36 deficiencias** y hoy está publicado en
> lablend.dontrisk.org con todas corregidas. Cada uno va a mostrar la parte que
> le tocó, en la aplicación y en el código.

Luego cada integrante dice su **nombre y apellido** y qué parte expone. Esto es
lo que amarra la nota individual al rostro correcto.

---

## 0:45 – 5:15 · [INTEGRANTE 1] · Usuarios, roles y matriz de accesos

### En pantalla (demostración, ~2:00)

1. **Pantalla Usuarios.** Crear una cuenta. Señalar que el código de usuario se
   genera solo con formato estándar: `usr.` o `adm.` más la inicial y el
   apellido. Nadie lo escribe a mano.
2. **Pantalla Roles.** Crear un rol, marcarle permisos, asignárselo a una
   cuenta, quitárselo, eliminarlo.
3. **Matriz de accesos.** Mostrarla en pantalla.
4. **El golpe:** iniciar sesión con una cuenta sin permisos de usuarios y
   mostrar que **el menú no muestra la opción** y que la API responde **403** si
   se la llama igual.

### En el código (~2:00)

- `backend/app/core/models.py` → el modelo `Role` y `Permission`. **Qué decir:**
  *antes los roles eran nombres fijos escritos en cada vista; hoy son filas en
  la base y los permisos se asignan desde la aplicación, no tocando código.*
- `backend/app/core/models.py` → `generate_username()`. **Qué decir:** *el
  código de usuario es `editable=False` y `unique`; aunque la petición mande un
  username, el servidor lo descarta.*
- La verificación central de permisos en las vistas. **Qué decir:** *una sola
  comprobación para todas las vistas, no una por vista. Eso es economía del
  mecanismo: un solo lugar donde equivocarse.*

### Principio (~0:30)

> Mínimo privilegio y segregación de roles: el administrador de laboratorio
> gestiona equipos y el administrador de seguridad gestiona cuentas. Ninguno
> puede hacer lo del otro, ni siquiera llamando a la API directamente.

---

## 5:15 – 9:45 · [INTEGRANTE 2] · Contraseñas, bloqueo y recuperación

### En pantalla (demostración, ~2:15)

1. **Intentar una contraseña débil** al crear una cuenta: mostrar la lista de
   requisitos incumplidos que devuelve el servidor.
2. **Bloqueo:** fallar tres veces el inicio de sesión con la cuenta de prueba.
   Mostrar que a la tercera queda bloqueada **y que responde igual que con una
   contraseña incorrecta**, sin revelar el bloqueo.
3. **Recuperación por correo (lo nuevo):** desde Usuarios, abrir la cuenta y
   pulsar **Generar enlace de restablecimiento**. Mostrar el correo llegando a
   la bandeja y el enlace abriendo la pantalla para elegir contraseña.
4. **Historial:** intentar repetir una contraseña anterior y mostrar el rechazo.
5. **Parámetros de seguridad:** abrir la pantalla nueva y mostrar que la
   longitud, los intentos antes del bloqueo, la vigencia y la duración de la
   sesión **se cambian desde la aplicación**, sin tocar el código.

### En el código (~1:45)

- `backend/app/core/models.py`, método `set_password`. **Qué decir:** *elegir
  contraseña nueva desbloquea la cuenta y reinicia los 90 días. Está en un solo
  lugar, así que ninguno de los cuatro caminos puede olvidarse de hacerlo.*
- `backend/app/app/settings.py` → `PASSWORD_HASHERS` con Argon2id únicamente.
  **Qué decir:** *100 MiB de memoria por verificación; eso es lo que encarece el
  ataque por fuerza bruta con hardware especializado.*
- `backend/app/core/passwords.py` → `create_password_link()`. **Qué decir:** *al
  generar el enlace la contraseña anterior deja de funcionar y se cierran las
  sesiones, por si la cuenta estaba comprometida. De la base solo se guarda el
  hash SHA-256 del token: ni quien lea la base puede reconstruir el enlace.*

### Principio (~0:30)

> Fallar de forma segura: ante la duda el sistema cierra, no abre. Y el
> administrador **nunca conoce** la contraseña de nadie; solo genera un enlace.

---

## 9:45 – 14:00 · [INTEGRANTE 3] · OWASP, escaneo y bitácoras

### En pantalla (demostración, ~2:15)

1. **`/admin/` responde 404.** Cinco segundos, muy contundente.
2. **Las cabeceras**, en una terminal:
   ```
   curl -sI https://lablend.dontrisk.org/ | grep -iE 'content-security|x-frame|strict-transport'
   ```
   **Qué decir:** *la política de seguridad de contenido solo permite el propio
   origen. La página ya no tiene scripts en línea, y los estilos que inserta
   Flutter solo se aceptan con un nonce, un valor aleatorio distinto en cada
   carga, sin `unsafe-inline`.*
3. **Los dos reportes de ZAP, lado a lado** (`docs/escaneos/zap-antes-web.html`
   y `zap-despues-web.html`). Señalar: *antes, 2 alertas de riesgo medio y 7
   bajas; después, la aplicación web no tiene ninguna alerta de riesgo bajo o
   mayor, solo observaciones informativas.* Si preguntan por la alerta alta de
   inyección SQL del reporte de la API: *es un falso positivo; la provoca el
   límite de 3 intentos por minuto, y repetida a mano siempre responde lo mismo
   (sección 13.2).*
4. **Las dos bitácoras:** la de aplicación con los préstamos y equipos, y la de
   seguridad con el inicio de sesión fallido, el bloqueo y el desbloqueo que se
   acaban de provocar en el bloque anterior.

### En el código (~1:30)

- `hosting/nginx.conf` → el bloque de cabeceras. **Qué decir:** *esto corrige
  las dos vulnerabilidades de riesgo medio que detectó ZAP, y ninguna tiene que
  ver con usuarios, roles ni contraseñas, que es lo que pedía el enunciado.*
- `frontend/web/flutter_bootstrap.js` y el `map` de la CSP en
  `hosting/nginx.conf`. **Qué decir:** *nginx genera un nonce en cada carga, lo
  pone en la CSP y en `index.html`, y este archivo se lo pasa a Flutter, que lo
  pone en sus estilos. Así no hay que recalcular nada cuando se recompila.*
- `backend/app/core/audit.py` → `record_event()`. **Qué decir:** *un solo punto
  de registro para toda la bitácora de seguridad.*

### Honestidad técnica (~0:30) — esto suma, no resta

> La primera versión de nuestra corrección introdujo una alerta media **nueva**:
> `style-src unsafe-inline`, porque Flutter inserta sus propios estilos. En vez
> de aceptarla, la corregimos: nginx genera un nonce por carga y Flutter lo pone
> en sus estilos, así que la política ya no admite estilos en línea arbitrarios.
> El escaneo nos mostró un problema que nosotros mismos habíamos creado, y lo
> usamos para mejorar en lugar de esconderlo.

---

## 14:00 – 15:00 · Cierre (todos en cámara)

> En resumen: partimos de 36 deficiencias, están las 36 corregidas, el sistema
> está publicado y funcionando, y lo verificamos con una herramienta externa
> antes y después. Lo que queda abierto está documentado: la edición del nombre
> propio en el perfil y la alerta de `style-src`. Gracias.

Decir qué quedó pendiente **es una ventaja**: a un evaluador le dice que
sabés dónde están los límites de tu sistema. Ocultarlo solo funciona hasta la
primera pregunta.

---

## Si algo falla en vivo

| Problema | Qué hacer |
| --- | --- |
| La página no carga | Recargar con `Ctrl+Shift+R`. Si sigue, mostrar `curl -sI https://lablend.dontrisk.org/health_check` y seguir con el código |
| El correo no llega | Mostrar la bitácora de seguridad, donde queda registrada la generación del enlace, y seguir |
| Una cuenta quedó bloqueada y la necesitás | `docker compose -p lablend -f backend/docker-compose.yml -f hosting/compose.backend.yml --env-file backend/.env exec app_new python manage.py unlock_account <código o correo>` |
| Se acaba el tiempo | Cortar el bloque de código del integrante 3; las cabeceras y los reportes de ZAP ya se vieron en pantalla |

## Preguntas probables y su respuesta corta

| Pregunta | Respuesta |
| --- | --- |
| ¿Por qué quitaron y volvieron a poner el correo? | Se quitaron las **credenciales escritas en el código** (D2). Hoy el servidor y la contraseña de aplicación vienen del entorno y nunca del repositorio |
| ¿Por qué la cookie CSRF no es HttpOnly? | Porque el JavaScript tiene que leer el token para mandarlo en la cabecera. La de **sesión** sí es HttpOnly, y es la que da acceso |
| ¿Por qué Argon2id y no SHA-256? | SHA-256 es rápido, y rápido es malo para contraseñas. Argon2id exige 100 MiB por verificación |
| ¿Por qué no hicieron escaneo activo? | Habría disparado el bloqueo por intentos fallidos y llenado la bitácora de eventos falsos. El pasivo evalúa las respuestas reales sin alterar el estado |
| ¿Qué pasa si un administrador de seguridad olvida su contraseña? | No recibe enlaces (D27). Se repone en el servidor con `changepassword`, o con `unlock_account` si solo quedó bloqueado |
