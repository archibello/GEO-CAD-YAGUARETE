"""Orden de dibujo (3.16.0): Traer al frente / Enviar al fondo en la barra
GeoCAD, sobre la orden DRAWORDER de IngeCAD, para líneas, polilíneas,
sombreados, textos, cotas y bloques."""
import tmp_pruebas  # lo temporal de la prueba se borra al salir
import os, sys, tempfile, types
os.environ["HOME"] = tempfile.mkdtemp()
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pathlib import Path
from importlib import import_module
from core.commands import History
from core.document import Document
from core.plugins import load_plugin

lp = load_plugin(Path(__file__).resolve().parents[2] / "INGECAD" / "codigo" / "geocad", bundled=False)
assert lp.available, lp.reason
spec = lp.spec
orden = import_module("ingecad_plugin_geocad.orden")
barra = import_module("ingecad_plugin_geocad.barra")
yag = import_module("ingecad_plugin_geocad.yaguarete")
modulos = import_module("ingecad_plugin_geocad.modulos")

# -- el módulo, los botones y el menú
assert "orden" in {m.clave for m in modulos.CATALOGO["ingecad"]}
assert spec.commands["GEODRAWFRONT"] is orden.cmd_frente
assert spec.commands["GEODRAWBACK"] is orden.cmd_fondo
botones = [t.command for t in spec.toolbar]
i = botones.index("GEODRAWFRONT"); assert botones[i + 1] == "GEODRAWBACK", botones
assert all(t.icon and Path(t.icon).exists() for t in spec.toolbar if t.command.startswith("GEODRAW"))
assert i in barra.cortes(botones), "el orden de dibujo es un tema propio de la barra"
assert "GEODRAWFRONT" in yag.DESCRIPCIONES and "GEODRAWBACK" in yag.DESCRIPCIONES


def comandos_menu(items):
    for it in items:
        sub = getattr(it, "items", None)
        if sub:
            yield from comandos_menu(sub)
        elif getattr(it, "command", None):
            yield it.command


# 3.65.0: Drawing ya no está en el menú GeoCAD; sus órdenes van a los bancos
assert not {"GEODRAWFRONT", "GEODRAWBACK"} & set(comandos_menu(spec.menu))
assert {"GEODRAWFRONT", "GEODRAWBACK"} <= set(comandos_menu(import_module("ingecad_plugin_geocad").construir_spec(completo=True).menu))
import json
ui = json.loads((Path(lp.spec.i18n_dir) / "es" / "ui.json").read_text())
assert ui["Bring to front (DRAWORDER)"] == "Traer al frente (ALFRENTE)"
assert ui["Send to back (DRAWORDER)"] == "Enviar al fondo (ALFONDO)"

# -- con el módulo apagado no queda nada
est = modulos.estado("ingecad"); real = modulos.estado
modulos.estado = lambda prog: {**est, "orden": False}
try:
    apagado = import_module("ingecad_plugin_geocad").construir_spec(completo=True)
finally:
    modulos.estado = real
assert not any(t.command.startswith("GEODRAW") for t in apagado.toolbar)
assert "GEODRAWFRONT" not in apagado.commands
assert not {"GEODRAWFRONT", "GEODRAWBACK"} & set(comandos_menu(apagado.menu))

# -- los botones llaman a la orden de IngeCAD
from core.draworder import DrawOrderCommand, order_groups

doc = Document.new(); hist = History(doc); log = []
msp = doc.doc.modelspace()
linea = msp.add_line((0, 0), (10, 10))
poli = msp.add_lwpolyline([(0, 0), (10, 0), (10, 10)], close=True)
somb = msp.add_hatch(color=3); somb.paths.add_polyline_path([(0, 0), (10, 0), (10, 10), (0, 10)], is_closed=True)
somb.set_solid_fill(color=3)
texto = msp.add_text("ALFA", height=2.5, dxfattribs={"insert": (2, 2)})
mtexto = msp.add_mtext("BETA", dxfattribs={"insert": (4, 4), "char_height": 2.5})
doc.doc.blocks.new("B1").add_circle((0, 0), 1)
bloque = msp.add_blockref("B1", (5, 5))
todos = [linea, poli, somb, texto, mtexto, bloque]


