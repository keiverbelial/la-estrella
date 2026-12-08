# Sistema de Gestión Deportiva La Estrella (v4: PostgreSQL / Supabase)

App web instalable (PWA). **Flask + PostgreSQL (Supabase) + JavaScript puro.** Nómina, carnet con QR y foto, solvencia,
calendario y avisos, asistencia, reportes, usuarios por rol, categorías y auditoría.

> **Para publicarla paso a paso: lee `GUIA_DESPLIEGUE.md`.**

## Arranque local (resumen)
    python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env     # rellena DATABASE_URL (Supabase) y SECRET_KEY, y cárgalas como variables de entorno
    python inicializar_produccion.py     # tablas + administradores «presidente» y «arqueros» (claves temporales, una sola vez)
    python app.py                        # http://127.0.0.1:5000

## Scripts
| Script | Para qué |
|---|---|
| `inicializar_produccion.py` | Base vacía con 2 administradores (`--forzar` borra todo) |
| `crear_admin.py --usuario x --nombre "N A"` | Otro administrador o recuperar acceso |
| `importar_desde_sqlite.py viejo.db [--fotos fotos/] [--si]` | Copia datos de la versión SQLite a PostgreSQL |
| `crear_db.py --si` | Datos de demostración (**borra** la base indicada) |
| `migrar.py [--forzar]` | Crea/reaplica `schema.sql` |
| `tests_seguridad.py` | 54 pruebas de seguridad y permisos (usa una base desechable) |

## Archivos
`app.py` servidor y API · `basedatos.py` conexión PostgreSQL · `schema.sql` estructura · `qr.py` · `wsgi.py` · `render.yaml` ·
`Dockerfile` y `firebase.json` (opcionales) · `.github/workflows/respaldo.yml` respaldo semanal · `static/` interfaz y PWA.
Al publicar una versión nueva de la interfaz, cambia `CACHE` en `static/sw.js` para que los dispositivos se actualicen.
