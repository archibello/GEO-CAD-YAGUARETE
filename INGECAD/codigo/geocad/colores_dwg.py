# SPDX-License-Identifier: GPL-3.0-or-later
"""Los colores RGB no se pierden al guardar en DWG (módulo «dwg»).

IngeCAD guarda los DWG en formato 2000, que sólo tiene los 255 colores de la
paleta (ACI). De un objeto con color RGB (true_color, código 420) queda nada
más que su índice (código 62), y hay programas que lo dejan en 0 (PorBloque):
al guardar, todo el plano pasaba a negro. Fernando, 20/12/2026, con planos de
otro programa: 861 objetos con color, 0 después de guardar.

Acá, mientras se escribe el DXF intermedio, cada RGB (objetos del modelo, del
papel y de los bloques, atributos y capas) lleva el índice del color más
parecido de la paleta; al terminar, el dibujo abierto queda como estaba, con
sus RGB. El 7 no se usa nunca: es negro sobre blanco y blanco sobre negro, y
un relleno blanco se imprimiría negro.

Además, a un DXF cuyas tablas vienen sin identificador (código 5) se le pone
uno al abrirlo: sin él, IngeCAD no lo puede guardar ni en DWG ni en DXF
(«TABLE needs a handle»).
"""
from __future__ import annotations

from functools import lru_cache

from . import modulos
from .dibujo import envolver

PROGRAMA = "ingecad"


def activo() -> bool:
    try:
        return modulos.activo(PROGRAMA, "dwg")
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------- el color más parecido
def _lab(rgb) -> tuple:
    """CIE L*a*b* (D65): ahí la distancia se parece a la diferencia que se ve."""
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
               for v in (c / 255.0 for c in rgb))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    x, y, z = (t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in (x, y, z))
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


@lru_cache(maxsize=1)
def _paleta() -> tuple:
    from ezdxf.colors import aci2rgb
    return tuple((i, _lab(aci2rgb(i))) for i in range(1, 256) if i != 7)


@lru_cache(maxsize=4096)
def indice(true_color: int) -> int:
    """El índice de la paleta (1 a 255, nunca 7) más parecido a 0xRRGGBB."""
    n = int(true_color)
    lab = _lab((n >> 16 & 255, n >> 8 & 255, n & 255))
    return min(_paleta(), key=lambda p: sum((a - b) ** 2 for a, b in zip(p[1], lab)))[0]


# ------------------------------------------------------------- poner y devolver
def _con_rgb(doc):
    """Lo que lleva color RGB: objetos (también de bloques y papel), atributos y capas."""
    vistos = set()
    for e in [*doc.entitydb.values(), *doc.layers]:
        if e.is_alive and id(e) not in vistos and e.dxf.is_supported("true_color") \
                and e.dxf.hasattr("true_color") and e.dxf.is_supported("color"):
            vistos.add(id(e))
            yield e


def poner_indices(doc) -> list:
    """Da a cada RGB su índice; devuelve lo necesario para devolver().

    Una capa apagada lleva el índice en negativo: sigue apagada."""
    cambios = []
    for e in _con_rgb(doc):
        previo = e.dxf.color if e.dxf.hasattr("color") else None
        nuevo = indice(e.dxf.true_color)
        if e.dxftype() == "LAYER" and previo is not None and previo < 0:
            nuevo = -nuevo
        if nuevo != previo:
            cambios.append((e, previo))
            e.dxf.color = nuevo
    return cambios


def devolver(cambios) -> None:
    for e, previo in cambios:
        if previo is None:
            e.dxf.discard("color")
        else:
            e.dxf.color = previo


def _envolver_intermedio(original):
    def write_dwg_intermediate(doc, dxf_path, *args, **kwargs):
        if not activo():
            return original(doc, dxf_path, *args, **kwargs)
        cambios = []
        try:
            cambios = poner_indices(doc)
        except Exception:  # noqa: BLE001 - guardar está primero
            pass
        try:
            return original(doc, dxf_path, *args, **kwargs)
        finally:
            devolver(cambios)
    write_dwg_intermediate._puente_original = original
    write_dwg_intermediate._puente_fabrica = _envolver_intermedio
    return write_dwg_intermediate


# ------------------------------------------------------------- tablas sin identificador
def completar_tablas(doc) -> int:
    """Pone identificador a las tablas que no lo traen; cuántas eran."""
    n = 0
    for tabla in vars(doc.tables).values():
        cabeza = getattr(tabla, "_head", None)
        if cabeza is None or cabeza.dxf.get("handle"):
            continue
        cabeza.dxf.handle = doc.entitydb.next_handle()
        doc.entitydb.add(cabeza)
        for entrada in tabla:
            entrada.dxf.owner = cabeza.dxf.handle
        n += 1
    return n


def _envolver_init(original):
    def __init__(self, doc, *args, **kwargs):
        original(self, doc, *args, **kwargs)
        if activo():
            try:
                completar_tablas(doc)
            except Exception:  # noqa: BLE001 - abrir está primero
                pass
    __init__._puente_original = original
    __init__._puente_fabrica = _envolver_init
    return __init__


def instalar() -> None:
    """Se llama al cargar el plugin."""
    try:
        from core import encoding
        from core.document import Document
    except Exception:  # noqa: BLE001
        return
    for donde, nombre, fabrica in (
            (encoding, "write_dwg_intermediate", _envolver_intermedio),
            (Document, "__init__", _envolver_init)):
        if getattr(getattr(donde, nombre, None), "_puente_fabrica", None) is not fabrica:
            envolver(donde, nombre, fabrica, reemplazar=True)