class Ventana:
    """Hace lo que hace la ventana de IngeCAD (MainWindow._draworder)."""
    def __init__(self, elegidos):
        self.elegidos, self.document = elegidos, doc

    def _draworder(self, modo):
        hist.execute(DrawOrderCommand(self.elegidos, modo))


def ctx_con(host):
    return types.SimpleNamespace(host=host, echo=log.append)


g = lambda e: order_groups(msp).get(e.dxf.handle, 0)
orden.cmd_fondo(ctx_con(Ventana([somb, texto])))
assert g(somb) == -1 and g(texto) == -1 and g(linea) == 0, order_groups(msp)
orden.cmd_frente(ctx_con(Ventana([texto, mtexto, bloque, poli])))
assert g(texto) == g(mtexto) == g(bloque) == g(poli) == 1 and g(somb) == -1
hist.undo(); assert g(texto) == -1 and g(bloque) == 0 and g(poli) == 0
hist.undo(); assert order_groups(msp) == {}
orden.cmd_fondo(ctx_con(Ventana([somb]))); orden.cmd_frente(ctx_con(Ventana([texto, mtexto])))

# -- en pantalla: cada tipo cae en su grupo (fondo debajo de todo, frente encima)
try:
    import core.window_colors  # noqa: F401  (lee los colores con Qt)
except ImportError:                      # sin Qt: el fondo oscuro de siempre
    sys.modules["core.window_colors"] = types.SimpleNamespace(background=lambda espacio: "#212830")
from render.backend import TolerantFrontend, TolerantRenderContext, VertexBackend, frontend_config

backend = VertexBackend(0.01, order_groups(msp))
import inspect
config = (frontend_config(0.01, doc) if len(inspect.signature(frontend_config).parameters) > 1
          else frontend_config(0.01))        # IngeCAD 0.6.5: sin el documento
front = TolerantFrontend(TolerantRenderContext(doc.doc), backend, config)
front._host_document = doc
front.draw_entities(msp)
grupos = {}
for b in backend.buckets.values():
    for dueño in b.lines_owner + b.triangles_owner + b.points_owner:
        grupos.setdefault(dueño, set()).add(b.group)
assert grupos[somb.dxf.handle] == {-1}, grupos
assert grupos[texto.dxf.handle] == {1} and grupos[mtexto.dxf.handle] == {1}, grupos
assert grupos[linea.dxf.handle] == {0} and grupos[bloque.dxf.handle] == {0}, grupos

# -- 3.16.2: la pantalla pinta por grupos (fondo, normal, frente); antes las
# líneas quedaban siempre encima de rellenos y textos
from render import backend as RB, batches as RBA
# 3.20.1: IngeCAD 0.6.7 lo hace él mismo (lo tomó de GeoCAD) y llama
# _draw_images(..., group=g): el envoltorio viejo no aceptaba group= y cada
# cuadro fallaba, la vista quedaba sin pintar. Con IngeCAD que ya pinta por
# grupos no se envuelve nada, y lo que hubiera quedado envuelto se saca.
if orden.nativo(RBA):
    try:
        orden._envolver_imagenes(lambda *a: None)(None, None, None, group=0)
        raise AssertionError("el envoltorio viejo debía fallar con group=")
    except TypeError:
        pass
    sin_tocar = (RB.pack, RBA.pack, RBA.Batch.visible_runs)
    orden.instalar(); orden.instalar()
    assert (RB.pack, RBA.pack, RBA.Batch.visible_runs) == sin_tocar
    assert not hasattr(RBA.pack, "_puente_fabrica") and not hasattr(RBA.Batch.visible_runs, "_puente_original")
    # una versión anterior del plugin (actualizar sin reiniciar): se saca
    from ingecad_plugin_geocad.dibujo import envolver
    envolver(RBA.Batch, "visible_runs", orden._envolver_runs)
    RBA.pack = orden._envolver_pack(RBA.pack); RB.pack = orden._envolver_pack(RB.pack)
    orden.instalar()
    assert (RB.pack, RBA.pack, RBA.Batch.visible_runs) == sin_tocar
    # la escena de IngeCAD trae los grupos: fondo, normal y frente
    d2 = Document.new(); m2 = d2.doc.modelspace()
    roja = m2.add_line((0, 0), (10, 10), dxfattribs={"color": 1})
    s2 = m2.add_hatch(color=2); s2.paths.add_polyline_path([(2, 2), (8, 2), (8, 8), (2, 8)], is_closed=True)
    t2 = m2.add_text("ABC", height=2, dxfattribs={"insert": (3, 4), "color": 6})
    DrawOrderCommand([roja], "back").do(d2); DrawOrderCommand([t2], "front").do(d2)
    be = VertexBackend(0.01, order_groups(m2))
    fr = TolerantFrontend(TolerantRenderContext(d2.doc), be, frontend_config(0.01, d2))
    fr._host_document = d2
    fr.draw_entities(m2)
    sc = RB.pack(be.buckets, None)
    assert -1 in sc.lines.group_set() and 1 in sc.triangles.group_set(), (sc.lines.group_set(), sc.triangles.group_set())
    assert not hasattr(sc, "_geocad_cortes") or sc._geocad_cortes is None
