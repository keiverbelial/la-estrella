# Guía: de tu laptop a internet (gratis, con HTTPS)

## 0. Cómo queda la arquitectura

```
Celular / PC ──HTTPS──▶  Render (Flask + gunicorn)  ──SSL──▶  Supabase (PostgreSQL)
                         código desde GitHub                  datos + fotos + usuarios
```

- **Supabase**: base de datos PostgreSQL gratis (500 MB). Ahí viven también las fotos (tabla `fotos`), porque los hostings gratuitos **borran los archivos** cada vez que reinician.
- **Render**: ejecuta el servidor Flask, da HTTPS automático y se actualiza solo cuando haces `git push`.
- **GitHub**: guarda el código (y los respaldos de la base, de forma privada).

### ⚠️ Sobre Firebase Hosting
Firebase Hosting solo sirve archivos estáticos; **no puede ejecutar Flask**. Para usarlo hay que poner Flask en *Cloud Run* y que Firebase le reenvíe el tráfico (ver sección 8). Cloud Run exige activar el plan Blaze con tarjeta (tiene capa gratuita, pero pide tarjeta). Por eso la ruta principal de esta guía es **Render**, que no necesita tarjeta y también da SSL. Si tu profesor exige Firebase, usa la sección 8.

---

## 1. Cuentas que necesitas (todas gratis)
1. **Supabase** – supabase.com (entra con GitHub).
2. **GitHub** – github.com.
3. **Render** – render.com (entra con GitHub).
4. **UptimeRobot** – uptimerobot.com (para mantener todo despierto, sección 7).

Verifica en cada sitio los límites vigentes: los planes gratuitos cambian.

## 2. Crear la base de datos en Supabase
1. *New project* → nombre `la-estrella` → pon una **contraseña de base de datos fuerte y guárdala** (no es la de tu cuenta) → elige la región más cercana a tus usuarios.
2. Cuando termine de crearse, pulsa el botón **Connect** (arriba) y elige **Session pooler**. Copia la cadena:
   `postgresql://postgres.XXXX:[TU-CLAVE]@aws-0-REGION.pooler.supabase.com:5432/postgres`
   Reemplaza `[TU-CLAVE]` por tu contraseña (si tiene símbolos como `@` o `#`, cámbialos por una más simple o codifícalos: `@`→`%40`, `#`→`%23`).
3. **Por qué *Session pooler* y no la conexión directa**: la directa (`db.XXXX.supabase.co`) usa IPv6 y muchos hostings gratuitos y redes domésticas solo tienen IPv4. El pooler funciona en ambos.
4. No necesitas crear tablas a mano: la app crea el esquema (`schema.sql`) sola al arrancar. Tampoco necesitas las claves `anon`/`service_role`: esta app no usa la API de Supabase, solo la cadena de conexión.

> Seguridad: `schema.sql` activa **RLS** en todas las tablas sin políticas. Así la API pública de Supabase no puede leer nada aunque alguien conozca la clave `anon`. Puedes comprobarlo en *Table Editor*: cada tabla muestra "RLS enabled".

