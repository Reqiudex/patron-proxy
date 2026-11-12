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

## Pendientes detectados (todos resueltos)
1. ✅ Restringidos unificados: `{"finanzas", "nomina", "presupuesto", "auditoria"}` en Python y en la web.
2. ✅ Numeración de los proxies alineada con la cadena (1=Logging, 2=Protección, 3=Caché); las clases están en ese orden.
3. ✅ TTL: la caché guarda `time.time()` tomado después de la consulta lenta (la web ya usaba `Date.now()` después de generar).
