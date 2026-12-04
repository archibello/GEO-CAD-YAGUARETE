# Capítulo 2 — GeoCAD en IngeCAD

IngeCAD es la mesa de dibujo del puente. Con GeoCAD, además de dibujar con
precisión, **sabe dónde está en el mundo**, **conoce los datos** de cada
objeto y **se habla con QGIS y con Google Earth**. Y se comporta como
AutoCAD en lo que el usuario ya tiene en las manos.

## 2.1 Primeros pasos

### El menú y la barra GeoCAD Yaguareté

Todo lo de GeoCAD está en el menú **GeoCAD Yaguareté** y en su barra. Cada
función también es una **orden escrita** en la línea de comandos, en español
(las de inglés siguen andando: ENVIARQGIS o QGISEXPORT).

| Parte del menú | Qué tiene |
|---|---|
| Enviar la selección a QGIS como capas nuevas | el Puente hacia QGIS |
| **Datos** | tabla de atributos, consultas, temático, rótulos, objeto nuevo |
| **Puente** | conectar capas SIG, cambios pendientes, guardar, desconectar |
| **Sistema de coordenadas** | SISTEMAGEO y REPROYECTAR |
| **Importar / Exportar** | SHP y KML/KMZ |
| **Google Earth** | enviar a Google Earth, traer imagen de Google Earth, configurar captura y el manual de Google Earth (capítulo 3) |
| Herramientas de dibujo e imágenes | según los módulos prendidos |
| **Bloques, Impresión, Cotas** | bancos de herramientas |
| Módulos…, Administrar Herramientas…, Configuración común…, Actualizar, Diagnóstico | mantenimiento |
| **Manual de usuario (IngeCAD)…** (MANUALGEOCAD) | abre este capítulo en GitHub (desde la 3.76.0) |
| Acerca de… | la versión instalada |

![El menú GeoCAD Yaguareté en IngeCAD](imagenes/ingecad/ingecad_menu_geocad.webp)

### Módulos: prender sólo lo que se usa

**GeoCAD Yaguareté > Módulos…** (MODULOSGEOCAD). Cada casilla prende o apaga
una parte; lo apagado no aparece en ningún menú y **deja IngeCAD como
venía**. Los módulos marcados como «cambia el programa» (botón derecho,
selección, empalme…) cambian cómo se comporta IngeCAD: se eligen a
conciencia.

| Módulo | Para qué |
|---|---|
| Puente con QGIS | recibir y devolver capas de QGIS |
| Datos | tabla, consultas, temático, rótulos, formulario |
| Intercambio | sistema de coordenadas, importar y exportar SHP y KML |
| Botón derecho = Enter | termina la orden y repite la última (Ctrl + botón derecho: el menú) |
| Selección estilo AutoCAD | W, C, WP, CP, F, ALL, L, P, R, A, U… y FILTRO |
| Empalme, Chaflán, Partir en punto, Estirar, Igualar propiedades | edición como AutoCAD |
| Texto como AutoCAD | TEXTO / DT con altura y dirección por puntos |
| Poligonal por rumbos | RUMBOS / RB: distancia<ángulo desde un tramo base, como en QGIS |
| UNIR (J) con polígonos | como Combinar objetos espaciales de QGIS; con líneas, el UNIR de IngeCAD |
| Ángulos relativos | @d<ángulo como ángulo interior desde el tramo anterior |
| Agarres de vértices | escribir el punto, varios agarres, agregar o borrar vértices |
| Perpendicular y Apparent Intersection con guías | referencias con prolongación punteada |
| Teclado siempre a la línea de comandos | escribir sin hacer clic en ella |
| Bloques | BLOQUE mejorado y edición en el lugar |
| Imágenes georreferenciadas | GEORREF, INSERTARGEO, EXPORTARGEO, ASPECTOIMAGEN, LIMPIARPLANO, pegar capturas |
| Orden de dibujo | ALFRENTE, ALFONDO |
| Sombreado Custom | categoría Custom del HATCH, botón SOMBREADOCUSTOM |
| Espacio papel, Vista previa y plumas, Cotas | la lámina como AutoCAD |
| Tablas | PEGARTABLA |
| Pegar en el lugar | PEGARORIG (Ctrl+Alt+V) |
| Propiedades en masa | la paleta Properties con muchos objetos |
| Uniones de los grosores | esquinas en inglete con LWT |
| Control de los DWG | las falsas alarmas de LibreDWG, fuera |
| Google Earth | captura georreferenciada y mosaico |


![GeoCAD Yaguareté > Módulos… en IngeCAD](imagenes/ingecad/ingecad_modulos.webp)

