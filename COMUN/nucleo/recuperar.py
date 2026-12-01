# SPDX-License-Identifier: GPL-3.0-or-later
"""RECUPERAR (3.103.0 IngeCAD, 3.104.0 QGIS): rescata lo que se pueda de un
shapefile dañado. Vive en el núcleo (3.104.0): los dos programas usan éste.

Nunca toca el original: escribe una copia ``<nombre>_recuperado`` (.shp,
.shx, .dbf y, si estaban, .prj y .cpg) y un informe ``.txt`` con lo que
se encontró y lo que se perdió. Sin Qt, sin GDAL, sin pyshp.

Lo que revierte (causas vistas en las secciones de Posadas, 01/12/2026, y
las de siempre en shapefiles que pasaron por muchas manos):

1. El .shx o la .dbf con otras mayúsculas en el nombre (``sección_05.shp``
   con ``Sección_05.dbf``: en Windows anda, en Linux no se encuentran).
2. Huecos o basura entre registros de la .shp (archivos editados en
   ArcView): se leen por el .shx y además se barre la .shp buscando
   registros enteros, así que se salta lo que no es un registro.
3. El .shx faltante, vacío o roto: se rearma barriendo la .shp.
4. La cabecera de la .shp rota: el tipo se deduce de los registros.
5. La .shp o la .dbf cortadas: quedan los registros enteros.
6. La tabla desalineada: cada fila va con la geometría de su mismo número;
   una geometría sin fila queda con la fila en blanco y una fila sin
   geometría, con la geometría vacía (no se pierde ningún dato que quede).
7. La .dbf faltante o ilegible: se arma una tabla nueva con el número (ID).

Lo que NO puede revertir: un archivo vacío (0 bytes) no tiene nada adentro;
sólo se avisa (Fernando, 01/12/2026: «Sólo avisa»).
"""
from __future__ import annotations

import datetime as _dt
import math
import struct
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import shpio as S

#: Lo que se busca junto a la .shp (y se copia tal cual si está).
EXTS = ("shp", "shx", "dbf", "prj", "cpg")
SUFIJO = "_recuperado"
#: Una coordenada más grande que esto no es de un mapa: es basura.
COORD_MAX = 1e10
TIPOS_DBF = set("CNFLDMBGI@+OTY0")
#: cada cuántos bytes barridos se avisa el avance
PASO_AVANCE = 1 << 16


class _SinAvance:
    """Lo que se usa cuando no hay ventanita (pruebas, análisis sin escribir)."""

    def etapa(self, texto, total=0, cancelable=True):
        pass

    def paso(self, hechos=None):
        pass


@dataclass
class Recuperacion:
    """El resultado de :func:`recuperar`.

    ``estado``: "vacio" (no queda nada adentro), "sano" (no hizo falta
    recuperar nada), "recuperado" (se escribió la copia) o "nada" (había
    bytes pero ningún registro entero)."""

    original: Path
    estado: str = "nada"
    salida: Optional[Path] = None
    informe: Optional[Path] = None
    geometrias: int = 0
    filas: int = 0
    tipo: int = S.NULL
    hallazgos: list = field(default_factory=list)
    perdidas: list = field(default_factory=list)

    def resumen(self) -> str:
        nombre = self.original.stem
        if self.estado == "vacio":
            return (f"{nombre}: el .shp, el .shx y la .dbf están vacíos o faltan (0 bytes): no queda "
                    "nada adentro para recuperar. Suele pasar cuando una copia o una restauración "
                    "sale mal; busque otra copia (otra carpeta, un .zip o .rar, un respaldo).")
        if self.estado == "sano":
            return f"{nombre}: no tiene daños que recuperar; se puede importar como está."
        if self.estado == "nada":
            return (f"{nombre}: no se encontró ningún registro entero ni en la .shp ni en la .dbf; "
                    "no se escribió nada.")
        texto = (f"{nombre}: recuperado en {self.salida.name} — {self.geometrias} geometrías, "
                 f"{self.filas} filas")
        if self.perdidas:
            texto += f"; se perdió: {'; '.join(self.perdidas)}"
        return texto + "."


# -- archivos hermanos ------------------------------------------------------------

