# Patrón Proxy: demo académica

Sistema de reportes que muestra el patrón de diseño **Proxy** con tres proxies encadenados delante de un servicio lento.
Hay dos versiones que deben comportarse **exactamente igual**:

| Versión | Archivo | Cómo se usa |
|---|---|---|
| Consola | `sistema_proxy.py` | `python sistema_proxy.py` (solo librería estándar) |
| Web | `web/index.html` | JS vanilla en un solo archivo; `docker compose up --build` → http://localhost:8080 |

## Cadena (igual en ambas)
`cliente → 1 ProxyLogging → 2 ProxyProteccion → 3 ProxyCache → ServicioReportesReal`

- **1. Logging:** registra usuario, reporte, resultado (HIT / MISS / ERROR) y el tiempo.
- **2. Protección (protection proxy):** los reportes restringidos solo los ve el rol `admin`.
- **3. Caché + carga perezosa (virtual proxy):** crea el servicio real en el primer MISS (1 s) y guarda cada reporte 30 s (TTL).
- **Servicio real:** cada reporte tarda 1 s.

Usuarios de la demo: Ana (`empleado`) y Root (`admin`).

## Reglas
- Python: solo librería estándar. Web: JS vanilla, sin dependencias. No agregar archivos.
- Si se cambia una regla (restringidos, TTL, tiempos), cambiarla en **los dos** archivos.
- Despliegue: Coolify (build pack Docker Compose, `WEB_PORT=8102`) → túnel de Cloudflare → https://proxytest.cerice360.com

## Pendientes detectados
1. `ProxyProteccion.REPORTES_RESTRINGIDOS` (Python) = `{"finanzas", "nomina"}`, pero `RESTR` (web) también incluye `"presupuesto"` y `"auditoria"`.
2. Los comentarios de las clases dicen "Proxy 1: caché" y "Proxy 3: logging", al revés del orden del docstring (1=Logging, 2=Protección, 3=Caché).
3. En `ProxyCache.obtener_reporte`, la marca `ahora` se toma antes de la consulta lenta, así que la entrada expira 1–2 s antes del TTL.