else:
    orden.instalar(); orden.instalar()                       # una sola vez
    assert RB.pack._puente_fabrica is orden._envolver_pack and RBA.pack._puente_fabrica is orden._envolver_pack
    assert RBA.Batch.visible_runs._puente_original.__name__ == "visible_runs"
    assert not hasattr(RBA.Batch.visible_runs._puente_original, "_puente_original")

    d2 = Document.new(); m2 = d2.doc.modelspace()
    roja = m2.add_line((0, 0), (10, 10), dxfattribs={"color": 1})
    azul = m2.add_lwpolyline([(0, 10), (10, 0)], dxfattribs={"color": 5})
    gruesa = m2.add_line((0, 5), (10, 5), dxfattribs={"color": 4, "lineweight": 100})
    s2 = m2.add_hatch(color=2); s2.paths.add_polyline_path([(2, 2), (8, 2), (8, 8), (2, 8)], is_closed=True)
    t2 = m2.add_text("ABC", height=2, dxfattribs={"insert": (3, 4), "color": 6})
    nombre = {roja.dxf.handle: "roja", azul.dxf.handle: "azul", gruesa.dxf.handle: "gruesa",
              s2.dxf.handle: "sombreado", t2.dxf.handle: "texto"}


    def escena():
        be = VertexBackend(0.01, order_groups(m2))
        fr = TolerantFrontend(TolerantRenderContext(d2.doc), be, frontend_config(0.01, d2) if
                              len(inspect.signature(frontend_config).parameters) > 1 else frontend_config(0.01))
        fr._host_document = d2
        fr.draw_entities(m2)
        return RB.pack(be.buckets, None)


    class Nada:
        def bind(self): pass
        def release(self): pass
        def setUniformValue(self, *a): pass


    def pintado(sc):
        """El orden en que la pantalla pinta cada objeto (su primer trazo)."""
        llamadas = []
        tanda_de = {4: "triangles", 1: "lines", 0: "points"}
        gl = types.SimpleNamespace(glDrawArrays=lambda modo, a, n: llamadas.append((tanda_de[modo], a, n)))
        vp = types.SimpleNamespace(_scene=sc, _view_world_rect=lambda: (-1e9, -1e9, 1e9, 1e9),
                                   view=types.SimpleNamespace(scale=50.0), _program=Nada(), _loc_mvp=0,
                                   _scene_bufs={t: (Nada(), None, 0) for t in ("triangles", "lines", "points", "thick")})
        def thick(_vp, _gl, _mvp, _rect, _buf, parte):
            llamadas.extend(("thick", r.first, r.count) for r in parte.ranges)
        orden.pintar(vp, gl, None, sc._geocad_cortes, RBA.Batch.visible_runs._puente_original, thick)
        vistos = []
        for tanda, a, n in llamadas:
            for h, rangos in sc.handle_ranges.items():
                if h in nombre and nombre[h] not in vistos and any(
                        t == tanda and f < a + n and a < f + c for t, f, c in rangos):
                    vistos.append(nombre[h])
        return vistos


    def ordenar(ents, modo):
        DrawOrderCommand(ents, modo).do(d2)


    sc = escena(); assert sc._geocad_cortes is None, "sin orden: IngeCAD pinta como siempre"
    ordenar([roja, azul], "back")
    sc = escena(); p = pintado(sc); print("roja y azul al fondo:", p)
    assert set(p[:2]) == {"roja", "azul"} and p.index("sombreado") > 1 and p.index("texto") > 1, p
    ordenar([t2], "front")
    p = pintado(escena()); print("texto al frente:", p); assert p[-1] == "texto", p
    ordenar([s2], "front")
    p = pintado(escena()); print("sombreado al frente:", p)
    assert p.index("gruesa") < p.index("sombreado") and p.index("gruesa") < p.index("texto"), p
    ordenar([gruesa], "front")
    p = pintado(escena()); print("gruesa al frente:", p)
    assert p.index("sombreado") < p.index("gruesa") and p.index("texto") < p.index("gruesa"), p
    # todo lo dibujado se pinta una sola vez: ni falta ni sobra
    sc = escena(); total = {"triangles": 0, "lines": 0, "points": 0, "thick": 0}
    gl_cuenta = []
    vp_cuenta = types.SimpleNamespace(_scene=sc, _view_world_rect=lambda: (-1e9, -1e9, 1e9, 1e9),
        view=types.SimpleNamespace(scale=50.0), _program=Nada(), _loc_mvp=0,
        _scene_bufs={t: (Nada(), None, 0) for t in total})
    orden.pintar(vp_cuenta, types.SimpleNamespace(glDrawArrays=lambda m, a, n: gl_cuenta.append((m, n))), None,
                 sc._geocad_cortes, RBA.Batch.visible_runs._puente_original,
                 lambda _v, _g, _m, _r, _b, parte: gl_cuenta.extend(("k", r.count) for r in parte.ranges))
    for modo, tanda in ((4, "triangles"), (1, "lines"), (0, "points")):
        assert sum(n for m, n in gl_cuenta if m == modo) == sum(n for _a, n in RBA.Batch.visible_runs._puente_original(
            getattr(sc, tanda), (-1e9, -1e9, 1e9, 1e9), 50.0, 2.0)), tanda
    assert sum(n for m, n in gl_cuenta if m == "k") == sum(r.count for r in sc.thick.ranges)
    # ya pintadas por grupos, IngeCAD no las vuelve a pintar (y el cuadro siguiente sí)
    orden._pintadas.update({id(sc.lines)})
    assert sc.lines.visible_runs((-1e9, -1e9, 1e9, 1e9), 50.0, 2.0) == []
    orden._pintadas.clear(); assert sc.lines.visible_runs((-1e9, -1e9, 1e9, 1e9), 50.0, 2.0)
    # con el módulo apagado, la escena sale sin cortes
    modulos.estado = lambda prog: {**est, "orden": False}
    try:
        assert escena()._geocad_cortes is None
    finally:
        modulos.estado = real

