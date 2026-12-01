# Avance del proyecto — LabLend

Estado al 30 de noviembre de 2026, frente al enunciado de la **evaluación final**
(`PROYECTO DE SEGURIDAD DE SISTEMAS 2-2026 EFinal.pdf`).
Fecha de la defensa: **lunes 7 de diciembre de 2026** (en una semana).

## 1. Trabajo pendiente

Las **36 deficiencias** de la sección 8 están implementadas, incluidas las tres
que trajo la evaluación final: D32 (enlaces de contraseña por correo), D33
(parámetros de seguridad configurables), D34 (bitácora de aplicación), más D35 y
D36, que salieron del escaneo con OWASP ZAP.

Los puntos 11, 12, 13 y 16 del enunciado —evaluación del Top 10, escaneo con
herramienta, corrección verificada con un segundo escaneo y bibliografía— están
escritos y con evidencia en `docs/evidencia/zap/`.

Lo que falta no es código:

| N.º | Pendiente | De quién | Peso |
| --- | --- | --- | --- |
| 1 | **Las 29 capturas de pantalla.** Cada marcador `**Captura N**` del documento dice qué fotografiar | Equipo | Alto: es el punto 1 de la rúbrica (25) |
| 2 | **Generar datos para la bitácora de aplicación** antes de capturarla: registrar y devolver un préstamo, y crear, editar y eliminar un equipo. La tabla se creó el 30 de noviembre y está vacía | Equipo | Bloquea la Captura 14.1 |
| 3 | **Carátula:** grupo, integrantes, lugar y fecha. Verificar si la sigla es SIS 321 (enunciado) o SIS-325 | Equipo | Punto 1 del enunciado |
| 4 | **Contraseña del administrador de seguridad** en la sección 15 | Equipo | La rúbrica la pide explícitamente |
| 5 | **El video de 15 minutos**, con todos los integrantes en cámara y su nombre visible. Guion listo en [guion-video.md](guion-video.md) | Equipo | **45 de 100 puntos** |
| 6 | **Exportar como `Proy-NombreGrupo Final.pdf`** y subirlo al LMS; los demás integrantes registran su nombre en el archivo aparte | Equipo | Sin esto se pierden los puntos de la entrega |
| 7 | Purgar la caché de Cloudflare y repetir el escaneo, para que el reporte final no muestre las tres instancias servidas desde caché | Cualquiera | Cosmético |
| 8 | Edición del nombre propio en el perfil (módulo 2, "Parcial") | Equipo | Menor: el enunciado no lo pide |

> **Dónde está la nota.** La rúbrica reparte 100 puntos: 25 al documento, 15 al
> video del grupo, **30 a la exposición individual dentro del video** y 30 a la
> defensa individual en vivo. Es decir, **75 de 100 dependen de exponer**, no de
> escribir. El tiempo que quede conviene gastarlo ensayando el video y las
> respuestas, no puliendo el documento.

## 2. Avance por esfuerzo

El avance se mide por esfuerzo, no por cantidad de deficiencias. Las unidades son relativas: 1 equivale a una corrección pequeña y bien acotada, como D25 (algoritmo de hash). Se estimaron según lo que costó cada punto terminado.

| Área | Esfuerzo hecho | Esfuerzo pendiente |
| --- | --- | --- |
| 8.1 Configuración, secretos y despliegue (D1–D6, D9, D10) | 8 | — |
| 8.2 Usuarios y autenticación (D11–D14, D30, D31) | 7,5 | — |
| 8.3 Roles: segregación y superusuario (D18, D27) | 5 | — |
| 8.4 Contraseñas (D20–D26) | 14,5 | — |
| 8.5 Registro de eventos y manejo de errores (D28, D29) | 4,5 | — |
| Documento, secciones 1 a 8 | 4 | — |
| Roles y permisos, RBAC (D15–D17, D19) | 15,5 | — |
| Hosting y despliegue (D7, D8) | 7 | — |
| Secciones 9 y 10, y enlaces | 3 | — |
| Capturas y PDF | — | 2 |
| Edición del nombre propio | — | 0,5 |
| **Total** | **69** | **2,5** |

**Avance: alrededor del 96 %** (69 de unas 71,5 unidades).

Contando deficiencias el avance es del 100 % (31 de 31), pero lo que falta pesa más que eso: las capturas son 21 y hay que tomarlas con el sistema funcionando y con sesión abierta, así que dependen de que nada se rompa en los últimos días.

> Las 5 unidades que la versión anterior asignaba a "Secciones 9 y 10, capturas, enlaces y PDF" se repartieron en 3 por las secciones escritas y 2 por las capturas y el PDF. Ese reparto es una estimación: conviene revisarlo después de tomar las primeras capturas, cuando se sepa cuánto cuesta cada una.

## 3. Orden sugerido

1. **Las capturas, ahora.** Son el único trabajo que exige el sistema en funcionamiento y con sesión abierta, así que son lo más expuesto a un imprevisto. Cada marcador del documento dice qué fotografiar, y cinco de ellos traen el comando que produce la evidencia (el hash Argon2id en la base, la cabecera HSTS, la redirección a HTTPS y `check --deploy`).
2. **La carátula y la contraseña del administrador en Enlaces,** que son los dos datos que el documento todavía espera.
3. **El PDF al final,** una vez que las capturas estén dentro.
4. **La edición del nombre propio,** si queda tiempo: el enunciado no la pide de forma explícita.
