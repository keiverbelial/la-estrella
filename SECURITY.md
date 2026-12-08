# Seguridad del sistema La Estrella

## Medidas implementadas
**Acceso y sesiones**
- Claves cifradas (hash con salt, werkzeug); política: mínimo 8 caracteres con letras y números, sin claves comunes ni el nombre de usuario.
- Claves temporales: toda cuenta creada o restablecida obliga a cambiar la clave al primer ingreso (el servidor bloquea todo lo demás hasta que se cambie).
- Bloqueo por intentos fallidos: 5 por usuario o 40 por IP en 15 minutos; mismo mensaje y tiempo de respuesta para usuario inexistente (no revela qué usuarios existen).
- Sesión en cookie firmada, HttpOnly, SameSite=Lax y Secure en HTTPS; se regenera al iniciar sesión; caduca a las 10 h o a las 2 h sin actividad.
- Desactivar un usuario o cambiar/restablecer su clave cierra al instante sus sesiones abiertas. Siempre debe quedar un administrador activo.
- La clave secreta no está en el código: se toma de `SECRET_KEY` o (solo en tu equipo) de un archivo `.secret_key` aleatorio. En producción define siempre `SECRET_KEY`: los hostings gratuitos borran los archivos en cada reinicio.

**Peticiones**
- Token CSRF obligatorio en toda acción con sesión, y verificación de `Origin`.
- Permisos validados en el servidor en cada ruta (el menú solo es cosmético). Profesor y delegado solo operan sobre su categoría; el representante solo ve a sus atletas.
- Validación estricta de todos los datos (tipos, largos, fechas, horas, cédulas, teléfonos, listas) y consultas SQL siempre con parámetros; comodines de búsqueda escapados.
- Límite de tamaño de la petición (700 KB) y límite de consultas a la verificación pública del QR.
- Errores genéricos al usuario; el detalle técnico queda en el registro del servidor.

**Navegador**
- Cabeceras: Content-Security-Policy (solo recursos propios, sin scripts en línea), X-Frame-Options DENY, nosniff, Referrer-Policy no-referrer, Permissions-Policy, COOP/CORP y HSTS en HTTPS.
- Todo texto mostrado se escapa (protección XSS). La API no se guarda en caché (`no-store`).
- Service worker: solo guarda archivos estáticos; **nunca** respuestas de `/api` ni de `/v` (datos de menores).

**Datos**
- Fotos: solo JPEG; se re-codifican en el servidor (elimina EXIF/ubicación y contenido oculto), máx. 600 px, guardadas en la tabla `fotos` de la base (no en archivos públicos) y visibles solo con permiso.
- QR con código aleatorio (no el id); la página pública solo muestra nombre, categoría y solvencia (sin cédula, teléfono ni foto).
- Bajas lógicas (no se borra el historial). Base PostgreSQL en Supabase con conexión cifrada (SSL) y **RLS activado sin políticas**: la API pública de Supabase (clave `anon`) no puede leer ninguna tabla; solo el servidor Flask entra, con la cadena `DATABASE_URL`, que es secreta.
- **Auditoría:** inicios de sesión (correctos, fallidos, bloqueados), cambios de solvencia, altas/bajas, fotos, eventos, usuarios y claves. Visible solo para administradores (menú Auditoría).

## Lista de verificación antes de abrirlo a las familias
- [ ] Publicado con **HTTPS** (Render lo da automático) y `BASE_URL`, `TRUST_PROXY=1` y `SECRET_KEY` definidos.
- [ ] `DEMO_MODE` **sin definir** y sin cuentas de demostración (usar `inicializar_produccion.py`, no `crear_db.py`).
- [ ] Claves temporales cambiadas por cada administrador; entregarlas en persona, nunca por grupos de WhatsApp.
- [ ] Respaldo semanal de la base (flujo `.github/workflows/respaldo.yml`; Supabase Free no trae respaldos descargables). `DATABASE_URL` y los respaldos nunca van a git.
- [ ] Revisar el menú **Auditoría** con regularidad y desactivar usuarios que ya no participen.
- [ ] Ejecutar `python tests_seguridad.py` después de cada cambio (necesita una base de pruebas **desechable**, nunca la de producción).
- [ ] Aviso de privacidad y consentimiento de los representantes: el sistema guarda datos y fotos de menores.

## Lo que no cubre (para tener claro)
- No hay verificación en dos pasos ni recuperación automática de clave: un administrador restablece las claves.
- El bloqueo por intentos y los límites de consultas son por servidor; para tráfico muy alto o ataques de denegación de servicio se necesita un servicio delante (por ejemplo, Cloudflare) o un hosting de pago.
- SQLite es adecuado para una escuela (decenas de usuarios simultáneos); si el uso crece mucho, se migra a PostgreSQL.
- La seguridad del hosting, del teléfono de cada usuario y de las claves que compartan queda fuera del código.
- No se ha hecho una auditoría externa ni una prueba de penetración profesional.
