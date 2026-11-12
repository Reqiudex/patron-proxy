"""
Demo académica del patrón de diseño Proxy: sistema de reportes de una empresa.

El cliente nunca habla con el servicio real: habla con una cadena de proxies que
implementan la misma interfaz (ServicioReportes). Orden de la cadena:

    cliente → 1=ProxyLogging → 2=ProxyProteccion → 3=ProxyCache → ServicioReportesReal

    1. ProxyLogging    registra cada pedido, su resultado (HIT / MISS / ERROR), el tiempo
                       y lleva estadísticas.
    2. ProxyProteccion deja pasar o bloquea según el rol del usuario (protection proxy).
    3. ProxyCache      crea el servicio real recién cuando hace falta (virtual proxy)
                       y guarda los reportes durante TTL_SEGUNDOS.

Solo usa la librería estándar. Ejecutar:
    python sistema_proxy.py            → escenario de demostración
    python sistema_proxy.py --pruebas  → pruebas automáticas (unittest, sin esperas)
"""

import sys
import time
import unittest
from abc import ABC, abstractmethod

# ─── Datos de la demo (iguales en web/index.html) ────────────────────────────
USUARIOS = {
    "ana":    {"nombre": "Ana",    "rol": "empleado"},
    "carlos": {"nombre": "Carlos", "rol": "empleado"},
    "lucia":  {"nombre": "Lucía",  "rol": "gerente"},
    "root":   {"nombre": "Root",   "rol": "admin"},
}
REPORTES_PUBLICOS = ["ventas", "inventario", "clientes", "marketing", "proveedores"]


# ─── Interfaz común ──────────────────────────────────────────────────────────
class ServicioReportes(ABC):
    @abstractmethod
    def obtener_reporte(self, usuario, nombre):
        """Devuelve el reporte `nombre` para `usuario` (un dict con 'nombre' y 'rol')."""


# ─── Objeto real (costoso) ───────────────────────────────────────────────────
class ServicioReportesReal(ServicioReportes):
    """Simula un servicio caro: conectarse tarda `demora` s y cada consulta otro tanto."""

    instancias_creadas = 0  # para comprobar la carga perezosa en las pruebas

    def __init__(self, demora=1.0):
        self._demora = demora
        ServicioReportesReal.instancias_creadas += 1
        print(f"   [REAL] Conectando con la base de datos de reportes... ({demora:g} s)")
        time.sleep(demora)

    def obtener_reporte(self, usuario, nombre):
        print(f"   [REAL] Generando el reporte '{nombre}'... ({self._demora:g} s)")
        time.sleep(self._demora)
        registros = sum(ord(c) for c in nombre) % 900 + 100  # dato de ejemplo estable
        return f"Reporte '{nombre}': {registros} registros, generado a las {time.strftime('%H:%M:%S')}"


# ─── Proxy 1: logging ────────────────────────────────────────────────────────
class ProxyLogging(ServicioReportes):
    def __init__(self, siguiente, cache):
        self._siguiente = siguiente
        self._cache = cache  # solo para leer si fue HIT o MISS
        self.estadisticas = {"pedidos": 0, "HIT": 0, "MISS": 0, "ERROR": 0}
        self.historial = []  # (usuario, reporte, estado, segundos)

    def _registrar(self, usuario, nombre, estado, inicio):
        segundos = time.time() - inicio
        self.estadisticas["pedidos"] += 1
        self.estadisticas[estado] += 1
        self.historial.append((usuario["nombre"], nombre, estado, segundos))
        texto = "ERROR de permiso" if estado == "ERROR" else estado
        print(f"[LOG] {usuario['nombre']} → '{nombre}': {texto} ({segundos:.2f} s)")

    def obtener_reporte(self, usuario, nombre):
        inicio = time.time()
        try:
            resultado = self._siguiente.obtener_reporte(usuario, nombre)
        except PermissionError:
            self._registrar(usuario, nombre, "ERROR", inicio)
            raise
        self._registrar(usuario, nombre, self._cache.ultimo_estado, inicio)
        return resultado

    def resumen(self):
        e = self.estadisticas
        resueltos = e["HIT"] + e["MISS"]
        tasa = 100 * e["HIT"] / resueltos if resueltos else 0
        return (f"Pedidos: {e['pedidos']} | HIT: {e['HIT']} | MISS: {e['MISS']} | "
                f"ERROR: {e['ERROR']} | Aciertos de caché: {tasa:.0f}% | "
                f"Tiempo ahorrado: ~{e['HIT'] * self._cache.demora:g} s")