# -- el DXF lleva la tabla de orden para AutoCAD
salida = Path(tempfile.mkdtemp()) / "orden.dxf"
doc.doc.saveas(salida)
import ezdxf
otra = ezdxf.readfile(salida).modelspace()
tabla = dict(otra.get_redraw_order())
assert int(tabla[somb.dxf.handle], 16) < int(linea.dxf.handle, 16) < int(tabla[texto.dxf.handle], 16)

# -- 3.16.1: al terminar, la pantalla regenerada también cuando la orden pide
# los objetos (la DRAWORDER de IngeCAD sólo refresca lo tocado, sin regen)
class Herramienta:
    name = "DRAWORDER"
    def __init__(self): self.mode, self.aplicada = None, []
    def _apply(self, modo): self.aplicada.append(modo)


class VentanaQuePide:
    """MainWindow._draworder sin nada elegido: arranca la orden y fija el modo."""
    def __init__(self):
        self.tools, self.regens = types.SimpleNamespace(tool=None), 0
    def regen_in_memory(self): self.regens += 1
    def _draworder(self, modo):
        self.tools.tool = Herramienta(); self.tools.tool.mode = modo
    def _invoke_command(self, nombre):
        assert nombre == "DRAWORDER"; self.tools.tool = Herramienta()


v = VentanaQuePide(); orden.cmd_fondo(ctx_con(v))
assert v.regens == 0, "todavía no eligió nada"
v.tools.tool._apply("back"); assert v.tools.tool.aplicada == ["back"] and v.regens == 1
otra_vez = Herramienta(); v.tools.tool = otra_vez       # el Draw Order propio de IngeCAD
otra_vez._apply("front"); assert v.regens == 1, "no se toca la orden de IngeCAD"
v = VentanaQuePide(); v._draworder = None               # IngeCAD sin el atajo
orden.cmd_frente(ctx_con(v)); v.tools.tool._apply("front"); assert v.regens == 1
v = VentanaQuePide(); v.tools.tool = types.SimpleNamespace(name="LINE", _apply=lambda m: None)
v._draworder = lambda modo: None                        # con elegidos: IngeCAD ya regeneró
orden.cmd_frente(ctx_con(v)); v.tools.tool._apply("x"); assert v.regens == 0