## 3. Probar en tu computador
```bash
cd la_estrella_sistema
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Variables de entorno (una vez por terminal):

```bash
# Linux / Mac
export DATABASE_URL='postgresql://postgres.XXXX:CLAVE@aws-0-REGION.pooler.supabase.com:5432/postgres'
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
```
```powershell
# Windows PowerShell
$env:DATABASE_URL = 'postgresql://postgres.XXXX:CLAVE@aws-0-REGION.pooler.supabase.com:5432/postgres'
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```
Luego, **elige una** de estas dos:

**A) Empezar limpio (recomendado, porque tu base de producción tenía 0 atletas):**
```bash
python inicializar_produccion.py     # anota las dos claves temporales: se muestran UNA sola vez
python app.py                        # http://127.0.0.1:5000
```
**B) Conservar los dos usuarios que ya tenías en `estrella_produccion.db`** (solo sirve si recuerdas sus claves temporales):
```bash
python importar_desde_sqlite.py ../estrella_produccion.db          # simulación
python importar_desde_sqlite.py ../estrella_produccion.db --si     # copia de verdad
```
Si algún día tienes fotos en la carpeta antigua: `--fotos ruta/fotos`.

Entra, cambia las claves (te obliga), crea las categorías en *Usuarios > Categorías* y registra un atleta de prueba con foto.

## 4. Git: guardar y aprender
El proyecto ya trae un repositorio con **dos commits**: el original (SQLite) y la migración. Para aprender, mira qué cambió:
```bash
git log --oneline                         # historial
git show --stat HEAD                      # qué archivos tocó la migración
git diff HEAD~1 HEAD -- app.py            # cambios línea por línea en app.py
git diff HEAD~1 HEAD -- schema.sql
```
Flujo diario (memorízalo):
```bash
git status                                # qué cambió
git add -A                                # prepara los cambios
git commit -m "Describe qué hiciste"      # guarda un punto de restauración
git push                                  # sube a GitHub (y Render publica solo)
git restore archivo.py                    # descarta cambios sin commit de un archivo
git revert <id-del-commit>                # deshace un commit ya publicado
```
Subirlo a GitHub:
1. En github.com → *New repository* → nombre `la-estrella` → **Private** → sin README.
2. ```bash
   git remote add origin https://github.com/TU_USUARIO/la-estrella.git
   git branch -M main
   git push -u origin main
   ```
3. Cambia el autor de los commits si quieres: `git config user.name "Tu nombre"` y `git config user.email "tu@correo"`.

**Nunca subas:** `.env`, `.secret_key`, `*.db`, `fotos/`, respaldos. El `.gitignore` ya los excluye; revisa con `git status` antes de cada commit. Si algún día subes una clave por error, **cámbiala** (borrar el commit no basta: queda en el historial).

## 5. Publicar en Render
1. render.com → *New* → **Web Service** → conecta tu repositorio `la-estrella`.
2. Configuración (si usaste *Blueprint* con `render.yaml`, ya viene hecha):
   - Runtime: **Python 3** · Plan: **Free**
   - Build: `pip install -r requirements.txt`
   - Start: `gunicorn wsgi:application --workers 1 --threads 8 --timeout 60 --bind 0.0.0.0:$PORT`
   - Health check path: `/healthz`
3. *Environment variables*:

| Variable | Valor |
|---|---|
| `DATABASE_URL` | la cadena del Session pooler (sección 2) |
| `SECRET_KEY` | 64 caracteres aleatorios (el comando de arriba) |
| `BASE_URL` | `https://TU-SERVICIO.onrender.com` (la URL que te asigne Render; ponla después del primer despliegue y redespliega) |
| `TRUST_PROXY` | `1` |
| `CLUB_TZ` | `America/Caracas` (o tu zona) |
| `PYTHON_VERSION` | `3.12.3` |

4. *Create Web Service*. Al terminar abre la URL `https://….onrender.com`: ya tiene **HTTPS válido**.
5. Los administradores ya existen si hiciste el paso 3 con **la misma Supabase** (la base es compartida entre tu laptop y la web). Los servicios gratis de Render normalmente no incluyen consola (verifícalo en tu panel), por eso los scripts se ejecutan desde tu laptop.
6. Desde ese momento, cada `git push` a `main` publica una versión nueva sola.

Dominio propio (opcional): Render → *Settings > Custom Domains*; el certificado SSL se emite solo.

## 6. Crear usuarios (ya está en el sistema)
Entra como `presidente` o `arqueros` (ambos son administradores) → menú **Usuarios** → **Nuevo usuario**:

| Rol | Qué puede hacer |
|---|---|
| presidente / administrador | Todo: usuarios, categorías, auditoría, reportes |
| finanzas | Solvencia, nómina, fotos, reportes |
| profesor / delegado | Solo su categoría; no ven solvencia ni datos del representante |
| representante | Solo ve a sus atletas (se vincula por la cédula del representante, registrado antes con su atleta) |

Cada usuario nuevo recibe una clave temporal y **debe cambiarla al primer ingreso**. El administrador puede restablecer claves y desactivar cuentas (la sesión abierta se cierra al instante).
Por línea de comandos (por ejemplo, si pierdes acceso): `python crear_admin.py --usuario nuevo --nombre "Nombre Apellido"`.

## 7. Mantenerla despierta (importante en planes gratis)
- Render gratis **se duerme tras 15 min sin tráfico** y tarda ~1 minuto en despertar.
- Supabase gratis **pausa el proyecto tras ~7 días de poca actividad**; un proyecto pausado no acepta conexiones hasta restaurarlo en su panel.
- Solución gratuita: en UptimeRobot crea un monitor HTTP(s) a `https://TU-SERVICIO.onrender.com/healthz` cada 5 minutos. `/healthz` hace una consulta a la base, así que mantiene despiertos ambos servicios. Un servicio activo 24/7 consume ~720 de las 750 horas gratuitas mensuales de Render (si tienes más de un servicio gratuito, se reparten).
- Aun así, avisa a los usuarios de que la primera carga tras una caída puede tardar.

## 8. Opción Firebase Hosting + Cloud Run (requiere tarjeta; no probada aquí)
1. Instala `gcloud` y `firebase-tools`; crea un proyecto en Firebase y activa el plan **Blaze** (tiene capa gratuita; configura un **presupuesto/alerta** de 1 USD).
2. Despliega el contenedor (usa el `Dockerfile` incluido):
   ```bash
   gcloud run deploy la-estrella --source . --region us-central1 --allow-unauthenticated \
     --set-env-vars "DATABASE_URL=...,SECRET_KEY=...,BASE_URL=https://TU-PROYECTO.web.app,TRUST_PROXY=1,SESSION_COOKIE_NAME=__session"
   ```