# ─── Proxy 2: control de acceso (protection proxy) ───────────────────────────
class ProxyProteccion(ServicioReportes):
    # Debe coincidir con RESTR en web/index.html.
    REPORTES_RESTRINGIDOS = {"finanzas", "nomina", "presupuesto", "auditoria"}
    # Excepciones por rol (admin ve todo). Debe coincidir con PERMISOS_EXTRA en la web.
    PERMISOS_EXTRA = {"gerente": {"presupuesto", "auditoria"}}

    def __init__(self, siguiente):
        self._siguiente = siguiente

    @classmethod
    def puede_ver(cls, usuario, nombre):
        if nombre not in cls.REPORTES_RESTRINGIDOS or usuario["rol"] == "admin":
            return True
        return nombre in cls.PERMISOS_EXTRA.get(usuario["rol"], set())

    def obtener_reporte(self, usuario, nombre):
        if not self.puede_ver(usuario, nombre):
            raise PermissionError(
                f"{usuario['nombre']} (rol {usuario['rol']}) no puede ver '{nombre}'"
            )
        return self._siguiente.obtener_reporte(usuario, nombre)


# ─── Proxy 3: caché + carga perezosa (virtual proxy) ─────────────────────────
class ProxyCache(ServicioReportes):
    TTL_SEGUNDOS = 30

    def __init__(self, ttl=None, demora=1.0):
        self.ttl = self.TTL_SEGUNDOS if ttl is None else ttl
        self.demora = demora
        self._real = None  # se crea recién en el primer MISS (carga perezosa)
        self._cache = {}   # nombre → (marca_de_tiempo, resultado)
        self.ultimo_estado = None

    def obtener_reporte(self, usuario, nombre):
        ahora = time.time()  # solo para comprobar si hay HIT
        if nombre in self._cache:
            guardado_en, resultado = self._cache[nombre]
            if ahora - guardado_en < self.ttl:
                self.ultimo_estado = "HIT"
                return resultado

        self.ultimo_estado = "MISS"
        if self._real is None:
            print("   [CACHE] Primer uso: creando el servicio real")
            self._real = ServicioReportesReal(self.demora)
        resultado = self._real.obtener_reporte(usuario, nombre)
        # La marca se toma DESPUÉS de la consulta lenta: el TTL cuenta desde que el dato existe.
        self._cache[nombre] = (time.time(), resultado)
        return resultado

    def invalidar(self, nombre=None):
        """Borra un reporte del caché (o todo si no se indica). El servicio real sigue creado."""
        if nombre is None:
            self._cache.clear()
        else:
            self._cache.pop(nombre, None)


def crear_sistema(ttl=None, demora=1.0):
    """Arma la cadena: Logging → Protección → Caché → (Real, perezoso)."""
    cache = ProxyCache(ttl=ttl, demora=demora)
    return ProxyLogging(ProxyProteccion(cache), cache), cache


def matriz_permisos():
    """Tabla usuario × reporte con lo que permite ProxyProteccion."""
    reportes = REPORTES_PUBLICOS + sorted(ProxyProteccion.REPORTES_RESTRINGIDOS)
    filas = [" " * 14 + " ".join(f"{r[:6]:>6}" for r in reportes)]
    for u in USUARIOS.values():
        marcas = " ".join(f"{'sí' if ProxyProteccion.puede_ver(u, r) else '—':>6}" for r in reportes)
        filas.append(f"{u['nombre'] + ' (' + u['rol'][:3] + ')':<14}{marcas}")
    return "\n".join(filas)


def pedir(sistema, usuario, nombre):
    """Hace un pedido mostrando el resultado o el bloqueo."""
    try:
        print("   →", sistema.obtener_reporte(usuario, nombre))
    except PermissionError as e:
        print("   → Bloqueado:", e)