def _clave(texto: str) -> str:
    return unicodedata.normalize("NFC", texto).casefold()


def hermanos(ruta) -> dict:
    """{ext: Path} de los archivos del shapefile, con el nombre en cualquier
    combinación de mayúsculas (causa 1). ``ruta`` puede ser la .shp o
    cualquiera de sus archivos."""
    ruta = Path(ruta)
    base = _clave(ruta.stem)
    out = {}
    try:
        vecinos = sorted(ruta.parent.iterdir())
    except OSError:
        vecinos = []
    for p in vecinos:
        ext = p.suffix[1:].lower()
        if ext in EXTS and _clave(p.stem) == base and p.is_file():
            # el que se nombró gana sobre otro con otras mayúsculas
            if ext not in out or p.stem == ruta.stem:
                out[ext] = p
    return out


def _leer(p: Optional[Path]) -> bytes:
    if p is None:
        return b""
    try:
        return p.read_bytes()
    except OSError:
        return b""


# -- geometría ------------------------------------------------------------------------

def _finito(*vals) -> bool:
    return all(math.isfinite(v) and abs(v) < COORD_MAX for v in vals)


def contenido_valido(c: bytes, tipo: Optional[int] = None) -> bool:
    """¿``c`` es el contenido entero de un registro de geometría? Se mira el
    largo exacto que pide su tipo y que las coordenadas sean números; así
    un trozo de basura no pasa por registro al barrer la .shp."""
    n = len(c)
    if n < 4:
        return False
    (st,) = struct.unpack_from("<i", c, 0)
    if st == S.NULL:
        return n == 4
    if st not in S.SHAPE_NAMES or (tipo not in (None, S.NULL) and st != tipo):
        return False
    try:
        if st in S.POINT_TYPES:
            largos = {S.POINT: (20,), S.POINTM: (28,), S.POINTZ: (28, 36)}[st]
            if n not in largos:
                return False
            return _finito(*struct.unpack_from("<2d", c, 4))
        if n < 44:
            return False
        caja = struct.unpack_from("<4d", c, 4)
        if not _finito(*caja) or caja[0] > caja[2] or caja[1] > caja[3]:
            return False
        if st in (S.MULTIPOINT, S.MULTIPOINTZ, S.MULTIPOINTM):
            (npt,) = struct.unpack_from("<i", c, 36)
            if npt < 1:
                return False
            base = 40 + 16 * npt
            extra = 16 + 8 * npt
            largos = {S.MULTIPOINT: (base,), S.MULTIPOINTM: (base + extra,),
                      S.MULTIPOINTZ: (base + extra, base + 2 * extra)}[st]
            if n not in largos:
                return False
            pts = struct.unpack_from(f"<{2 * npt}d", c, 40)
        else:
            npa, npt = struct.unpack_from("<2i", c, 36)
            if npa < 1 or npt < 1 or npa > npt:
                return False
            tipos_parte = 4 * npa if st == S.MULTIPATCH else 0
            base = 44 + 4 * npa + tipos_parte + 16 * npt
            extra = 16 + 8 * npt
            if st in (S.POLYLINE, S.POLYGON):
                largos = (base,)
            elif st in (S.POLYLINEM, S.POLYGONM):
                largos = (base + extra,)
            else:
                largos = (base + extra, base + 2 * extra)
            if n not in largos:
                return False
            inicios = struct.unpack_from(f"<{npa}i", c, 44)
            if inicios[0] != 0 or any(b <= a for a, b in zip(inicios, inicios[1:])) \
                    or inicios[-1] >= npt:
                return False
            pts = struct.unpack_from(f"<{2 * npt}d", c, 44 + 4 * npa + tipos_parte)
        if not _finito(*pts):
            return False
        # los vértices tienen que caer en la caja del registro
        tol = 1e-6 * max(1.0, abs(caja[2] - caja[0]), abs(caja[3] - caja[1]), *map(abs, caja))
        xs, ys = pts[0::2], pts[1::2]
        return (min(xs) >= caja[0] - tol and max(xs) <= caja[2] + tol
                and min(ys) >= caja[1] - tol and max(ys) <= caja[3] + tol)
    except struct.error:
        return False


