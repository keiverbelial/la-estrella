"""Acceso a PostgreSQL (Supabase). Imita la parte de la API de sqlite3 que usa el proyecto
(execute, executemany, executescript, commit, lastrowid, filas como diccionarios), de modo que
las consultas del sistema casi no cambian. Se configura con la variable de entorno DATABASE_URL."""
import os, re, threading
import psycopg2, psycopg2.extras, psycopg2.pool
from psycopg2 import IntegrityError  # noqa: F401  (se reexporta para app.py)

_pool, _lock = None, threading.Lock()


def _dsn():
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("Falta la variable de entorno DATABASE_URL (cadena de conexión de Supabase). Mira .env.example")
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if "sslmode=" not in url and not re.search(r"@(localhost|127\.0\.0\.1)|host=/", url):
        url += ("&" if "?" in url else "?") + "sslmode=require"      # Supabase exige conexión cifrada
    return url


def _crear_pool():
    global _pool
    with _lock:
        if _pool is None:
            _pool = psycopg2.pool.ThreadedConnectionPool(
                1, int(os.environ.get("DB_POOL_MAX", 6)), _dsn(), cursor_factory=psycopg2.extras.RealDictCursor,
                connect_timeout=15, keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=3)
    return _pool


def _traducir(sql):
    """Convierte el SQL escrito al estilo SQLite al dialecto de PostgreSQL."""
    s = sql.replace("%", "%%").replace("?", "%s")
    s = s.replace("datetime('now','localtime')", "ahora_local()").replace("date('now','localtime')", "hoy_local()")
    s = re.sub(r"\bLIKE\b", "ILIKE", s)                               # SQLite ignora mayúsculas en LIKE; PostgreSQL no
    quiere_id = False
    if re.match(r"\s*INSERT\s+INTO", s, re.I) and not re.search(r"RETURNING|ON\s+CONFLICT", s, re.I):
        s = s.rstrip().rstrip(";") + " RETURNING id"                  # para poder devolver lastrowid
        quiere_id = True
    return s, quiere_id


class Resultado:
    def __init__(self, cur, lastrowid=None):
        self._cur, self.lastrowid = cur, lastrowid
        self.rowcount = cur.rowcount

    def fetchone(self):
        return self._cur.fetchone() if self._cur.description else None

    def fetchall(self):
        return self._cur.fetchall() if self._cur.description else []


class Conexion:
    def __init__(self, raw, pool):
        self._raw, self._pool = raw, pool

    def execute(self, sql, args=()):
        s, quiere_id = _traducir(sql)
        cur = self._raw.cursor()
        cur.execute(s, tuple(args))
        nuevo = cur.fetchone()["id"] if quiere_id else None
        return Resultado(cur, nuevo)

    def executemany(self, sql, secuencia):
        for args in secuencia:
            self.execute(sql, args)

    def executescript(self, script):
        cur = self._raw.cursor()
        cur.execute(script)                                            # sin parámetros: los % no se interpretan

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        try:
            if not self._raw.closed:
                self._raw.rollback()
        finally:
            self._pool.putconn(self._raw, close=bool(self._raw.closed))


def connect():
    pool = _crear_pool()
    for _ in range(3):
        raw = pool.getconn()
        try:                                                           # descarta conexiones cerradas por el servidor tras inactividad
            raw.autocommit = False
            with raw.cursor() as c:
                c.execute("SELECT 1")
            raw.rollback()
            return Conexion(raw, pool)
        except psycopg2.Error:
            pool.putconn(raw, close=True)
    raw = pool.getconn()
    return Conexion(raw, pool)