# -- sin el atajo de la ventana: la orden DRAWORDER; sin ventana, el aviso
llamadas = []
orden.cmd_frente(ctx_con(types.SimpleNamespace(_invoke_command=llamadas.append)))
assert llamadas == ["DRAWORDER"], llamadas
log.clear(); orden.cmd_fondo(ctx_con(None)); assert "0.6.5" in log[0], log

# ---- hojas e impresión (3.102.1, Fernando: «en el espacio papel, las líneas del
# Hatch permanecen sobre las polilíneas del contorno, por más que el orden es que
# estén por detrás»; «en la vista previa es mucho más notorio») ----------------
import ezdxf
from core import draworder
from ezdxf.addons.drawing import pipeline, Frontend, RenderContext
from ezdxf.addons.drawing.recorder import Recorder
d3 = Document.new(); m3 = d3.doc.modelspace()
borde = m3.add_lwpolyline([(0, 0), (10, 0), (10, 10), (0, 10)], close=True,
                          dxfattribs={"const_width": 0.5, "color": 7})
relleno = m3.add_hatch(color=8)                       # creado DESPUÉS de su borde
relleno.paths.add_polyline_path([(0, 0), (10, 0), (10, 10), (0, 10)], is_closed=True)
relleno.set_pattern_fill("ANSI31", scale=0.5)
DrawOrderCommand([relleno], "back").do(d3)            # y enviado al fondo
hoja = d3.doc.layouts.new("Hoja")
vp = hoja.add_viewport(center=(100, 100), size=(100, 100), view_center_point=(5, 5), view_height=12)
vp.dxf.status = 2                                      # 1 es la de la hoja misma: ezdxf no la dibuja
# 1) la hoja en pantalla: el grupo del modelo cuenta (antes, todo en «normal»)
assert draworder.order_groups(hoja).get(relleno.dxf.handle) == -1, draworder.order_groups(hoja)
assert draworder.order_groups(m3).get(relleno.dxf.handle) == -1        # el modelo, como siempre
# 2) vista previa / PDF: la ventana recorre el modelo en el orden de dibujo
lista = list(pipeline.filter_vp_entities(m3, vp.get_modelspace_limits()))
assert lista.index(relleno) < lista.index(borde), [e.dxftype() for e in lista]


def orden_pintado(layout):
    """En qué orden pinta ezdxf (lo mismo que hace la vista previa y el PDF)."""
    vistos = []

    class F(Frontend):
        def draw_entity(self, entity, properties):
            if entity.dxf.handle in (borde.dxf.handle, relleno.dxf.handle):
                vistos.append(entity.dxftype())
            return super().draw_entity(entity, properties)
    F(RenderContext(d3.doc), Recorder()).draw_layout(layout)
    return vistos


assert orden_pintado(hoja) == ["HATCH", "LWPOLYLINE"], orden_pintado(hoja)
# 3) apagado el módulo, como viene ezdxf (por orden de creación) e IngeCAD
modulos.poner("ingecad", "orden", False)
assert orden_pintado(hoja) == ["LWPOLYLINE", "HATCH"]
assert relleno.dxf.handle not in draworder.order_groups(hoja)
modulos.poner("ingecad", "orden", True)
# sin tabla de orden, como vienen
assert orden.en_orden_de_dibujo(ezdxf.new().modelspace(), [borde, relleno]) == [borde, relleno]
print("ok hojas e impresión: el orden de dibujo del modelo también en las ventanas de la hoja")

