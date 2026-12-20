"""Los colores RGB al guardar en DWG (módulo «dwg»): IngeCAD escribe DWG 2000, sin
RGB, y los objetos con índice 0 quedaban negros (Fernando, 20/12/2026, planos de
otro programa). Cada RGB lleva el índice más parecido; el dibujo abierto no cambia.
Y un DXF con las tablas sin identificador se puede guardar."""
import tmp_pruebas  # lo temporal de la prueba se borra al salir
import os, tempfile
os.environ["HOME"] = tempfile.mkdtemp()
from pathlib import Path
from importlib import import_module
import ezdxf
from core import encoding
from core.document import Document
from core.plugins import load_plugin

lp = load_plugin(Path(__file__).resolve().parents[2] / "INGECAD" / "codigo" / "geocad", bundled=False)
assert lp.available, lp.reason
C = import_module("ingecad_plugin_geocad.colores_dwg")
mods = import_module("ingecad_plugin_geocad.modulos")
mods.poner("ingecad", "dwg", True)
carpeta = Path(tempfile.mkdtemp())

# ------------------------------------------------------------- 1. el índice
from ezdxf.colors import aci2rgb
for i in range(1, 256):                    # un color de la paleta queda igual
    if i != 7:
        r, g, b = aci2rgb(i)
        assert tuple(aci2rgb(C.indice(r << 16 | g << 8 | b))) == (r, g, b), i
assert C.indice(0xFF0000) in (1, 10)
assert C.indice(0xFFFFFF) == 255           # blanco, no 7 (que se imprime negro)
assert C.indice(0x000000) == 250 and C.indice(0x191919) == 250     # negros: gris oscuro, sin tinte
assert all(C.indice(n) != 7 for n in range(0, 0x1000000, 70001))
print("ok índice")

# ------------------------------------------------------------- 2. el guardado
doc = ezdxf.new("R2004")
capa = doc.layers.add("APAGADA", color=3)
capa.dxf.true_color = 0xFF0000
capa.off()
capa2 = doc.layers.add("VERDE", color=7)
capa2.dxf.true_color = 0x00FF00
blk = doc.blocks.new("PIEZA")
enbloque = blk.add_line((0, 0), (1, 1), dxfattribs={"color": 0, "true_color": 0x0000FF})
msp = doc.modelspace()
rgb = msp.add_hatch(color=0)
rgb.paths.add_polyline_path([(0, 0), (1, 0), (1, 1)])
rgb.dxf.true_color = 0xC4BFBF
sincolor = msp.add_line((0, 0), (2, 0), dxfattribs={"true_color": 0xFF0000})    # sin índice propio
porcapa = msp.add_line((0, 0), (3, 0))
conaci = msp.add_line((0, 0), (4, 0), dxfattribs={"color": 5})
ins = msp.add_blockref("PIEZA", (0, 0))
atr = ins.add_attrib("DATO", "x", (0, 0), dxfattribs={"true_color": 0xFFFF00})
papel = doc.layout("Layout1").add_line((0, 0), (1, 0), dxfattribs={"true_color": 0x00FFFF})
todos = [capa, capa2, enbloque, rgb, sincolor, porcapa, conaci, atr, papel]
estado = lambda: [(e.dxf.hasattr("color"), e.dxf.get("color"), e.dxf.get("true_color")) for e in todos]
antes = estado()


def escrito(nombre):
    destino = carpeta / nombre
    encoding.write_dwg_intermediate(doc, destino)
    assert estado() == antes, "el dibujo abierto cambió"
    d = ezdxf.readfile(destino)
    return d, lambda e: d.entitydb[e.dxf.handle].dxf.get("color", 256)


d, color = escrito("con.dxf")
assert color(rgb) == C.indice(0xC4BFBF) == 9
assert color(sincolor) == C.indice(0xFF0000)
assert color(porcapa) == 256 and color(conaci) == 5            # lo demás no se toca
assert color(enbloque) == C.indice(0x0000FF) and color(atr) == C.indice(0xFFFF00)
assert color(papel) == C.indice(0x00FFFF)
assert d.layers.get("APAGADA").is_off() and d.layers.get("APAGADA").color == C.indice(0xFF0000)
assert d.layers.get("VERDE").color == C.indice(0x00FF00) and not d.layers.get("VERDE").is_off()
mods.poner("ingecad", "dwg", False)        # apagado: como viene
assert escrito("sin.dxf")[1](rgb) == 0
mods.poner("ingecad", "dwg", True)
print("ok guardado")

# ------------------------------------------------------------- 3. si el guardado falla, se devuelve igual
try:
    encoding.write_dwg_intermediate(doc, carpeta / "no_existe" / "x.dxf")
    raise SystemExit("tenía que fallar")
except OSError:
    pass
assert estado() == antes
print("ok falla")

# ------------------------------------------------------------- 4. tablas sin identificador
pares = lambda *p: "".join(f"{c:>3}\n{v}\n" for c, v in p)
texto = pares((0, "SECTION"), (2, "HEADER"), (9, "$ACADVER"), (1, "AC1018"), (0, "ENDSEC"),
              (0, "SECTION"), (2, "TABLES"),
              (0, "TABLE"), (2, "LAYER"), (70, 1), (0, "LAYER"), (100, "AcDbSymbolTableRecord"),
              (100, "AcDbLayerTableRecord"), (2, "2D-wall"), (70, 0), (62, 7), (6, "Continuous"),
              (0, "ENDTAB"), (0, "ENDSEC"),
              (0, "SECTION"), (2, "ENTITIES"), (0, "LINE"), (100, "AcDbEntity"), (8, "2D-wall"),
              (420, 0xFF0000), (100, "AcDbLine"), (10, 0), (20, 0), (30, 0), (11, 1), (21, 0), (31, 0),
              (0, "ENDSEC"), (0, "EOF"))
origen = carpeta / "sin_identificadores.dxf"
origen.write_text(texto)
abierto = Document.load(origen)
abierto.save_as(carpeta / "vuelta.dxf")
vuelta = ezdxf.readfile(carpeta / "vuelta.dxf")
assert "2D-wall" in vuelta.layers and len(vuelta.modelspace()) == 1
assert vuelta.modelspace()[0].dxf.true_color == 0xFF0000       # en DXF el RGB va entero
encoding.write_dwg_intermediate(abierto.doc, carpeta / "vuelta_dwg.dxf")
handles = [t._head.dxf.handle for t in vars(abierto.doc.tables).values() if hasattr(t, "_head")]
assert all(handles) and len(set(handles)) == len(handles)
assert C.completar_tablas(abierto.doc) == 0                    # una sola vez
assert C.completar_tablas(ezdxf.new("R2000")) == 0             # un dibujo sano no se toca
print("ok tablas")

# ------------------------------------------------------------- 5. la instalación
w, i = encoding.write_dwg_intermediate, Document.__init__
C.instalar()                               # instalar de nuevo no envuelve dos veces
assert encoding.write_dwg_intermediate is w and Document.__init__ is i
assert not hasattr(w._puente_original, "_puente_original")
print("TODO OK COLORES DWG")