**Administrar Herramientas…** arma la barra a gusto:
categorías propias y qué botón va en cada una.
Debajo de las categorías, los **bancos de respaldo** guardan todos los
botones de GeoCAD, uno por familia (Modos y ajustes, Dibujo, Edición,
Texto, Cotas, Bloques, Imágenes, Datos SIG y tablas, Coordenadas e
intercambio, Impresión, Google Earth y GeoCAD; los mismos nombres que en
QGIS). Se ven tres y el resto con la barra de desplazamiento; «Pasar a»
trae un botón a una categoría.

### Decirle al dibujo dónde está: SISTEMAGEO

**Para qué sirve:** que el dibujo sepa en qué sistema de coordenadas está
(por ejemplo, POSGAR 2007, faja 7). Sin eso no hay puente con QGIS ni con
Google Earth.

**Dónde está:** **GeoCAD Yaguareté > Sistema de coordenadas > Definir o
redefinir sistema de coordenadas…**, u orden **SISTEMAGEO**.

**Paso a paso:**

1. **SISTEMAGEO**.
2. Elegir el marco (POSGAR 2007, POSGAR 94, Campo Inchauspe…) y la faja, o
   buscar otro sistema.
3. **Aceptar.** No se mueve nada del dibujo: sólo se declara dónde está.

![SISTEMAGEO con el dibujo de la manzana 12 en POSGAR 2007, faja 6](imagenes/ingecad/ingecad_sistemageo.webp)

> ⚠ Si las coordenadas del dibujo dicen otra faja que la elegida, GeoCAD
> **avisa**: es el error que manda los trabajos a cientos de kilómetros.

Para **convertir** el dibujo a otro sistema (por ejemplo, de Campo Inchauspe
a POSGAR 2007): **REPROYECTAR**. Esa sí mueve todo, con PROJ; **U** lo
deshace.

## 2.2 El Puente con QGIS

El dato viaja entre los dos programas **conservando sus atributos**, y
GeoCAD cuida que no se pise nada.

### Recibir de QGIS

Desde QGIS se usa **Enviar a IngeCAD** (capítulo 1). En IngeCAD las capas
llegan con su geometría, sus rótulos y su simbología convertidos en textos y
colores del dibujo, y cada objeto **vinculado** a su registro de la tabla.

### Conectar capas SIG directamente

**Para qué sirve:** trabajar en IngeCAD sobre un SHP o un GeoPackage y
guardar los cambios en el mismo archivo, sin pasar por QGIS.

**Dónde está:** **GeoCAD Yaguareté > Puente**.

| Orden | Menú | Qué hace |
|---|---|---|
| **CONECTARSHP** | Conectar datos SIG (GPKG / SHP)… | trae la capa al dibujo, vinculada |
| **ESTADOSHP** | Cambios pendientes | qué se cambió y todavía no se guardó |
| **GUARDARSHP** | Guardar cambios de una capa… | escribe los cambios en el archivo |
| **DESCONECTARSHP** | Desconectar capa SIG | suelta el vínculo |

**Qué hace GeoCAD antes de escribir** — los datos nunca corren riesgo:

1. **Respaldo**: una copia .zip de la capa como estaba.
2. **Validación**: revisa que las geometrías sean correctas.
3. **Control de conflictos**: si el archivo cambió desde que se conectó
   (alguien lo editó en QGIS), avisa en vez de pisarlo.

### Devolver a QGIS

| Orden | Qué hace |
|---|---|
| **DEVOLVERQGIS** | devuelve a QGIS la capa con todos los cambios |
| **DEVOLVERSEL** | devuelve sólo lo seleccionado |
| **ENVIARQGIS** | manda lo seleccionado a QGIS como **capas nuevas** (lo dibujado que todavía no es capa) |

QGIS recibe el aviso por el **buzón común** y carga la capa. 🔁

### Práctica 2.A — Corregir un lindero sin perder la tabla

1. En QGIS, **Enviar a IngeCAD** la capa de parcelas de la manzana.
2. En IngeCAD, mover con **agarres** el vértice mal ubicado de una parcela
   hasta el mojón (referencia *Punto final*).
3. **ESTADOSHP**: aparece una parcela modificada.
4. **DEVOLVERQGIS**. En QGIS la parcela tiene la forma nueva y **la misma
   partida, titular y superficie registrada** en su tabla. Junto a la capa
   quedó el respaldo .zip.

## 2.3 Datos: la tabla dentro del dibujo

**Dónde está:** **GeoCAD Yaguareté > Datos** y la barra Datos.

| Orden | Menú | Para qué |
|---|---|---|
| **TABLASIG** | Tabla de atributos | ver la tabla; elegir renglones selecciona los objetos (y hace zoom si es uno) |
| **CONSULTASIG** | Consulta por atributos… | elegir objetos por sus datos («superficie > 1000») |
| **UBICACIONSIG** | Consulta por ubicación… | elegir los que están dentro de una zona dibujada, la tocan o quedan a cierta distancia |
| **TEMATICO** / **QUITARTEMATICO** | Temático… | pintar cada objeto según un campo |
| **ROTULOSIG** / **QUITARROTULOS** | Rótulos desde un campo… | rotular con el valor de un campo |
| **NUEVOSIG** | Objeto nuevo con formulario… | dibujar y llenar sus datos de una vez |
| **INFOSHP** | Atributos del objeto | ver los datos de un objeto |
| **ATRIBUTOSHP** | Editar atributo… | cambiar un dato |
| **CONFIGSIG** | Configuración común… | lo que comparten IngeCAD y QGIS |

