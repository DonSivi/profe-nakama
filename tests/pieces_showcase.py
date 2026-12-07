"""The showcase decks of the slide pieces (scripts/pptx_pieces.py; creator, 2026-12-01 and 2026-12-02; odd task
presentacion-consumo, S4b, T5d), built by a program with no AI. Two decks, each a small lesson with its own design:

- «sistema»: system fonts only, chosen from the census of the computer's fonts (scripts/font_census.py) and copied into
  the deck's fonts folder as nami does: Bodoni 72 (a printer's typeface, for a lesson on the printing press) and
  Galvji (a clear sans serif for the text). Built only where the census lists both (macOS).
- «descargadas»: fonts downloaded from Google Fonts (tests/fixtures/showcase-fonts): Bricolage Grotesque ExtraBold
  and Atkinson Hyperlegible, for a lesson on volcanoes. Built on every computer.

Every piece appears, at its shortest and its longest texts, in compositions that change from slide to slide: no
recipe of title, text, figure and closing (creator: «esa receta de titulo, texto, figura y cierre me tiene enfermo»);
a closing only where the slide needs one, each time in another place and style; no final period in any sentence
(creator: «el punto final es totalmente innecesario»). tests/test_pptx_pieces.py builds both and runs the delivery
gate's checks on them; run directly, it writes them for the creator to look at:

  <the plugin's Python> tests/pieces_showcase.py <output folder>
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugins" / "profe-nakama" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

DOWNLOADED = ROOT / "tests" / "fixtures" / "showcase-fonts"
ICONS = ROOT / "tests" / "fixtures" / "showcase-icons" / "lucide"     # a few Lucide icons (ISC licence)
FOOT = 720 - 24     # where the content ends, as a slide fills its space (pptx_engine.FOOT_MARGIN)
X, W = 72, 1136     # the content's left edge and width
SYSTEM_FAMILIES = ("Bodoni 72", "Galvji")


def system_fonts(fonts):
    """Copy the system deck's families from the census into `fonts`; their build() entries, or None when this
    computer's census does not list both."""
    import font_census
    entries = []
    for family in SYSTEM_FAMILIES:
        specs = font_census.copy(family, None, fonts)
        if specs is None:
            return None
        for typeface, slots in sorted(specs.items()):
            entries.append((typeface,) + tuple(slots.get(s) for s in ("regular", "bold", "italic", "bolditalic")))
    return entries


def _grain(im, rnd, amount):
    """Fine grain, so an invented picture has the detail of a photo (sharpness and resolution checks)."""
    px = im.load()
    w, h = im.size
    for _ in range(w * h // 6):
        x, y = rnd.randrange(w), rnd.randrange(h)
        r, g, b = px[x, y]
        d = rnd.randint(-amount, amount)
        px[x, y] = (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)))


def _press_image(path, face):
    """An invented picture for the printing lesson: metal type letters, inked in black and red, on paper."""
    from PIL import Image, ImageDraw
    import font_files
    rnd = random.Random(11)
    im = Image.new("RGB", (1800, 1350), (236, 228, 214))
    d = ImageDraw.Draw(im)
    for _ in range(90):
        size = rnd.randrange(90, 420)
        font = font_files.open_font(face, size)
        ink = (200, 16, 46) if rnd.random() < 0.25 else (rnd.randrange(20, 50),) * 3
        d.text((rnd.randrange(-100, 1700), rnd.randrange(-150, 1250)), rnd.choice("AaBbGgQqRrÑñ&"), font=font,
               fill=ink)
    _grain(im, rnd, 18)
    im.save(path, quality=90)