def _cabecera_valida(shp: bytes) -> bool:
    if len(shp) < 100:
        return False
    magia = struct.unpack_from(">i", shp, 0)[0]
    version, tipo = struct.unpack_from("<2i", shp, 28)
    return magia == 9994 and version == 1000 and tipo in S.SHAPE_NAMES


def barrer(shp: bytes, tipo: Optional[int] = None, desde: int = 100, avance=None):
    """Registros enteros de la .shp leyéndola de corrido y saltando lo que no
    es un registro (causas 2, 3 y 5). Devuelve [(posición, número, contenido)]."""
    out = []
    pos, fin = desde, len(shp)
    aviso = pos + PASO_AVANCE
    while pos + 12 <= fin:
        if avance is not None and pos >= aviso:
            avance.paso(pos // 1024)  # 3.103.0: barra de avance (Fernando: «si el proceso es lento»)
            aviso = pos + PASO_AVANCE
        num, largo_w = struct.unpack_from(">2i", shp, pos)
        largo = largo_w * 2
        if 0 < num < 100_000_000 and largo >= 4 and pos + 8 + largo <= fin:
            c = shp[pos + 8:pos + 8 + largo]
            if contenido_valido(c, tipo):
                out.append((pos, num, c))
                pos += 8 + largo
                continue
        pos += 2  # los registros empiezan en palabras de 16 bits
    return out


def por_indice(shp: bytes, shx: bytes, tipo: Optional[int] = None, posiciones=None) -> dict:
    """{fila: contenido} de los registros que el .shx señala y están enteros.
    ``posiciones``: un set donde se anota dónde empieza cada uno en la .shp."""
    out = {}
    if len(shx) < 108:
        return out
    for i in range((len(shx) - 100) // 8):
        off_w, largo_w = struct.unpack_from(">2i", shx, 100 + 8 * i)
        pos, largo = off_w * 2, largo_w * 2
        if pos < 100 or largo < 4 or pos + 8 + largo > len(shp):
            continue
        c = shp[pos + 8:pos + 8 + largo]
        if contenido_valido(c, tipo):
            out[i] = c
            if posiciones is not None:
                posiciones.add(pos)
    return out


def _deducir_tipo(shp: bytes) -> int:
    """El tipo que más se repite entre los registros enteros (causa 4)."""
    cuenta = {}
    for _p, _n, c in barrer(shp):
        st = struct.unpack_from("<i", c, 0)[0]
        if st != S.NULL:
            cuenta[st] = cuenta.get(st, 0) + 1
    return max(cuenta, key=cuenta.get) if cuenta else S.NULL


# -- tabla ------------------------------------------------------------------------------

@dataclass
class _Tabla:
    cabecera: bytes          # hasta el 0x0D incluido, con el largo de fila bien
    largo: int               # largo de una fila
    filas: list              # bytes de cada fila
    campos: int


def leer_tabla(dbf: bytes, hallazgos: list, perdidas: list) -> Optional[_Tabla]:
    if len(dbf) < 32:
        return None
    nrec, hlen, rlen = struct.unpack_from("<IHH", dbf, 4)
    pos, campos, suma = 32, 0, 1
    while pos + 32 <= len(dbf) and dbf[pos] != 0x0D:
        d = dbf[pos:pos + 32]
        if chr(d[11]) not in TIPOS_DBF or d[16] == 0 or not d[:1].strip(b"\x00"):
            break
        campos += 1
        suma += d[16]
        pos += 32
    # sin campos es válida (S17.dbf de Posadas: sólo la marca de borrado por fila)
    if pos >= len(dbf) or dbf[pos] != 0x0D:
        hallazgos.append("la cabecera de la .dbf está rota: no se pueden leer sus campos")
        perdidas.append("la tabla de datos (se armó una con el número de cada objeto)")
        return None
    fin_cab = pos + 1
    if hlen < fin_cab or hlen > fin_cab + 264:
        # algunos programas dejan relleno después del 0x0D; más que eso es basura
        hallazgos.append("el largo de la cabecera de la .dbf estaba mal y se corrigió")
        hlen = fin_cab
    if rlen != suma:
        hallazgos.append(f"el largo de fila de la .dbf decía {rlen} y los campos suman {suma}; "
                         "se usó la suma")
        rlen = suma
    cuerpo = dbf[hlen:]
    if cuerpo.endswith(b"\x1A"):
        cuerpo = cuerpo[:-1]
    enteras = len(cuerpo) // rlen
    n = nrec if 0 < nrec <= enteras else enteras
    if nrec > enteras:
        perdidas.append(f"{nrec - enteras} filas de la tabla (la .dbf está cortada)")
    elif nrec < enteras and nrec != 0:
        sobran = cuerpo[nrec * rlen:enteras * rlen]
        extra = [sobran[i * rlen:(i + 1) * rlen] for i in range(enteras - nrec)]
        if all(f[:1] in (b" ", b"*") for f in extra):
            n = enteras
            hallazgos.append(f"la .dbf decía {nrec} filas y trae {enteras}; se tomaron todas")
    filas, rotas = [], 0
    for i in range(n):
        f = cuerpo[i * rlen:(i + 1) * rlen]
        if f[:1] not in (b" ", b"*"):
            rotas += 1
            f = b" " + f[1:]
        filas.append(f)
    if rotas:
        hallazgos.append(f"{rotas} filas de la .dbf tenían la marca de borrado rota (se dejaron)")
    cab = bytearray(dbf[:hlen])
    struct.pack_into("<H", cab, 8, hlen)
    struct.pack_into("<H", cab, 10, rlen)
    return _Tabla(bytes(cab), rlen, filas, campos)


def _tabla_nueva(n: int) -> _Tabla:
    hoy = _dt.date.today()
    hlen = 32 + 32 + 1
    cab = bytearray(struct.pack("<B3BIHH20x", 0x03, hoy.year - 1900, hoy.month, hoy.day,
                                0, hlen, 11))
    d = bytearray(32)
    d[:2] = b"ID"
    d[11] = ord("N")
    d[16] = 10
    cab += d + b"\x0D"
    return _Tabla(bytes(cab), 11, [b" " + str(i + 1).rjust(10).encode() for i in range(n)], 1)


# -- escritura ------------------------------------------------------------------------

def _caja(contenidos):
    xs, ys = [], []
    for c in contenidos:
        st = struct.unpack_from("<i", c, 0)[0]
        if st == S.NULL:
            continue
        if st in S.POINT_TYPES:
            x, y = struct.unpack_from("<2d", c, 4)
            xs += [x]
            ys += [y]
        else:
            x0, y0, x1, y1 = struct.unpack_from("<4d", c, 4)
            xs += [x0, x1]
            ys += [y0, y1]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0.0, 0.0, 0.0, 0.0)


def armar(tipo: int, contenidos: list, tabla: _Tabla, cabecera_vieja: bytes = b""):
    """Los bytes de .shp, .shx y .dbf: registros de corrido, sin huecos, con
    los contenidos tal cual estaban (byte por byte)."""
    cab = bytearray(100)
    if _cabecera_valida(cabecera_vieja):
        cab[68:100] = cabecera_vieja[68:100]   # rangos de Z y M como venían
    struct.pack_into(">i", cab, 0, 9994)
    struct.pack_into("<2i", cab, 28, 1000, tipo)
    struct.pack_into("<4d", cab, 36, *_caja(contenidos))
    shp, shx, off_w = bytearray(), bytearray(), 50
    for num, c in enumerate(contenidos, start=1):
        shp += struct.pack(">2i", num, len(c) // 2) + c
        shx += struct.pack(">2i", off_w, len(c) // 2)
        off_w += 4 + len(c) // 2
    cab_shp, cab_shx = bytearray(cab), bytearray(cab)
    struct.pack_into(">i", cab_shp, 24, (100 + len(shp)) // 2)
    struct.pack_into(">i", cab_shx, 24, (100 + len(shx)) // 2)
    dcab = bytearray(tabla.cabecera)
    struct.pack_into("<I", dcab, 4, len(tabla.filas))
    dbf = bytes(dcab) + b"".join(tabla.filas) + b"\x1A"
    return bytes(cab_shp) + bytes(shp), bytes(cab_shx) + bytes(shx), dbf


def _destino(carpeta: Path, nombre: str) -> Path:
    n = 1
    while True:
        base = carpeta / (nombre + SUFIJO + ("" if n == 1 else f"_{n}"))
        if not any(base.with_suffix("." + e).exists() for e in EXTS + ("txt",)):
            return base
        n += 1


# -- revisión rápida (3.104.0, QGIS) ----------------------------------------------------

def _trozo(p: Path, desde: int, largo: int) -> bytes:
    try:
        with open(p, "rb") as fh:
            fh.seek(desde)
            return fh.read(largo)
    except OSError:
        return b""


def revisar_rapido(ruta) -> list:
    """Lo que se ve sin leer el archivo entero (cabeceras y tamaños): la usa
    QGIS con cada .shp que entra, así que tiene que ser instantánea. Vacía =
    a simple vista está sano (puede tener huecos: GDAL los lee igual)."""
    ruta = Path(ruta)
    a = hermanos(ruta)
    shp, shx, dbf = a.get("shp"), a.get("shx"), a.get("dbf")
    tam = {e: (p.stat().st_size if p is not None else -1) for e, p in (("shp", shp), ("shx", shx), ("dbf", dbf))}
    if all(t <= 0 for t in tam.values()):
        return ["vacío (0 bytes)"]
    problemas = []
    for e in ("shp", "shx", "dbf"):
        if tam[e] < 0:
            problemas.append(f"falta el .{e}")
        elif tam[e] == 0:
            problemas.append(f"el .{e} está vacío")
    nombre = shp.stem if shp is not None else ruta.stem
    for e, p in (("shx", shx), ("dbf", dbf)):
        if p is not None and p.stem != nombre:
            problemas.append(f"el .{e} tiene otras mayúsculas en el nombre")
    n_shx = None
    if tam["shp"] > 0:
        cab = _trozo(shp, 0, 100)
        if len(cab) < 100 or struct.unpack_from(">i", cab, 0)[0] != 9994:
            problemas.append("la .shp no tiene cabecera")
        elif struct.unpack_from(">i", cab, 24)[0] * 2 != tam["shp"]:
            problemas.append("la .shp no mide lo que dice su cabecera (cortada o con agregados)")
    if tam["shx"] > 0:
        if tam["shx"] < 100 or (tam["shx"] - 100) % 8:
            problemas.append("el .shx tiene un largo imposible")
        else:
            n_shx = (tam["shx"] - 100) // 8
            if n_shx and tam["shp"] > 0:
                off_w, largo_w = struct.unpack(">2i", _trozo(shx, tam["shx"] - 8, 8) or b"\0" * 8)
                if off_w * 2 + 8 + largo_w * 2 > tam["shp"]:
                    problemas.append("el .shx señala registros más allá del final de la .shp")
    if tam["dbf"] > 0:
        cab = _trozo(dbf, 0, 12)
        if len(cab) < 12:
            problemas.append("la .dbf está cortada")
        else:
            nrec, hlen, rlen = struct.unpack_from("<IHH", cab, 4)
            if hlen < 33 or rlen < 1 or hlen + nrec * rlen > tam["dbf"]:
                problemas.append("la .dbf está cortada o su cabecera está rota")
            elif n_shx is not None and nrec != n_shx:
                problemas.append(f"la .dbf tiene {nrec} filas y el .shx {n_shx} registros")
    return problemas


# -- la orden ---------------------------------------------------------------------------

def recuperar(ruta, escribir: bool = True, avance=None) -> Recuperacion:
    """Analiza el shapefile de ``ruta`` y, si tiene daños, escribe la copia
    recuperada y el informe al lado. El original no se toca nunca.

    ``avance``: la ventanita de :mod:`avance` (etapas Leyendo, Barriendo,
    Tabla y Escribiendo: 4). Cancelar sólo antes de escribir; levanta
    ``avance.Cancelado`` y no queda nada escrito."""
    av = avance if avance is not None else _SinAvance()
    ruta = Path(ruta)
    archivos = hermanos(ruta)
    nombre = archivos["shp"].stem if "shp" in archivos else ruta.stem
    r = Recuperacion(original=archivos.get("shp", ruta.with_suffix(".shp")))
    H, P = r.hallazgos, r.perdidas
    shp, shx, dbf = (_leer(archivos.get(e)) for e in ("shp", "shx", "dbf"))
    if not (shp or shx or dbf):
        r.estado = "vacio"
        return r

    # causa 1: nombres con otras mayúsculas
    for ext in ("shx", "dbf", "prj", "cpg"):
        p = archivos.get(ext)
        if p is not None and p.stem != nombre:
            H.append(f"el .{ext} se llama «{p.name}» (otras mayúsculas que la .shp)")
    for ext, txt in (("shp", "la .shp"), ("shx", "el .shx"), ("dbf", "la .dbf")):
        if ext not in archivos:
            H.append(f"falta {txt}")
        elif not _leer(archivos[ext]):
            H.append(f"{txt} está vacía (0 bytes)" if ext != "shx" else "el .shx está vacío (0 bytes)")

    # geometría
    av.etapa(f"Leyendo {nombre}")
    contenidos = {}
    tipo = S.NULL
    if shp:
        if _cabecera_valida(shp):
            tipo = struct.unpack_from("<i", shp, 32)[0]
        else:
            H.append("la cabecera de la .shp está rota")
            tipo = _deducir_tipo(shp)
            if tipo != S.NULL:
                H.append(f"el tipo se dedujo de los registros: {S.SHAPE_NAMES[tipo]}")
        usadas = set()
        indice = por_indice(shp, shx, tipo, usadas)
        av.etapa("Barriendo la .shp en busca de registros enteros (KB)", total=len(shp) // 1024)
        barridos = barrer(shp, tipo, avance=av)
        n_shx = (len(shx) - 100) // 8 if len(shx) >= 100 else 0
        if n_shx and len(indice) < n_shx:
            H.append(f"el .shx señala {n_shx - len(indice)} registros que no están enteros en la .shp")
        # huecos: bytes de la .shp que no son de ningún registro
        usados = sum(8 + len(c) for _p, _n, c in barridos)
        if len(shp) > 100 and usados < len(shp) - 100:
            huecos, prev = 0, 100
            for p, _n, c in barridos:
                huecos += p > prev
                prev = p + 8 + len(c)
            huecos += prev < len(shp)
            H.append(f"la .shp tiene {len(shp) - 100 - usados} bytes fuera de los registros "
                     f"({huecos} huecos o restos)")
        contenidos = dict(indice)
        nums = [n for _p, n, _c in barridos]
        por_numero = len(set(nums)) == len(nums) and (not nums or max(nums) <= 2 * len(nums) + 10)
        sumados = 0
        for orden, (pos, num, c) in enumerate(barridos):
            fila = num - 1 if por_numero else orden
            # se compara por posición, no por contenido: dos polígonos iguales
            # byte por byte son dos objetos (Sección_20 de Posadas tiene uno)
            if fila not in contenidos and pos not in usadas:
                contenidos[fila] = c
                sumados += 1
        if indice and sumados:
            H.append(f"{sumados} registros enteros se encontraron barriendo la .shp (el .shx no los señalaba)")
        elif not indice and barridos:
            H.append("el .shx no sirve: se rearmó barriendo la .shp")
        if tipo == S.NULL and contenidos:
            tipo = _deducir_tipo(shp)

    # tabla
    av.etapa("Leyendo la tabla (.dbf)")
    tabla = leer_tabla(dbf, H, P) if dbf else None

    # alinear (causa 6)
    n_geo = max(contenidos) + 1 if contenidos else 0
    n_tab = len(tabla.filas) if tabla else 0
    n = max(n_geo, n_tab)
    if n == 0:
        r.estado = "nada"
        return r
    if tabla is None:
        tabla = _tabla_nueva(n)
        if dbf == b"":
            P.append("la tabla de datos (se armó una con el número de cada objeto)")
    vacia_geo = struct.pack("<i", S.NULL)
    sin_geo = [i for i in range(n) if i not in contenidos]
    if shp and sin_geo:
        P.append(f"la geometría de {len(sin_geo)} objetos (quedan con su fila, sin dibujo)")
    elif not shp:
        P.append("todas las geometrías (sólo quedó la tabla)")
    sin_fila = max(0, n - len(tabla.filas))
    if sin_fila and n_tab:
        P.append(f"la fila de {sin_fila} objetos (quedan con el dibujo y la fila en blanco)")
    blanca = b" " * tabla.largo
    tabla.filas = tabla.filas + [blanca] * sin_fila
    lista = [contenidos.get(i, vacia_geo) for i in range(n)]
    r.geometrias = n - len(sin_geo)
    r.filas = n
    r.tipo = tipo if tipo != S.NULL else S.POLYGON

    if not H and not P:
        r.estado = "sano"
        return r
    r.estado = "recuperado"
    if not escribir:
        return r
    av.etapa("Escribiendo la copia recuperada", cancelable=False)
    nuevo_shp, nuevo_shx, nuevo_dbf = armar(r.tipo, lista, tabla, shp[:100])
    base = _destino(r.original.parent, nombre)
    escritos = []
    try:
        for ext, datos in (("shp", nuevo_shp), ("shx", nuevo_shx), ("dbf", nuevo_dbf)):
            p = base.with_suffix("." + ext)
            p.write_bytes(datos)
            escritos.append(p)
        for ext in ("prj", "cpg"):
            datos = _leer(archivos.get(ext))
            if datos:
                p = base.with_suffix("." + ext)
                p.write_bytes(datos)
                escritos.append(p)
        r.salida = base.with_suffix(".shp")
        r.informe = base.with_suffix(".txt")
        r.informe.write_text(informe(r), encoding="utf-8")
    except OSError:
        for p in escritos:
            try:
                p.unlink()
            except OSError:
                pass
        r.salida = r.informe = None
        raise
    return r


def informe(r: Recuperacion) -> str:
    hoy = _dt.datetime.now().strftime("%d/%m/%Y %H:%M")
    lineas = [f"GeoCAD — RECUPERAR · {hoy}",
              f"Original (no se tocó): {r.original}",
              f"Copia recuperada: {r.salida}",
              f"Tipo: {S.SHAPE_NAMES.get(r.tipo, r.tipo)} · {r.geometrias} geometrías · {r.filas} filas",
              "", "Lo que se encontró:"]
    lineas += [f"  - {h}" for h in r.hallazgos] or ["  (nada)"]
    lineas += ["", "Lo que se perdió:"]
    lineas += [f"  - {p}" for p in r.perdidas] or ["  nada: quedó todo lo que tenía el archivo."]
    lineas += ["", "Las geometrías y las filas que quedaron son las del original, byte por byte;",
               "sólo cambió el orden en el archivo (sin huecos) y los índices."]
    return "\n".join(lineas) + "\n"


def informe_conjunto(resultados) -> str:
    """El informe que se muestra al terminar (3.103.1, Fernando: «al terminar
    la recuperación entregar un informe»): un resumen arriba y, por cada
    archivo, lo encontrado y lo perdido. ``resultados``: Recuperacion o un
    texto (un archivo cancelado o que no se pudo escribir)."""
    cuenta = {"recuperado": 0, "sano": 0, "vacio": 0, "nada": 0, "otro": 0}
    bloques = []
    for r in resultados:
        if isinstance(r, Recuperacion):
            cuenta[r.estado] = cuenta.get(r.estado, 0) + 1
            if r.estado == "recuperado" and r.salida is not None:
                bloques.append(informe(r).rstrip())
            else:
                bloques.append(f"{r.original.name}\n  {r.resumen()}")
        else:
            cuenta["otro"] += 1
            bloques.append(str(r))
    nombres = (("recuperado", "recuperado", "recuperados"), ("sano", "sano", "sanos"),
               ("vacio", "vacío", "vacíos"), ("nada", "sin nada que rescatar", "sin nada que rescatar"),
               ("otro", "cancelado o con error", "cancelados o con error"))
    partes = [f"{cuenta[k]} {uno if cuenta[k] == 1 else varios}" for k, uno, varios in nombres if cuenta[k]]
    cabeza = "RECUPERAR — " + (", ".join(partes) if partes else "nada") + "."
    raya = "\n\n" + "-" * 60 + "\n\n"
    return cabeza + raya + raya.join(bloques) + "\n"