![TABLASIG: la tabla de las 107 parcelas abajo a la derecha; elegir un renglón selecciona la parcela](imagenes/ingecad/ingecad_tablasig.webp)

### ROTULOSIG: rótulos prolijos de una vez

**Para qué sirve:** rotular cada parcela con su partida, lote o titular, sin
escribir uno por uno.

**Paso a paso:**

1. **ROTULOSIG** y elegir la capa y el **campo**.
2. Elegir la **posición**: el **epicentro** del polígono o el **centro
   visual**; el texto sigue el **eje más largo**.
3. Opciones:
   - **Encerrar en un círculo** (al estilo de TCIRCLE de AutoCAD).
   - **Todos con la altura del más chico**, para que el plano quede parejo.
   - **Conservar los rótulos anteriores**, para sumar otro campo sin borrar
     lo hecho.
4. **Aceptar.**

![La ventana de ROTULOSIG: campo LOTE, altura 2, con círculo](imagenes/ingecad/ingecad_rotulosig.webp)

**Qué tiene que pasar:** cada parcela con su rótulo adentro. Los que no
entran se achican en el mismo lugar; con círculo, los achicados llevan
círculos iguales.

![ROTULOSIG: rótulos con círculo en el epicentro de cada parcela](../imagenes/rotulosig_circulo.webp)

### Práctica 2.B — La manzana rotulada

Con la manzana traída con IMPORTARSHP (2.9) o enviada desde QGIS (Práctica
1.A):

1. **ROTULOSIG**, Enter sin elegir nada (toda la capa) → campo **LOTE**,
   altura **2**, **con círculo**. La línea de comandos dice «107 rótulo(s)
   de LOTE en la capa parcelas-ROTULOS».
2. **ROTULOSIG** otra vez → campo **PARTIDA**, conservar los anteriores.
3. **TEMATICO** → campo **USO**: cada parcela con el color de su uso.
4. **CONSULTASIG** → *SUP_M2 > 1000*: quedan elegidas las parcelas
   grandes (en la manzana 12, los lotes 001 a 004, de unos 1 250 m²).

![La manzana 12 rotulada con ROTULOSIG: cada lote en su círculo, a lo largo de su eje](imagenes/ingecad/ingecad_rotulos.webp)


## 2.4 Dibujar y editar como en AutoCAD

Quien viene de AutoCAD encuentra lo mismo, con los mismos nombres.

