"""
Demo académica del patrón de diseño Proxy: sistema de reportes de una empresa.

El cliente nunca habla con el servicio real: habla con una cadena de proxies que
implementan la misma interfaz (ServicioReportes). Orden de la cadena:

    cliente → 1=ProxyLogging → 2=ProxyProteccion → 3=ProxyCache → ServicioReportesReal

    1. ProxyLogging    registra cada pedido, su resultado (HIT / MISS / ERROR) y el tiempo.
    2. ProxyProteccion deja pasar o bloquea según el rol del usuario (protection proxy).
    3. ProxyCache      crea el servicio real recién cuando hace falta (virtual proxy)
                       y guarda los reportes durante TTL_SEGUNDOS.

Solo usa la librería estándar. Ejecutar:  python sistema_proxy.py
"""

import time
from abc import ABC, abstractmethod


# ─── Interfaz común ──────────────────────────────────────────────────────────
class ServicioReportes(ABC):
    @abstractmethod
    def obtener_reporte(self, usuario, nombre):
        """Devuelve el reporte `nombre` para `usuario` (un dict con 'nombre' y 'rol')."""


# ─── Objeto real (costoso) ───────────────────────────────────────────────────
class ServicioReportesReal(ServicioReportes):
    """Simula un servicio caro: conectarse tarda 1 s y cada consulta otro 1 s."""

    def __init__(self):
        print("   [REAL] Conectando con la base de datos de reportes... (1 s)")
        time.sleep(1)

    def obtener_reporte(self, usuario, nombre):
        print(f"   [REAL] Generando el reporte '{nombre}'... (1 s)")
        time.sleep(1)
        return f"Reporte '{nombre}' generado a las {time.strftime('%H:%M:%S')}"


# ─── Proxy 1: logging ────────────────────────────────────────────────────────
class ProxyLogging(ServicioReportes):
    def __init__(self, siguiente, cache):
        self._siguiente = siguiente
        self._cache = cache  # solo para leer si fue HIT o MISS

    def obtener_reporte(self, usuario, nombre):
        inicio = time.time()
        try:
            resultado = self._siguiente.obtener_reporte(usuario, nombre)
        except PermissionError:
            print(f"[LOG] {usuario['nombre']} → '{nombre}': ERROR de permiso "
                  f"({time.time() - inicio:.2f} s)")
            raise
        print(f"[LOG] {usuario['nombre']} → '{nombre}': {self._cache.ultimo_estado} "
              f"({time.time() - inicio:.2f} s)")
        return resultado


# ─── Proxy 2: control de acceso (protection proxy) ───────────────────────────
class ProxyProteccion(ServicioReportes):
    # Debe coincidir con RESTR en web/index.html.
    REPORTES_RESTRINGIDOS = {"finanzas", "nomina", "presupuesto", "auditoria"}

    def __init__(self, siguiente):
        self._siguiente = siguiente

    def obtener_reporte(self, usuario, nombre):
        if nombre in self.REPORTES_RESTRINGIDOS and usuario["rol"] != "admin":
            raise PermissionError(
                f"{usuario['nombre']} (rol {usuario['rol']}) no puede ver '{nombre}'"
            )
        return self._siguiente.obtener_reporte(usuario, nombre)


# ─── Proxy 3: caché + carga perezosa (virtual proxy) ─────────────────────────
class ProxyCache(ServicioReportes):
    TTL_SEGUNDOS = 30

    def __init__(self):
        self._real = None  # se crea recién en el primer MISS (carga perezosa)
        self._cache = {}   # nombre → (marca_de_tiempo, resultado)
        self.ultimo_estado = None

    def obtener_reporte(self, usuario, nombre):
        ahora = time.time()  # solo para comprobar si hay HIT
        if nombre in self._cache:
            guardado_en, resultado = self._cache[nombre]
            if ahora - guardado_en < self.TTL_SEGUNDOS:
                self.ultimo_estado = "HIT"
                return resultado

        self.ultimo_estado = "MISS"
        if self._real is None:
            print("   [CACHE] Primer uso: creando el servicio real")
            self._real = ServicioReportesReal()
        resultado = self._real.obtener_reporte(usuario, nombre)
        # La marca se toma DESPUÉS de la consulta lenta: el TTL cuenta desde que el dato existe.
        self._cache[nombre] = (time.time(), resultado)
        return resultado


def crear_sistema():
    """Arma la cadena: Logging → Protección → Caché → (Real, perezoso)."""
    cache = ProxyCache()
    return ProxyLogging(ProxyProteccion(cache), cache)


if __name__ == "__main__":
    ana = {"nombre": "Ana", "rol": "empleado"}
    root = {"nombre": "Root", "rol": "admin"}
    sistema = crear_sistema()

    print("1) Ana pide 'ventas' (primera vez)")
    print("   →", sistema.obtener_reporte(ana, "ventas"))

    print("\n2) Ana pide 'ventas' otra vez")
    print("   →", sistema.obtener_reporte(ana, "ventas"))

    print("\n3) Ana pide 'finanzas'")
    try:
        sistema.obtener_reporte(ana, "finanzas")
    except PermissionError as e:
        print("   → Bloqueado:", e)

    print("\n4) Ana pide 'presupuesto'")
    try:
        sistema.obtener_reporte(ana, "presupuesto")
    except PermissionError as e:
        print("   → Bloqueado:", e)

    print("\n5) Root pide 'finanzas'")
    print("   →", sistema.obtener_reporte(root, "finanzas"))