# ─── Pruebas automáticas (python sistema_proxy.py --pruebas) ─────────────────
class PruebasProxy(unittest.TestCase):
    def setUp(self):
        ServicioReportesReal.instancias_creadas = 0
        self.sistema, self.cache = crear_sistema(ttl=0.2, demora=0)

    def test_carga_perezosa(self):
        self.assertEqual(ServicioReportesReal.instancias_creadas, 0)
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        self.sistema.obtener_reporte(USUARIOS["ana"], "inventario")
        self.assertEqual(ServicioReportesReal.instancias_creadas, 1)

    def test_miss_luego_hit(self):
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        self.assertEqual(self.cache.ultimo_estado, "MISS")
        self.sistema.obtener_reporte(USUARIOS["carlos"], "ventas")
        self.assertEqual(self.cache.ultimo_estado, "HIT")

    def test_ttl_expira(self):
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        time.sleep(0.25)
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        self.assertEqual(self.cache.ultimo_estado, "MISS")

    def test_invalidar(self):
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        self.cache.invalidar("ventas")
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        self.assertEqual(self.cache.ultimo_estado, "MISS")

    def test_empleado_bloqueado_en_los_4_restringidos(self):
        for rep in ["finanzas", "nomina", "presupuesto", "auditoria"]:
            with self.assertRaises(PermissionError):
                self.sistema.obtener_reporte(USUARIOS["ana"], rep)

    def test_gerente_ve_presupuesto_y_auditoria_pero_no_nomina(self):
        self.sistema.obtener_reporte(USUARIOS["lucia"], "presupuesto")
        self.sistema.obtener_reporte(USUARIOS["lucia"], "auditoria")
        with self.assertRaises(PermissionError):
            self.sistema.obtener_reporte(USUARIOS["lucia"], "nomina")

    def test_admin_ve_todo(self):
        for rep in REPORTES_PUBLICOS + list(ProxyProteccion.REPORTES_RESTRINGIDOS):
            self.sistema.obtener_reporte(USUARIOS["root"], rep)

    def test_bloqueo_no_crea_servicio_real(self):
        with self.assertRaises(PermissionError):
            self.sistema.obtener_reporte(USUARIOS["ana"], "finanzas")
        self.assertEqual(ServicioReportesReal.instancias_creadas, 0)

    def test_estadisticas(self):
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        self.sistema.obtener_reporte(USUARIOS["ana"], "ventas")
        with self.assertRaises(PermissionError):
            self.sistema.obtener_reporte(USUARIOS["ana"], "nomina")
        self.assertEqual(self.sistema.estadisticas,
                         {"pedidos": 3, "HIT": 1, "MISS": 1, "ERROR": 1})


if __name__ == "__main__":
    if "--pruebas" in sys.argv:
        sys.argv.remove("--pruebas")
        unittest.main(verbosity=2)

    ana, carlos, lucia, root = (USUARIOS[k] for k in ("ana", "carlos", "lucia", "root"))
    sistema, cache = crear_sistema()

    print("Matriz de permisos (ProxyProteccion):")
    print(matriz_permisos())

    print("\n1) Ana pide 'ventas' (primera vez)")
    pedir(sistema, ana, "ventas")

    print("\n2) Ana pide 'ventas' otra vez")
    pedir(sistema, ana, "ventas")

    print("\n3) Ana pide 'finanzas'")
    pedir(sistema, ana, "finanzas")

    print("\n4) Ana pide 'presupuesto'")
    pedir(sistema, ana, "presupuesto")

    print("\n5) Root pide 'finanzas'")
    pedir(sistema, root, "finanzas")

    print("\n6) Carlos pide 'ventas' (el caché es compartido: HIT aunque sea otro usuario)")
    pedir(sistema, carlos, "ventas")

    print("\n7) Lucía (gerente) pide 'presupuesto' y luego 'nomina'")
    pedir(sistema, lucia, "presupuesto")
    pedir(sistema, lucia, "nomina")

    print("\n8) Root pide 'finanzas' otra vez (HIT)")
    pedir(sistema, root, "finanzas")

    print("\n9) Se invalida 'ventas' y Ana lo vuelve a pedir (MISS sin recrear el servicio)")
    cache.invalidar("ventas")
    pedir(sistema, ana, "ventas")

    print("\nResumen:", sistema.resumen())