3. `firebase init hosting` (carpeta pública `static_vacia`), deja el `firebase.json` incluido y `firebase deploy --only hosting`.
4. **Detalle clave:** Firebase Hosting elimina todas las cookies hacia Cloud Run excepto una llamada `__session`. Por eso la app acepta `SESSION_COOKIE_NAME=__session`; sin eso nadie podría iniciar sesión.
5. SSL: automático en `*.web.app`.
Cloud Run también escala a cero (arranque en frío de unos segundos).

## 9. Respaldos (Supabase gratis no trae respaldos descargables)
- **Automático:** el archivo `.github/workflows/respaldo.yml` hace un respaldo semanal. Actívalo: repositorio **privado** → *Settings > Secrets and variables > Actions > New secret* → `DATABASE_URL`. Se guarda como *artifact* 90 días (pestaña *Actions*). No fue probado en GitHub desde aquí: ejecútalo una vez a mano (*Run workflow*) y comprueba que termina en verde. Si falla por la versión del cliente, cambia `17` por la versión de PostgreSQL de tu proyecto Supabase.
- **Manual** (necesitas `pg_dump` instalado):
  ```bash
  pg_dump "$DATABASE_URL" --schema=public --no-owner --no-privileges -Fc -f respaldo-$(date +%F).dump
  ```
  Restaurar en una base vacía: `pg_restore --no-owner -d "$DATABASE_URL" respaldo.dump`
- Guarda los respaldos **fuera de git** y en un lugar privado: contienen datos y fotos de menores.

## 10. Rutina de actualización
```bash
# editas código → pruebas → publicas
python tests_seguridad.py        # usa una base desechable (pip install pgserver) o TEST_DATABASE_URL; NUNCA la de producción
git add -A && git commit -m "Qué cambié" && git push
```
Si cambias la estructura de tablas, añade el cambio a `schema.sql` (con `IF NOT EXISTS`/`ADD COLUMN IF NOT EXISTS`) y ejecuta `python migrar.py --forzar` apuntando a la base real.

## 11. Análisis: qué le falta o conviene mejorar
**Verificado en el código (hecho):** crear usuarios con roles, clave temporal obligatoria, restablecer clave, desactivar usuarios, auditoría, CSRF, bloqueo de intentos, QR público mínimo, fotos re-codificadas.

**Pendiente, de más a menos importante:**
1. **Datos de menores:** redacta un aviso de privacidad y pide consentimiento a los representantes. Es lo más importante antes de abrirlo a familias.
2. **Respaldos probados:** haz una restauración de práctica en un proyecto Supabase de prueba; un respaldo que nunca se restauró no es una garantía.
3. **Editar usuarios:** la API solo permite crear, restablecer clave y activar/desactivar. No hay forma de cambiar el rol, nombre o categoría de un usuario existente (hay que crear otro y desactivar el anterior). Tampoco hay rutas para borrar eventos/avisos ni editar avisos.
4. **Recuperación de clave y verificación en dos pasos:** no existen; un administrador restablece claves. Aceptable para un club pequeño; documéntalo para los usuarios.
5. **Fotos en la base:** ~50 KB c/u, cabe cómodo en 500 MB para un club. Si crece mucho, migra a *Supabase Storage*.
6. **Un solo proceso (`--workers 1`)**: el límite de intentos fallidos y el de consultas del QR viven en memoria del proceso. Si escalas a varios procesos, muévelos a la base.
7. **Arranque en frío** de Render y pausa de Supabase: mitigados con UptimeRobot, no eliminados. Si el club depende de esto a diario, el plan de pago de Render (~7 USD/mes) quita la espera.
8. **Alertas:** nadie se entera si el servicio cae; UptimeRobot puede avisarte por correo.
9. **Pruebas y CI:** podrías correr `tests_seguridad.py` en GitHub Actions en cada `push`.
10. **Pruebas pendientes en vivo:** la migración se probó contra un PostgreSQL local (54 pruebas + arranque con gunicorn), pero **no contra tu Supabase ni en Render**: haz el recorrido completo (login, crear categoría, atleta con foto, QR, asistencia) tras publicar.

## 12. Si algo falla
| Síntoma | Causa probable |
|---|---|
| `Falta la variable de entorno DATABASE_URL` | No exportaste/definiste la variable en esa terminal o en Render |
| `connection ... timed out` o `Network is unreachable` | Usaste la conexión directa (IPv6); usa el **Session pooler** |
| `password authentication failed` | Clave de BD mal copiada; resetéala en Supabase > Settings > Database. Evita reintentar muchas veces: Supabase bloquea la IP unos 30 min |
| Entras y la sesión se cierra sola | Falta `SECRET_KEY` fija en Render, o `BASE_URL` sin `https` |
| "Origen no permitido" (403) | `TRUST_PROXY` no está en `1` detrás de Render/Firebase |
| La primera carga tarda ~1 min | Render dormido (sección 7) |