def _volcano_image(path):
    """An invented picture for the volcano lesson: layered ridges under a dusk sky, a cone with its glow."""
    from PIL import Image, ImageDraw
    rnd = random.Random(5)
    w, h = 1800, 1350
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(40 + 180 * t), int(30 + 60 * t), int(60 - 20 * t)))
    d.polygon([(450, 1350), (860, 420), (940, 420), (1400, 1350)], fill=(46, 36, 34))
    d.ellipse([820, 330, 980, 470], fill=(249, 115, 22))
    for k, tone in enumerate([(70, 52, 48), (52, 40, 38), (30, 24, 23)]):
        base = 900 + k * 150
        pts = [(0, h)] + [(x, base - int(120 * rnd.random())) for x in range(0, w + 120, 120)] + [(w, h)]
        d.polygon(pts, fill=tone)
    for _ in range(900):
        x, y = rnd.randrange(w), rnd.randrange(h // 2)
        d.point((x, y), fill=(255, 240, 220))
    for _ in range(5000):
        x, y, s = rnd.randrange(w), rnd.randrange(900, h), rnd.randrange(2, 9)
        tone = rnd.randrange(15, 110)
        d.ellipse([x, y, x + s, y + s * 0.7], fill=(tone, int(tone * 0.8), int(tone * 0.75)))
    _grain(im, rnd, 30)
    im.save(path, quality=90)


def stain(x, y, seed):
    """A red ink stain on the paper around (x, y): a sharper core and two softer rings, each its own shape."""
    return ("f", "FBF8F2", [(x, y, 190, "C8102E", 0.07, 40, seed), (x + 30, y - 20, 120, "C8102E", 0.09, 18, seed + 10),
                            (x - 10, y + 10, 60, "C8102E", 0.10, 6, seed + 20)])


def ink_corner(cx, cy):
    """Black ink with grain only around one corner (cx, cy in thousandths of the slide), fading into the solid."""
    return ("n", "161414", 0.09, ("r", [(0, 1), (45, 0)], (cx, cy, cx, cy)))


def ash(where):
    """Dark basalt with grain only where `where` says (a ramp of strengths), fading into the solid."""
    return ("n", "1C1917", 0.08, where)


# ---------------------------------------------------------------------------------------------- «sistema» (imprenta)
def press_design(p):
    tokens = dict(title_font="Bodoni 72", title_bold_font="Bodoni 72", body_font="Galvji", body_bold_font="Galvji",
                  ink="1A1A1A", soft_ink="3A3A3A", accent="C8102E", light="FBF8F2", photo_frame="1A1A1A",
                  palette=["EFE6D6", "1A1A1A"], content_size=20,
                  # the printed page is clean: a solid warm paper with one red ink stain, a shape of its own with a
                  # sharper core and softer rings, that moves from slide to slide as if each sheet came out of the
                  # press stained in another place (creator: «la mancha debe verse radial, o deforme, o con formas
                  # libres extrañas … deberia moverse dependiendo del tipo de diapositiva»)
                  background="FBF8F2",
                  backgrounds={"portada": stain(330, 560, 1), "contenido": [stain(1150, 110, 2), stain(90, 650, 3),
                                                                            stain(1170, 630, 4)],
                               "despedida": stain(1000, 360, 5)},
                  # ink drying on the sheet: black with grain only in one corner, fading into the solid; the corner
                  # changes between the section slides and the content slides
                  inverted={"background": "161414",
                            "backgrounds": {"seccion": ink_corner(100000, 100000),
                                            "contenido": [ink_corner(0, 0), ink_corner(100000, 0)]},
                            "ink": "F3EDE2", "soft_ink": "E7DFD0", "light": "1A1A1A"})
    looks = dict(papel=lambda: p.look(fill="EFE6D6", r=2, kind="rect", edge=("left", "C8102E", 6),
                                      title_ink="C8102E"),
                 tinta=lambda: p.look(fill="1A1A1A", ink="F3EDE2", title_ink="FFFFFF", r=2, kind="rect"),
                 filete=lambda: p.look(line=("C8102E", 2.5, None), fill="FFFFFF", r=0, kind="rect", ink="3A3A3A",
                                        title_ink="1A1A1A"))
    return tokens, looks


def press_builders(p, e, lk):
    def cover(sl, c):
        e.photo(sl, sl.sh, "imprenta", 860, 0, 420, 720, r=0, pad=0, bezel=False, shadow=None,
                alt="Imagen inventada para la muestra: tipos de metal entintados")
        sl.title(c["titulo"], y=250, w=700, sizes=(54, 44))
        e.text(sl.sh, X, 420, 700, [e.body("De los tipos móviles a la página que hoy leemos", color=e.D.accent)],
               anchor="t", name="Subtítulo")

    def changes(sl, c):
        # three cards and, set apart in another card type, the closing idea as the fourth
        sl.title(c["titulo"])
        made, _ = p.cards(sl, c["items"], X, 150, W, lk["papel"], h=FOOT - 150, last=lk["tinta"])
        for g in made:
            sl.click(g)

    def composing(sl, c):
        # two paragraphs explain, the steps finish the idea: no closing
        sl.title(c["titulo"])
        t1, h1 = e.text(sl.sh, X, 132, 540, [e.body(c["parrafos"][0])], anchor="t", name="Explicación 1")
        t2, _ = e.text(sl.sh, X + 596, 132, 540, [e.body(c["parrafos"][1])], anchor="t", name="Explicación 2")
        made, _ = p.steps(sl, c["items"], X, 420, W, disc=128)
        e.spread([[t1, t2], [s for stage in made for s in stage if s is not None]])
        for stage in made:
            sl.click(*stage)

    def one_press(sl, c):
        # the picture large on the left, the figure in a card on the right, the text under the figure
        sl.title(c["titulo"], x=640, w=568)
        e.photo(sl, sl.sh, "imprenta", 0, 0, 576, 720, r=0, pad=0, bezel=False, shadow=None,
                alt="Imagen inventada para la muestra: tipos de metal entintados")
        fig, h = p.figure(sl, c["value"], c["label"], 640, 200, 568, size=96)
        tb, _ = e.text(sl.sh, 640, 200 + h + 36, 568, [e.body(t, after=12) for t in c["parrafos"]], anchor="t",
                       name="Explicación")
        e.spread([[fig], [tb]])
        sl.click(fig)

    def section(sl, c):
        sl.title(c["titulo"], y=290, sizes=(48, 40))

    def cause(sl, c):
        # cause and effect one above the other on the right, the explanation as a column on the left
        sl.title(c["titulo"])
        e.text(sl.sh, X, 150, 500, [e.body(t, after=14) for t in c["parrafos"]], anchor="t", name="Explicación")
        a = p.cards(sl, [c["items"][0]], 620, 150, 588, lk["filete"], h=200)[0][0]
        b = p.cards(sl, [c["items"][1]], 620, FOOT - 200, 588, lk["filete"], h=200)[0][0]
        arrow = p.link(sl, a, b)
        sl.click(a)
        sl.click(arrow, b)

    def columns(sl, c):
        # the text in two columns and the closing as a third column, in the accent
        sl.title(c["titulo"])
        cw = (W - 2 * 40) / 3
        for k, t in enumerate(c["columnas"]):
            e.text(sl.sh, X + k * (cw + 40), 150, cw, [e.body(x, after=14) for x in t], anchor="t",
                   name=f"Columna {k + 1}")
        g = e.group(sl.sh, "Cierre")
        x3 = X + 2 * (cw + 40)
        e.box(g.shapes, x3, 150, cw, FOOT - 150, "rect", fill=e.D.accent, name="Cierre: fondo")
        e.text(g.shapes, x3 + 28, 150, cw - 56, [e.body(c["cierre"], color="FFFFFF", bold=True)], h=FOOT - 150,
               anchor="m", name="Cierre: texto")
        sl.click(g)

    def spread(sl, c):
        # a figure without a card, its long label centred under it, over the whole slide
        sl.title(c["titulo"])
        fig, h = p.figure(sl, c["value"], c["label"], 140, 130, 1000, size=96)
        sl.click(fig)
        stages = e.timeline(sl.sh, c["fechas"], x=X, y=130 + h + 60, w=W)
        e.spread([[fig], [s for stage in stages for s in stage if s is not None]])
        for stage in stages:
            sl.click(*stage)

    def closing(sl, c):
        sl.title(c["titulo"], y=290, sizes=(54, 44))

    return dict(portada=cover, cambios=changes, componer=composing, prensa=one_press, seccion=section,
                causa=cause, columnas=columns, ciudades=spread, despedida=closing)


def press_storyboard():
    one = dict(tipo="contenido", ra=1)
    return [
        dict(key="portada", tipo="portada", titulo="La imprenta cambia el mundo"),
        dict(one, key="cambios", titulo="Lo que cambió con la imprenta", pasos=["auto", "clic", "clic", "clic"],
             recursos=["tarjetas:papel"],
             items=[{"titulo": "Libros más baratos", "icono": "coins",
                     "texto": "Una copia ya no cuesta meses de trabajo. Más familias pueden tener uno"},
                    {"titulo": "Ideas que viajan", "icono": "globe",
                     "texto": "El mismo texto llega lejos en semanas y se discute en muchos lugares"},
                    {"titulo": "Lenguas que se fijan", "icono": "languages",
                     "texto": "Los impresores eligen cómo escribir cada palabra y la ortografía se unifica"},
                    {"titulo": "En resumen", "icono": "book-open",
                     "texto": "Leer deja de ser un privilegio de unos pocos: se vuelve una puerta abierta"}]),
        dict(one, key="componer", titulo="Cómo se componía una página", pasos=["auto", "clic", "clic", "clic"], recursos=["pasos"],
             parrafos=["El cajista tomaba letra por letra de una caja de madera, cada una en su compartimento, y "
                       "las alineaba al revés, como en un espejo, dentro de un componedor",
                       "Una página entera podía llevar horas de trabajo. Después se entintaba y se prensaba sobre el "
                       "papel húmedo, y salían cientos de copias iguales en un solo día"],
             items=["Elegir los tipos", "Armar la línea", "Entintar", "Prensar"]),
        dict(one, key="prensa", titulo="Una sola prensa", pasos=["auto"], recursos=["cifra", "imagen"],
             value="3.600", label="páginas por día hacia el año 1500",
             parrafos=["Un copista tardaba semanas en terminar un solo libro",
                       "Con la prensa, un taller pequeño imprimía en un día lo que antes llevaba años"]),
        dict(key="seccion", tipo="seccion", titulo="La letra se vuelve un oficio", numero=2, fondo="invertido"),
        dict(one, key="causa", titulo="De un invento a un idioma común", pasos=["auto", "clic"], fondo="invertido",
             recursos=["tarjetas:filete", "flechas"],
             parrafos=["Antes, cada copia hecha a mano tenía sus propias variaciones: palabras escritas de otra "
                       "manera, abreviaturas, errores del copista",
                       "Con los tipos de metal, cada letra se repetía idéntica miles de veces, y los lectores de "
                       "lugares distantes empezaron a ver las palabras escritas igual",
                       "Así nació la idea de una forma correcta de escribir, que hoy llamamos ortografía"],
             items=[{"titulo": "Causa", "texto": "Tipos móviles de metal que se funden en serie y se usan una y "
                                                  "otra vez"},
                    {"titulo": "Efecto", "texto": "Miles de libros idénticos que fijan una misma manera de escribir"}]),
        dict(one, key="columnas", titulo="El diseño de la letra", pasos=["auto"], recursos=["columnas"],
             columnas=[["Giambattista Bodoni dibujó letras de trazos muy finos junto a trazos gruesos, pensadas "
                        "para el papel liso de su época",
                        "Trabajaba con punzones de acero que tallaba a mano, uno por cada letra y cada tamaño"],
                       ["Ese contraste hace que un título se lea de lejos y que una página se vea ordenada",
                        "Hoy las mismas decisiones se toman en la pantalla, pero el objetivo sigue siendo que el "
                        "lector no se canse"]],
             cierre="Cada letra que leemos tiene detrás una decisión de diseño"),
        dict(one, key="ciudades", titulo="Una expansión veloz", pasos=["auto", "clic", "clic", "clic", "clic"], recursos=["cifra", "linea de tiempo"],
             value="250", label="ciudades europeas tenían imprenta apenas cincuenta años después del invento",
             fechas=[{"fecha": "1450", "etiqueta": "Primer taller"}, {"fecha": "1465", "etiqueta": "Llega a Italia"},
                     {"fecha": "1476", "etiqueta": "Llega a Inglaterra"}, {"fecha": "1500", "etiqueta": "Más de 250 "
                                                                                                  "ciudades"}]),
        dict(key="despedida", tipo="despedida", titulo="Gracias por leer"),
    ]


# ------------------------------------------------------------------------------------------ «descargadas» (volcanes)
def volcano_design(p):
    tokens = dict(title_font="Bricolage Grotesque ExtraBold", title_bold_font="Bricolage Grotesque ExtraBold",
                  body_font="Atkinson Hyperlegible", body_bold_font="Atkinson Hyperlegible",
                  ink="FAFAF9", soft_ink="E7E5E4", accent="F97316", light="1C1917", photo_frame="44403C",
                  palette=["292524", "44403C"], content_size=20,
                  # ash settled on the ground: a dark solid with grain only in one zone, fading into the solid, so it
                  # never competes with the picture's own grain; the zone moves: the lower band, one corner, the other
                  background="1C1917",
                  backgrounds={"portada": ash(("l", 90, [(0, 0), (62, 0), (100, 1)])),
                               "contenido": [ash(("l", 90, [(0, 0), (62, 0), (100, 1)])),
                                             ash(("r", [(0, 1), (55, 0)], (100000, 100000, 100000, 100000))),
                                             ash(("r", [(0, 1), (55, 0)], (0, 100000, 0, 100000)))],
                               "despedida": ash(("r", [(0, 1), (60, 0)], (50000, 100000, 50000, 100000)))},
                  # lava: a gradient between two close oranges, its direction changing between section and content
                  inverted={"background": ("l", 90, [(0, "F97316", 1), (100, "EA580C", 1)]),
                            "backgrounds": {"seccion": ("l", 90, [(0, "F97316", 1), (100, "EA580C", 1)]),
                                            "contenido": [("l", 0, [(0, "F97316", 1), (100, "EA580C", 1)])]},
                            "ink": "1C1917",
                            "soft_ink": "292524", "light": "F97316"})
    looks = dict(roca=lambda: p.look(fill="292524", r=6, edge=("bottom", "F97316", 6), title_ink="FB923C"),
                 lava=lambda: p.look(fill="F97316", ink="1C1917", title_ink="1C1917", r=20),
                 ceniza=lambda: p.look(line=("A8A29E", 2, "dash"), fill="1C1917", r=20, ink="E7E5E4",
                                        title_ink="FAFAF9"))
    return tokens, looks


def volcano_builders(p, e, lk):
    def cover(sl, c):
        e.photo(sl, sl.sh, "volcan", 640, 0, 640, 720, r=0, pad=0, bezel=False, shadow=None,
                alt="Imagen inventada para la muestra: un volcán al atardecer")
        sl.title(c["titulo"], y=250, w=520, sizes=(54, 44))

    def where(sl, c):
        # two paragraphs and the picture; the figure sits over the picture's corner: no closing
        sl.title(c["titulo"], w=600)
        e.text(sl.sh, X, 150, 560, [e.body(t, after=14) for t in c["parrafos"]], anchor="t", name="Explicación")
        e.photo(sl, sl.sh, "volcan", 700, 44, 508, 400, alt="Imagen inventada para la muestra: un volcán")
        fig, _ = p.figure(sl, c["value"], c["label"], 700, 468, 508, lk=lk["lava"], size=64, h=FOOT - 468)
        sl.click(fig)

    def eruption(sl, c):
        # the steps first, at their longest texts, then the paragraph that explains them
        sl.title(c["titulo"])
        made, h = p.steps(sl, c["items"], X, 150, W, disc=96)
        for stage in made:
            sl.click(*stage)
        top = 150 + h + 56
        g = e.group(sl.sh, "Explicación")
        for k, t in enumerate(c["parrafos"]):
            e.text(g.shapes, X + k * 588, top, 548, [e.body(t)], anchor="t", name=f"Explicación {k + 1}")
        e.box(g.shapes, X, top - 28, W, 3, "rect", fill=e.D.accent, name="Explicación: filete")
        g._element.recalculate_extents()
        e.spread([[s for stage in made for s in stage if s is not None], [g]])
        sl.click(g)

    def four(sl, c):
        # four volcanoes, long texts, two rows
        sl.title(c["titulo"])
        made, _ = p.cards(sl, c["items"], X, 140, W, lk["roca"], cols=2, h=FOOT - 140, gap=28)
        for g in made:
            sl.click(g)

    def section(sl, c):
        sl.title(c["titulo"], y=290, sizes=(48, 40))

    def magma(sl, c):
        # cause and effect across the slide, the closing as a lead line over them, in the accent
        sl.title(c["titulo"])
        e.text(sl.sh, X, 140, W, [e.body(c["cierre"], bold=True)], anchor="t", name="Idea clave")
        made, _ = p.cards(sl, c["items"], X, 300, W, lk["ceniza"], gap=200, h=FOOT - 300)
        arrow = p.link(sl, made[0], made[1], color=e.D.ink)     # the ink: the accent would vanish in the lava
        sl.click(made[0])
        sl.click(arrow, made[1])

    def height(sl, c):
        # the figure in a card on the left, the comparison as text on the right
        sl.title(c["titulo"])
        fig, h = p.figure(sl, c["value"], c["label"], X, 150, 520, lk=lk["roca"], size=80, h=FOOT - 150)
        e.text(sl.sh, X + 580, 150, W - 580, [e.body(t, after=14) for t in c["parrafos"]], h=FOOT - 150,
               anchor="m", name="Comparación")
        sl.click(fig)

    def short(sl, c):
        # three short cards, the shortest texts the piece takes
        sl.title(c["titulo"])
        _, h = e.text(sl.sh, X, 140, 760, [e.body(t, after=14) for t in c["parrafos"]], anchor="t",
                      name="Introducción")
        made, _ = p.cards(sl, c["items"], X, 140 + h + 48, W, lk["lava"], h=FOOT - (140 + h + 48))
        for g in made:
            sl.click(g)

    def closing(sl, c):
        sl.title(c["titulo"], y=290, sizes=(54, 44))

    return dict(portada=cover, donde=where, erupcion=eruption, cuatro=four, seccion=section, magma=magma,
                altura=height, cortas=short, despedida=closing)


def volcano_storyboard():
    one = dict(tipo="contenido", ra=1)
    return [
        dict(key="portada", tipo="portada", titulo="La tierra que respira"),
        dict(one, key="donde", titulo="Volcanes en Costa Rica", pasos=["auto"], recursos=["cifra", "imagen"],
             parrafos=["La cordillera volcánica nace donde una placa del océano se hunde debajo de otra",
                       "Por eso los volcanes forman una fila que atraviesa el país de noroeste a sureste",
                       "Algunos duermen desde hace siglos. Otros lanzan gases y ceniza casi todas las semanas"],
             value="6", label="volcanes activos"),
        dict(one, key="erupcion", titulo="Cómo nace una erupción", pasos=["auto", "clic", "clic", "clic"], recursos=["pasos"],
             items=["El magma sube desde las profundidades y se acumula bajo el volcán",
                    "Los gases disueltos en el magma empujan con más fuerza cada día",
                    "La roca del cráter cede y el magma sale como lava, ceniza o gas"],
             parrafos=["Cada erupción es distinta: algunas duran horas y otras siguen durante años",
                       "Los científicos miden la temperatura, los gases y los temblores para anticipar lo que viene"]),
        dict(one, key="cuatro", titulo="Cuatro volcanes para conocer", pasos=["auto", "clic", "clic", "clic"], recursos=["tarjetas:roca"],
             items=[{"titulo": "Arenal · 1.670 m", "icono": "flame",
                     "texto": "Un cono casi perfecto, activo de 1968 a 2010 con explosiones casi a diario"},
                    {"titulo": "Miravalles · 2.028 m", "icono": "zap",
                     "texto": "Su calor subterráneo produce electricidad limpia desde 1994"},
                    {"titulo": "Irazú · 3.432 m", "icono": "mountain-snow",
                     "texto": "Su erupción de 1963 cubrió de ceniza los pueblos vecinos"},
                    {"titulo": "Rincón de la Vieja · 1.916 m", "icono": "thermometer",
                     "texto": "Sigue activo y lo rodean aguas termales y barro hirviente"}]),
        dict(key="seccion", tipo="seccion", titulo="Fuerza bajo la superficie", numero=2, fondo="invertido"),
        dict(one, key="magma", titulo="Presión que se acumula", pasos=["auto", "clic"], fondo="invertido",
             recursos=["tarjetas:ceniza",
                                                                                           "flechas"],
             cierre="Un volcán entra en erupción cuando la presión de adentro supera la fuerza de la roca",
             items=[{"titulo": "Causa", "texto": "El magma sube cargado de gases que, como en una botella agitada, "
                                                  "empujan cada vez con más fuerza"},
                    {"titulo": "Efecto", "texto": "La roca del cráter se rompe y la presión se libera de golpe en "
                                                   "forma de lava, ceniza y gas"}]),
        dict(one, key="altura", titulo="El más alto del país", pasos=["auto"], recursos=["cifra"],
             value="3.432", label="metros de altura tiene el Irazú",
             parrafos=["Es casi diez veces la altura del edificio más alto del país",
                       "En su cima la temperatura puede bajar de cero en las madrugadas"]),
        dict(one, key="cortas", titulo="Lo que sale de un volcán", pasos=["auto", "clic", "clic"], recursos=["tarjetas:lava"],
             parrafos=["Tres materiales, tres formas de peligro",
                       "La lava avanza despacio y se puede esquivar. La ceniza viaja con el viento y cae lejos del "
                       "volcán. Los gases no se ven y son los más traicioneros"],
             items=[{"titulo": "Lava", "texto": "Roca líquida"}, {"titulo": "Ceniza", "texto": "Polvo fino"},
                    {"titulo": "Gas", "texto": "Invisible"}]),
        dict(key="despedida", tipo="despedida", titulo="Gracias por explorar"),
    ]


DECKS = {
    "sistema": dict(design=press_design, builders=press_builders, storyboard=press_storyboard),
    "descargadas": dict(design=volcano_design, builders=volcano_builders, storyboard=volcano_storyboard),
}
DOWNLOADED_FAMILIES = [
    ("Bricolage Grotesque ExtraBold", "BricolageGrotesque-800.ttf", None),
    ("Atkinson Hyperlegible", "AtkinsonHyperlegible-400.ttf", "AtkinsonHyperlegible-700.ttf",
     "AtkinsonHyperlegible-400i.ttf", "AtkinsonHyperlegible-700i.ttf"),
]


def build(name, out, scratch):
    """Build showcase deck `name` into `out`; `scratch` holds its fonts folder (system deck) and invented pictures.
    Returns (deck, fonts folder), or None when this computer cannot build it (the system deck without its families)."""
    import pptx_engine as e
    import pptx_pieces as p
    import presentation_pptx as pp
    scratch = Path(scratch) / name
    images = scratch / "imagenes"
    images.mkdir(parents=True, exist_ok=True)
    if name == "sistema":
        fonts = scratch / "fonts"
        fonts.mkdir(exist_ok=True)
        families = system_fonts(fonts)
        if families is None:
            return None
    else:
        fonts, families = DOWNLOADED, DOWNLOADED_FAMILIES
    deck = DECKS[name]
    e.D.__init__()                      # every deck starts from the neutral defaults
    tokens, looks = deck["design"](p)
    e.use_design(fonts_dir=fonts, images=images, **tokens)
    if name == "sistema":
        _press_image(images / "imprenta.jpg", str(fonts / families[0][1]))
    else:
        _volcano_image(images / "volcan.jpg")
    lk = {k: make() for k, make in looks.items()}
    import pptx_icons
    saved = pptx_icons.CHOSEN, pptx_icons.FOLDER
    pptx_icons.use_icons(ICONS)
    try:
        pp.build(deck["storyboard"](), deck["builders"](p, e, lk), out, families=families, fonts_dir=fonts,
                 title_font=tokens["title_font"], body_font=tokens["body_font"], replace=True)
    finally:
        pptx_icons.CHOSEN, pptx_icons.FOLDER = saved
    return out, fonts


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    for name in DECKS:
        made = build(name, folder / f"Muestra de piezas - {name}.pptx", folder / "trabajo")
        print(made[0] if made else f"{name}: esta computadora no tiene las fuentes del sistema de la muestra")