| Qué | Cómo |
|---|---|
| **Botón derecho = Enter** | termina la orden, acepta lo escrito, repite la última; Ctrl + botón derecho abre el menú. Se prende y apaga con **BOTONDERECHO**. |
| **Ángulos relativos** | **ANGREL**: en LÍNEA y POLILÍNEA, `@d<ángulo` es el ángulo interior desde el tramo anterior, antihorario (180 = recto), como se mide en el terreno. |
| **Rumbos** (RUMBOS / RB) | la poligonal de QGIS: tramo base A-B y cada tramo `distancia<ángulo` (interior o deflexión con **A**; también `30dI`/`30dD`, `N45d30'E` y `<<`); **M** polilínea o un objeto por tramo, **B** dibuja la base, **C** cierra, **H** deshace; largo y acumulado en la línea de comandos. |
| **Selección** | en cualquier «Designar objetos»: W, C, WP, CP, F, ALL, L, P, R, A, U y FI. **SEL** y **FILTRO** (FI) eligen por tipo, capa, color, medidas, textos y datos de QGIS. |
| **Empalme** (EMPALME / F) | también entre tramos de polilíneas, respetando el lado elegido. |
| **Chaflán** (CHAFLAN / CHA) | con **Ochava** por defecto (largo del bisel, ángulos iguales); Distancia, Ángulo, Polilínea, Múltiple. |
| **Partir en punto** (PARTEENPUNTO) | corta en un punto con referencias; muestra los dos pedazos antes del clic. |
| **Unir polígonos** (UNIR / J) | con dos o más polígonos (polilíneas cerradas, círculos), como en QGIS: los que se tocan quedan en uno, con los datos del de **mayor superficie**; se rellenan los huecos encerrados entre ellos (no los que ya tenía cada uno) y los grupos aislados quedan aparte. Al final pregunta «¿Quiere crear una capa nueva con el resultado? [Sí/No] <No>»: **No** o **Intro** lo deja en la misma capa (un solo U; en una capa de QGIS, al devolverla queda el registro del mayor y los demás se borran) y **Sí** en la capa «combinados de *capa*», en rojo (los datos viajan en cada objeto, como con IMPORTARSHP; la original y su SHP no se tocan). Las siguientes con **Sí** sobre la misma capa van a esa misma capa y a su tabla. Los arcos pasan a tramos. Con líneas, el UNIR de IngeCAD. |
| **Estirar** (ESTIRA / S) | con vista previa al instante. También estira los **sombreados** (cualquier patrón, también Custom): si la ventana de captura los toma enteros, se mueven enteros (con el origen de Custom); si toma una parte, se mueven sólo los vértices que caen adentro, también los de las islas, y un lado curvo sigue curvo. Quedan el patrón, el estilo, el fondo, el grosor y las islas; U lo deshace. Si una isla queda fuera del borde o el borde se cruza, avisa. La captura escrita (C o CP en «Designe objetos») sirve igual que la del ratón. |
| **Igualar propiedades** (IGUALARPROP / MA) | origen resaltado; cada destino cambia a la vista; R y U los devuelven. |
| **Texto** (TEXTO / DT) | 1.er punto ubica, 2.º da la altura, 3.º la dirección. |
| **Agarres** | con un agarre tomado se escribe el punto (`@dx,dy`, `@d<ang`, distancia); Mayús + clic toma varios; Ctrl + clic en el medio agrega un vértice; Supr borra. |
| **Referencias** | Mayús + botón derecho abre el menú; Perpendicular y Apparent Intersection con guía punteada. |
| **Teclado** | lo que se escribe va a la línea de comandos esté donde esté el foco. |
| **Orden de dibujo** | **ALFRENTE** y **ALFONDO**; AutoCAD lo respeta al abrir el DXF. Vale también en las hojas (espacio papel), en la vista previa, en el PDF y al imprimir: lo del modelo enviado al fondo (por ejemplo un sombreado) queda debajo de sus bordes dentro de cada ventana de la hoja. Lo impreso es igual a la pantalla: dentro de cada grupo (al fondo, normal, al frente) los sombreados y rellenos quedan debajo de las líneas, también dentro de los bloques (una ventana o una puerta dibujada con sólidos hechos al final ya no tapa sus líneas en la vista previa). Un bloque con su propio orden de dibujo sale en ese orden. |
| **Sombreado Custom** (H, o el botón **SOMBREADOCUSTOM**) | en la ventana Hatch, Category **Custom**: **Líneas** Ninguna (sólo el color de fondo), Simples (paralelas a la **Dirección**) o Dobles (paralelas y perpendiculares), con su **Separación** en unidades del dibujo y con punto decimal (0.15), pasando por el **Origen** (la **Dirección** se da sólo con dos puntos; el **Ángulo** gira las líneas respecto de ella, nunca respecto de la X del dibujo; 0 por defecto); **Elegir en el dibujo <** pide el origen y el segundo punto de la dirección (con referencias) y vuelve a la ventana. **Color** de las líneas, **Color de fondo** y **Grosor**. **Crear sombreados separados**: uno por área, cada uno con sus islas; sin tildar, todo en uno. Los arcos del borde quedan arcos. Se eligen de a uno con el cuadradito, como en AutoCAD, de dos maneras, con los botones del grupo **Contornos** de la ventana o en la línea de comandos: **Elegir islas** (I, con la que arranca): un clic en el espacio vacío suma ese espacio con sus islas, aunque toque un borde; **Elegir objetos** (O): un clic sobre el borde de una polilínea cerrada la suma como objeto (una abierta se toma cerrada). Al pasar por arriba se resalta suave la silueta de lo que tomaría el clic; lo elegido, más intenso y grueso; **H** (desHacer) quita el último y **Quitar contornos** (Q) muestra en rojo y quita el que se toque (Intro o **A** vuelve a sumar). Un clic **adentro** de algo abierto o mal cerrado lo toma como cerrado (une las puntas sueltas más cercanas; aunque esté en pedazos, cubre toda la superficie). El sombreado no tiene agarre en el centro (se mueve con MOVE), como un polígono. Cada lado de un sombreado tiene un agarre en el medio: arrastrarlo mueve el lado y Ctrl + clic agrega un vértice. **Guardar estilo...** deja lo elegido (sin origen ni dirección) con un nombre en la galería de Custom: un clic lo carga; botón derecho, Renombrar o Borrar. **TRIM** corta cualquier sombreado: el clic borra la parte donde se hizo y el resto queda con su diseño. **JOIN** (J) une los sombreados que se tocan si son del mismo estilo; con estilos distintos pregunta si se unen con el del de mayor superficie. Es un HATCH «Definido por el usuario» con fondo, como el de AutoCAD; el doble clic lo vuelve a abrir en Custom. |
| **Propiedades en masa** | Ctrl+1 con muchos objetos: cambiar todos a la vez, largo y área totales. |
| **Pegar en el lugar** | **PEGARORIG** (Ctrl+Alt+V): pega con sus mismas coordenadas, capa y color; también lo copiado en QGIS. Las capas que vienen de QGIS traen su color exacto; si después se les elige otro color en el panel Layers (o con -CAPA Color), queda el elegido. |