# ---- impresión igual a la pantalla (3.102.3, Fernando: el bloque «Ventana» con
# sus líneas en pantalla y tapadas por el sombreado en la vista previa;
# «Sí, igualalo») --------------------------------------------------------------
d4 = Document.new(); doc4 = d4.doc; m4 = doc4.modelspace()
CUADRO = [(0, 0), (10, 0), (10, 2), (0, 2)]
blk = doc4.blocks.new("Ventana")
blk.add_line((0, 1), (10, 1), dxfattribs={"color": 250})           # línea primero
fondo_b = blk.add_hatch(color=7); fondo_b.paths.add_polyline_path(CUADRO, is_closed=True)
fondo_b.set_solid_fill(color=7)                                     # sólido al final
m4.add_blockref("Ventana", (0, 0))
linea_m = m4.add_line((0, 5), (10, 5))                              # modelo: línea
tapa_m = m4.add_hatch(color=3); tapa_m.paths.add_polyline_path([(0, 4), (10, 4), (10, 6), (0, 6)], is_closed=True)
tapa_m.set_solid_fill(color=3)                                      # y un sólido después
h4 = doc4.layouts.new("Hoja")
borde_h = h4.add_lwpolyline([(0, 0), (50, 0), (50, 50)], dxfattribs={"color": 1})
sol_h = h4.add_hatch(color=2); sol_h.paths.add_polyline_path([(0, 0), (50, 0), (50, 50), (0, 50)], is_closed=True)
sol_h.set_solid_fill(color=2)
vp4 = h4.add_viewport(center=(100, 100), size=(100, 100), view_center_point=(5, 3), view_height=12)
vp4.dxf.status = 2


def pintado4(layout):
    """Tipo y color de cada objeto en el orden en que lo pinta ezdxf."""
    vistos = []

    class F(Frontend):
        def draw_entity(self, entity, properties):
            if entity.dxftype() in ("LINE", "HATCH", "LWPOLYLINE"):
                vistos.append((entity.dxftype(), entity.dxf.color))
            return super().draw_entity(entity, properties)
    F(RenderContext(doc4), Recorder()).draw_layout(layout)
    return vistos


p = pintado4(h4)
# 1) en el bloque, el sólido (último creado) debajo de la línea
assert p.index(("HATCH", 7)) < p.index(("LINE", 250)), p
# 2) en el modelo que muestra la ventana, también
assert p.index(("HATCH", 3)) < p.index(("LINE", 256)), p
# 3) lo dibujado sobre la hoja misma, también
assert p.index(("HATCH", 2)) < p.index(("LWPOLYLINE", 1)), p
# 4) un sombreado TRAÍDO AL FRENTE sigue encima de las líneas normales
DrawOrderCommand([tapa_m], "front").do(d4)
p = pintado4(h4); assert p.index(("HATCH", 3)) > p.index(("LINE", 256)), p
DrawOrderCommand([tapa_m], "back").do(d4)
p = pintado4(h4); assert p.index(("HATCH", 3)) < p.index(("LINE", 256)), p
# 5) un bloque con tabla de orden propia sale en ese orden (como AutoCAD)
blk.set_redraw_order([(fondo_b.dxf.handle, "FFFFFF")])             # el sólido arriba de todo
p = pintado4(h4); assert p.index(("HATCH", 7)) > p.index(("LINE", 250)), p
blk.set_redraw_order([])
# 6) fuera del pintado (EXPLODE, medidas), el bloque en su orden de creación
ins = m4.query("INSERT")[0]
assert [e.dxftype() for e in ins.virtual_entities()] == ["LINE", "HATCH"]
# 7) apagado el módulo, como viene ezdxf: el sólido tapa la línea
modulos.poner("ingecad", "orden", False)
p = pintado4(h4)
assert p.index(("HATCH", 7)) > p.index(("LINE", 250)), p
assert p.index(("HATCH", 2)) > p.index(("LWPOLYLINE", 1)), p
modulos.poner("ingecad", "orden", True)
# 8) la regla sola: grupo, después relleno debajo, después orden de dibujo
assert orden.como_en_pantalla(ezdxf.new().modelspace(), []) == []
assert orden.como_en_pantalla(m4, [linea_m, tapa_m]) == [tapa_m, linea_m]
print("ok impresión igual a la pantalla: rellenos debajo de las líneas en ventanas, hojas y bloques")

print("TODO OK orden de dibujo")