![RUMBOS en IngeCAD: tres lados de 10 m a 90°, 90° y 270° desde el lindero azul; el SCP queda en su esquina, sin girar ni moverse al origen de la poligonal](imagenes/ingecad/ingecad_rumbos.webp)

### Unir polígonos: de parcelas a manzanas

Con las parcelas de una zona elegidas (acá, 274 de la capa *Candelaria*),
**J** las une en manzanas: las que se tocan quedan en una, se tapan las
ranuras de la digitalización y cada manzana se queda con los datos de su
parcela mayor. Con **Sí** a «¿Quiere crear una capa nueva con el resultado?»
las 19 manzanas van a la capa «combinados de Candelaria», en rojo, y la
original no se toca.

![Antes: 274 parcelas de Candelaria elegidas en IngeCAD](imagenes/ingecad/ingecad_unir_poligonos_antes.webp)

![Después: 19 manzanas en la capa «combinados de Candelaria», en rojo](imagenes/ingecad/ingecad_unir_poligonos_despues.webp)

El mismo ejemplo en QGIS está en el capítulo de QGIS, y la presentación
completa en PDF, en el sitio: <https://geocadyaguarete.github.io/recursos/juntar_de_parcelas_a_manzanas.pdf>

### El Sombreado Custom, en imágenes

La categoría **Custom** aparece en la ventana Hatch de IngeCAD como una más:

![La ventana Sombreado de IngeCAD con la categoría Custom en la lista](imagenes/ingecad/ingecad_hatch_custom_categoria.webp)

![Custom elegida: líneas dobles, separación, origen, dirección y ángulo, color de fondo y grosor](imagenes/ingecad/ingecad_hatch_custom_ventana.webp)

**Elegir islas** toma el espacio vacío con sus islas, aunque toque un borde;
**Elegir objetos**, sólo el borde que se toca:

![Elegir islas en la ventana Hatch: un clic en el espacio vacío toma el área con sus islas](imagenes/ingecad/ingecad_hatch_custom_islas.webp)

![Las islas se reconocen a la distancia, aunque el cursor pase por encima de los polígonos](imagenes/ingecad/ingecad_hatch_custom_distancia.webp)

Después de hecho, el sombreado se edita como cualquier objeto:

![STRETCH sobre sombreados Custom: el de la ventana de captura se estira con su borde](imagenes/ingecad/ingecad_hatch_custom_stretch.webp)

![TRIM sobre un sombreado Custom: el clic borra la parte donde se hizo y el resto queda con su diseño](imagenes/ingecad/ingecad_hatch_custom_trim.webp)

### Práctica 2.C — Una parcela por rumbos y una ochava

1. **ANGREL** prendido. **POLILÍNEA** desde el mojón: el primer tramo con su
   rumbo; los siguientes con `@distancia<ángulo interior` de la mensura
   (por ejemplo `@40<90`: 40 m a escuadra con el tramo anterior).
2. **CHAFLAN** en la esquina sobre la calle: Ochava, largo **4 m**.
   Con la mensura en la mano también sirve **RUMBOS** (RB): clic en dos
   mojones del lindero conocido (el tramo base) y después cada tramo,
   `40<90`, `25.4<91d30'15"`…; **C** cierra la parcela.
3. **PARTEENPUNTO** en la intersección con la línea municipal.
4. **IGUALARPROP**: la parcela nueva toma capa y color de las vecinas.

## 2.5 Bloques

**Dónde está:** **GeoCAD Yaguareté > Bloques**.

- **BLOQUE**: los objetos se ven resaltados, el punto base se toma con
  referencias, con vista previa y confirmación.
- **INSERTAR**: el bloque sigue al cursor antes de ubicarlo.
- **Doble clic** sobre un bloque: se **edita en el lugar** (EDITARENSITIO),
  con **AGREGARABLOQUE**, **QUITARDEBLOQUE**, **GUARDARBLOQUE** o
  **DESCARTARBLOQUE**.
- **PUNTOBASEBLOQUE**: cambia el punto base sin mover lo dibujado.

## 2.6 Imágenes en el dibujo

### Formas de traer una imagen

| Orden | Para qué |
|---|---|
| **INSERTARGEO** | una imagen con archivo de mundo o GeoTIFF, **en su lugar** |
| **Ctrl+V** o **PEGARIMAGEN** | una captura de pantalla del portapapeles, con dos clics (esquinas inferiores) |
| **Arrastrar una imagen** desde el explorador (SOLTARIMAGEN) | soltarla sobre el dibujo: esquina inferior izquierda, un 2º punto que da el ancho (la escala; la imagen se ve estirándose) y al final el giro (con el cursor, escrito en grados o Enter = 0°); recién ahí queda. Esc no deja nada; U la quita; usa el archivo tal cual |
| **Traer imagen de Google Earth…** (CAPTURARGE) | la imagen de Google Earth, ya ubicada (capítulo 3) |
| **EXPORTARGEO** | guarda una copia con su archivo de mundo, que QGIS abre en su lugar |
| **ASPECTOIMAGEN** | fondo transparente, líneas en negativo o de un color, opacidad y contraste, limpiar manchas (el polvo del escaneo, cuidando los textos), con vista previa con zoom (en una copia: el original no se toca); **Fondo blanco** detrás de la imagen, en la capa FONDO_IMAGENES que se prende o se apaga; **Entregar imagen final…**: una imagen nueva, opaca y con fondo blanco, para la entrega |
| **LIMPIARPLANO** | limpia un plano antiguo escaneado: saca las manchas de humedad y los pliegues y deja los textos legibles (al doble de resolución, en gris). Clic en la imagen; si hay un sello o una firma tenue, dos esquinas alrededor (zona de sello, más suave; D quita la última); Enter. Copia «_limpio.png» junto al dibujo, en el mismo lugar: el original no se toca, U lo deshace |

### Tomar la imagen del marco

El marco de cada imagen se engancha con las referencias como en AutoCAD:
**Punto final** (esquinas), **Punto medio** (medio de cada lado),
**Inserción**, **Intersección**, **Cercano** y **Perpendicular**.

- **Ubicar**: DESPLAZA, punto base en una esquina del marco, segundo punto
  en el vértice del dibujo. La esquina queda exactamente ahí.
- **Escalar desde los extremos**: ESCALA con punto base en una esquina y
  Referencia de esquina a esquina del marco.
- **Girar o alinear**: GIRA con el punto base en una esquina del marco, o
  ALIGN con dos pares de puntos: la mueve, la gira y, si se quiere, la escala.
- **Recortar con los agarres** (en una copia): Ctrl en una esquina, en
  rectángulo; Ctrl en el medio de un lado, sólo ese lado; Alt + clic en un
  lado agrega una esquina. Hacia afuera, se vuelve a abrir.

![Referencia «Punto medio» sobre el marco de un plano escaneado y girado](../imagenes/imagen_marco_referencias.webp)

### LIMPIARPLANO: un plano viejo, legible con un clic

**Para qué sirve:** los planos antiguos llegan escaneados con manchas de
humedad, pliegues y papel gris. Subir el brillo o el contraste no alcanza:
un umbral parejo vuelve negras las manchas o borra los textos débiles.
LIMPIARPLANO mide cada trazo contra lo que lo rodea, así la tinta que pasa
por encima de una mancha también queda.

**Dónde está:** **GeoCAD Yaguareté > Limpiar plano antiguo escaneado** (también
en la barra), u orden **LIMPIARPLANO**.

**Paso a paso:**

1. **LIMPIARPLANO** y un clic en la imagen.
2. Si hay un sello o una firma tenue, dos esquinas alrededor: ahí limpia más
   suave (**D** quita la última zona).
3. **Enter**.

**Qué tiene que pasar:** al lado queda una copia «_limpio.png», en gris y al
doble de resolución, en el mismo lugar. El original no se toca; **U** lo
deshace.

![El mismo sector de un plano de mensura de 1958, antes y después de LIMPIARPLANO](imagenes/ingecad/limpiarplano_antes_despues.webp)

![El plano original y la copia limpia, uno al lado del otro en IngeCAD](imagenes/ingecad/ingecad_limpiarplano.webp)

### GEORREF: un plano escaneado en su lugar

**Para qué sirve:** llevar un plano escaneado o una foto a su lugar marcando
pares de puntos, como el Georreferenciador de QGIS.

**Dónde está:** **GeoCAD Yaguareté > Ajustar imagen con puntos de control**
u orden **GEORREF**.

**Paso a paso:**

1. **GEORREF** y designar **una** imagen.
2. Marcar los pares: **punto en la imagen** (un vértice, un mojón, un cruce
   de calles) y **punto de destino**, el mismo en el dibujo. Cada par es una
   flecha numerada; con los pares suficientes se ve punteado dónde va a
   quedar. **U** quita el último punto.

   ![GEORREF en marcha: cada par es una flecha numerada del plano a la parcela; el marco punteado muestra dónde va a quedar y la línea de comandos, el error medio](imagenes/ingecad/ingecad_georref_pares.webp)

3. **Enter** abre la **tabla de puntos**: residuo de cada par y **error
   medio**. Un par mal marcado salta a la vista: se apaga o se corrige.
   Cambiar el método vuelve a calcular los residuos: en el ejemplo, Helmert
   con cinco pares daba 3,64 m y Proyectiva con seis, 1,81 m (a escala
   1:5000, menos de medio milímetro sobre el papel del plano).

   ![La tabla de puntos: seis pares con su residuo, Proyectiva, error medio 1.813 y fondo transparente](imagenes/ingecad/ingecad_georref_tabla.webp)

4. Elegir el método y **Transformar**:

| Método | Pares mínimos | Cuándo |
|---|---|---|
| Lineal | 2 | mueve y escala X e Y por separado, sin girar |
| Helmert | 2 | mueve, gira y escala parejo (la más usada) |
| Polinómica 1, 2, 3 | 3, 6, 10 | afín; y planos con curvaturas o deformados |
| Thin Plate Spline | 3 | pasa exacto por cada punto (rubber sheet) |
| Proyectiva | 4 | fotos tomadas en perspectiva |

**Qué tiene que pasar:** el plano queda sobre las parcelas (con fondo
transparente si el método rehace la imagen). Los puntos quedan en un
**.points** que abre el Georreferenciador de QGIS, y QGIS abre la copia en su
lugar. Un solo **U** lo deja como estaba.

![El plano escaneado ya en su lugar, con fondo transparente: las parcelas caen sobre los lotes del plano](imagenes/ingecad/ingecad_georref_resultado.webp)

### ASPECTOIMAGEN: fondo transparente, líneas de un color

**Para qué sirve:** un plano escaneado tapa el dibujo con su papel blanco, y
su tinta negra se confunde con las líneas. Con el fondo transparente y las
líneas de un color, el plano queda debajo y el dibujo encima: las
diferencias con el parcelario actual saltan a la vista.

**Dónde está:** **GeoCAD Yaguareté > Aspecto de la imagen**, u orden
**ASPECTOIMAGEN**.

**Paso a paso:**

1. **ASPECTOIMAGEN** y un clic en la imagen.
2. **Fondo transparente**, y **Blanco que se borra**: se sube si el papel es
   amarillento o el escaneo quedó gris.
3. **Líneas** como están, en negativo o **de un color** (rojo, por ejemplo);
   **Opacidad** y **Contraste**; si hace falta, **Limpiar manchas** (marca en
   rojo lo que se borra).
4. Mirar la **vista previa** (con zoom) y **Aceptar**.

![La ventana Aspecto de la imagen: fondo transparente, blanco que se borra, líneas rojas, contraste y la vista previa del plano](imagenes/ingecad/ingecad_aspectoimagen.webp)

**Qué tiene que pasar:** el dibujo usa una copia PNG con su archivo de
mundo; el original no se toca y **U** lo deshace. Para la entrega,
**Entregar imagen final…** arma una imagen nueva, opaca y con fondo blanco;
**Volver al original** devuelve la imagen a su archivo.

![El mismo plano en rojo y sin papel: el parcelario se lee encima](imagenes/ingecad/ingecad_aspectoimagen_rojo.webp)

### Práctica 2.D — El plano viejo sobre la manzana

1. Traer el plano escaneado de 1980 (IMAGEATTACH, o Ctrl+V si es una
   captura) y llevarlo cerca tomándolo del marco.
2. **GEORREF**: cuatro pares en esquinas de manzana bien reconocibles.
3. En la tabla, **Helmert**: el error medio tiene que ser chico (decímetros).
   Si un par tiene un residuo grande, revisarlo.
4. **Transformar**, y **ASPECTOIMAGEN** → fondo transparente, líneas en
   rojo: se ven las diferencias con el parcelario actual.

## 2.7 Tablas

**PEGARTABLA**: pega lo copiado en una planilla (GenOffice, Calc, Excel) o
en la tabla de atributos de QGIS — reconoce de dónde viene — como **tabla**
con su formato (anchos, combinadas, colores, bordes), ubicada con dos puntos
que le dan la escala, en el modelo o en el papel; o como **dibujo y textos**
(la geometría de QGIS en su lugar, con rótulos).

## 2.8 La lámina: espacio papel, plumas y cotas

- **Espacio papel como AutoCAD**: la presentación respeta la escala de su
  configuración de página; con el dibujo en metros, una ventana a 1:100
  (1/100XP) muestra 100 m en 1000 mm y se imprime así.
- **Borrar o mover una ventana gráfica**: se elige por el borde y se borra con
  Supr o BORRA, también la que trae la presentación; se mueve con MOVE o con
  su agarre. Borrada o movida, no queda un «fantasma» en el lugar de antes (en
  IngeCAD solo el borde viejo la volvía a elegir y no se podía borrar).
- **Grilla de hoja (GRILLAHOJA)**: el botón de la barra Ventanas gráficas
  muestra una grilla milimetrada celeste, casi invisible, sobre la hoja (cada
  1, 5 y 10 mm de papel, cada medida con su grosor como en el papel
  milimetrado: la de 1 cm es la más marcada; las de 1 mm aparecen al
  acercarse). Es sólo de pantalla: no se
  imprime. Vale con la hoja en 1 mm = 1 o 0,001 unidades; si no lo está, el
  botón la pasa a mm y escala lo de la hoja (U lo deshace). La flechita elige
  la intensidad: Suave, Media (de fábrica) o Marcada.
- **VISTAPREVIA**: la presentación como sale impresa, con zoom e Imprimir.
- **PLUMAS**: la tabla de plumas .ctb como AutoCAD (color → color de
  impresión, grosor, tramado).
- **CREARCOTA**: un estilo de cota con escala del papel, letra, altura en mm
  de hoja y decimales («Acot-100-6mm»). Las cotas lineal, alineada y angular
  lo usan y caen en su capa.
- **Uniones de los grosores**: con LWT, las esquinas quedan en inglete.

## 2.9 Intercambio de archivos

| Orden | Para qué |
|---|---|
| **IMPORTARSHP** | uno o varios SHP, llevados al sistema del dibujo, con sus atributos en cada objeto |
| **RECUPERAR** | rescata lo que queda de un SHP dañado en una copia *nombre*\_recuperado, con un informe .txt de lo que se perdió; el original no se toca. Arranca sola cuando IMPORTARSHP no puede leer un SHP |
| **EXPORTARSHP** | por capa y tipo, o por tipo con un campo LAYER, en el sistema del dibujo u otro, con .prj |
| **IMPORTARKML** / **EXPORTARKML** | de y hacia Google Earth (capítulo 3); **Enviar a Google Earth…** (ABRIRGE) lo manda directo |
| **Control de los DWG** | al guardar en DWG, las falsas alarmas conocidas de LibreDWG se descartan y lo que queda se explica en español |

### Práctica 2.0 — Traer la manzana con IMPORTARSHP

1. En un dibujo nuevo, **IMPORTARSHP** y elegir `datos_ejemplo/parcelas.shp`.
2. En la ventana: como el dibujo no tiene sistema, dejar tildado **adoptar
   el del primer SHP**; **Tildar todas** las columnas (MANZANA, LOTE,
   PARTIDA, USO, SUP_M2); una capa por archivo.
3. **Importar.**

![IMPORTARSHP: el SHP en POSGAR 2007 faja 6, sus columnas y la capa](imagenes/ingecad/ingecad_importarshp.webp)

**Qué tiene que pasar:** la línea de comandos dice «Importado: 107
objeto(s) … El dibujo adoptó el sistema POSGAR 2007 / Argentina faja 6
(EPSG:5348)», y la tabla queda en TABLASIG, lista para ROTULOSIG.

**Si un SHP no se puede leer** (por ejemplo, el .shx o la .dbf tienen otras
mayúsculas en el nombre, hay basura entre los registros, falta el .shx o el
archivo quedó cortado), IMPORTARSHP ofrece **Recuperar e importar**: escribe
al lado *nombre*\_recuperado.shp con todo lo que se pudo rescatar y
*nombre*\_recuperado.txt con lo que se encontró y lo que se perdió, y lo
importa con los demás. Al terminar muestra el **Informe de RECUPERAR**:
cuántos se recuperaron, cuáles estaban sanos o vacíos y, de cada uno, lo
que se encontró y lo que se perdió, con **Abrir la carpeta**. El original
no se toca. Un archivo de **0 bytes** no
tiene nada adentro: sólo se avisa (suele pasar cuando una copia sale mal;
hay que buscar otra copia). **RECUPERAR** hace lo mismo sin importar, con
uno o varios archivos.

![Las 14 manzanas del ejemplo importadas en IngeCAD](imagenes/ingecad/ingecad_ventana.webp)


## 2.10 Mantener GeoCAD al día

- **GeoCAD Yaguareté > Actualizar GeoCAD Yaguareté (IngeCAD y QGIS)…**
  (ACTUALIZARGEOCAD): busca la versión nueva y la instala en los dos
  programas. Sólo ofrece versiones más nuevas que la instalada.
- **Aviso de versiones nuevas** (desde la 3.95.0): al abrir el primer dibujo,
  una vez por día, GeoCAD le pregunta a GitHub si hay una versión más nueva.
  Si la hay, avisa con sus cambios: **Actualizar ahora**, **Más tarde** (vuelve
  a avisar al otro día) o **No avisar de esta versión**. No se manda ningún
  dato; sin internet no pasa nada. Se apaga en **Configuración común…**
  («Avisar cuando haya una versión nueva en GitHub»).
- **Diagnóstico de GeoCAD Yaguareté en esta computadora**
  (DIAGNOSTICOGEOCAD): un informe para adjuntar si algo no anda.
- **Acerca de GEO-CAD-YAGUARETÉ…** (ACERCAGEOCAD): la versión instalada.
