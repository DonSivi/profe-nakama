"""Tests for the component blocks of the Antología source (spec S11): ```componente <tipo> + JSON + ```.

Run: PROFE_NAKAMA_NO_REPORTS=1 <the plugin's Python> -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_anthology_docx import SCRIPTS, SPEC, UNIT, paragraphs  # noqa: E402

BLOCKS = {
    "tabla": {"rotulo": "Tipos de enlace", "encabezados": ["Enlace", "Medio"], "filas": [["Cable", "Cobre"], ["Wi-Fi", "Radio"]]},
    "tabla-comparacion": {"debil": "Contraseña corta", "recomendado": "Frase larga", "filas": [["1234", "mi perro come manzanas"]]},
    "pasos": {"etiqueta": "Paso", "pasos": [{"titulo": "Conectar el equipo", "campos": [["Resultado", "Hay enlace"]]},
                                            {"titulo": "Probar la conexión", "campos": [["Resultado", "Responde"]]}]},
    "cuadricula": {"tarjetas": [{"titulo": "Objetos", "campos": [["", "Sensores"]]}, {"titulo": "Datos", "campos": [["", "Lecturas"]]}]},
    "codigo": {"titulo": "Pseudocódigo del sensor", "lineas": ["mientras encendido", "  leer nivel"]},
    "idea-clave": {"etiqueta": "Idea clave", "texto": "Una red comparte recursos."},
    "definicion": {"termino": "Topología", "texto": "Forma en que se disponen los equipos.", "nota": "Puede ser física o lógica."},
    "tarjetas": {"tarjetas": [{"titulo": "Estrella", "texto": "Centro único."}, {"titulo": "Bus", "texto": "Un cable."},
                              {"titulo": "Anillo", "texto": "Círculo cerrado."}]},
    "cifras": {"cifras": [["99,9%", "del año en servicio"], ["5 min", "entre lecturas"]]},
    "caso": {"titulo": "El taller", "texto": "Un taller conecta sus equipos.", "pregunta": "¿Qué topología conviene?"},
    "lista-de-control": {"titulo": "Antes de conectar", "items": ["Revisar el cable", ["Cambiar la clave", "Evita accesos"]]},
    "versus": {"izquierda": {"titulo": "Con cable", "lineas": ["Estable"]}, "derecha": {"titulo": "Inalámbrico", "lineas": ["Móvil"]}},
    "cita": {"texto": "La red es la computadora.", "fuente": "John Gage"},
    "linea-de-tiempo-vertical": {"eventos": [["1969", "ARPANET", "Primera red"], ["1991", "Web", "Primeras páginas"]]},
    "proceso": {"pasos": [["Medir", "El sensor mide"], ["Enviar", "Viaja por la red"], ["Decidir", "Se avisa"]],
                "pie": "Figura. Recorrido de una lectura."},
    "ciclo": {"centro": "Mejora", "etapas": [["Planear", "Definir"], ["Hacer", "Aplicar"], ["Verificar", "Medir"], ["Actuar", "Ajustar"]],
              "pie": "Figura. Ciclo de mejora."},
}


def source_with(blocks):
    body = "\n\n".join(f"```componente {kind}\n{json.dumps(data, ensure_ascii=False)}\n```" for kind, data in blocks.items())
    return f"# {UNIT}\n\n# Conceptos de red\n\nTexto antes de los componentes.\n\n{body}\n\nTexto después.\n\n# Topologías\n\nTexto.\n"


def build(text):
    folder = Path(tempfile.mkdtemp())
    (folder / "book.md").write_text(text, encoding="utf-8")
    (folder / "anthology.json").write_text(json.dumps(SPEC, ensure_ascii=False), encoding="utf-8")
    out = folder / "Antología.docx"
    result = subprocess.run([sys.executable, str(SCRIPTS / "anthology_docx.py"), str(folder / "book.md"),
                             str(folder / "anthology.json"), str(out)], capture_output=True, text=True)
    return result, out


class Blocks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.out = build(source_with(BLOCKS))
        cls.text = paragraphs(cls.out) if cls.result.returncode == 0 else []
        cls.zip = zipfile.ZipFile(cls.out) if cls.result.returncode == 0 else None

    def test_builds(self):
        self.assertEqual(self.result.returncode, 0, self.result.stderr)

    def test_no_table_is_wider_than_the_text(self):
        # creator, 2026-10-20: column weights such as 1.3 and 4 made tables 37 in wide, and Word stopped laying out
        # the Antología at that table. Whatever the shares, a table spans exactly the text width.
        from docx import Document
        from docx.oxml.ns import qn
        from word_components import Kit
        doc = Document()
        kit = Kit(doc)
        t = doc.add_table(rows=2, cols=2)
        kit.full_width(t, [1.3, 4])
        text = round(kit.text_w * 1440)
        grid = [int(g.get(qn("w:w"))) for g in t._tbl.tblGrid.findall(qn("w:gridCol"))]
        self.assertAlmostEqual(sum(grid), text, delta=2)
        self.assertAlmostEqual(grid[0] / sum(grid), 1.3 / 5.3, places=3)
        self.assertTrue(all(c.width.inches * 1440 <= text + 2 for row in t.rows for c in row.cells))

    def test_no_block_markup_leaks_into_the_document(self):
        self.assertFalse(any("```" in t or t.startswith("{") for t in self.text))

    def test_each_component_shows_its_content(self):
        for expected in ("Tipos de enlace", "✗  Contraseña corta", "PASO", "Conectar el equipo", "Objetos",
                         "Pseudocódigo del sensor", "IDEA CLAVE", "DEFINICIÓN", "Topología", "Estrella", "99,9%",
                         "CASO  El taller", "Antes de conectar", "VS", "— John Gage", "ARPANET",
                         "Figura. Recorrido de una lectura.", "Figura. Ciclo de mejora."):
            self.assertTrue(any(expected in t for t in self.text), expected)

    def test_drawn_figures_are_embedded_images(self):
        body = self.zip.read("word/document.xml").decode()
        self.assertEqual(body.count("<w:drawing>"), 2)   # «proceso» and «ciclo» are drawn figures in the body

    def test_text_keeps_its_place_around_components(self):
        self.assertLess(self.text.index("Texto antes de los componentes."), self.text.index("Texto después."))


FIGURES = {
    "linea-de-tiempo": {"eventos": [["1969", "ARPANET"], ["1991", "Web"], ["2007", "Teléfonos inteligentes"]], "pie": "Figura. Hitos."},
    "mapa-conceptual": {"centro": "Red", "ramas": [["Equipos", "Nodos"], ["Enlaces", "Medios"], ["Reglas", "Protocolos"]], "pie": "Figura. Mapa."},
    "capas": {"capas": [["Datos", "Lo que se protege"], ["Equipo", "Antivirus"], ["Red", "Firewall"]], "pie": "Figura. Capas."},
    "piramide": {"niveles": [["Sabiduría", "Decidir"], ["Conocimiento", "Entender"], ["Datos", "Medir"]], "pie": "Figura. Pirámide."},
    "matriz": {"eje_x": "Costo", "eje_y": "Impacto", "celdas": [["A", "a"], ["B", "b"], ["C", "c"], ["D", "d"]], "pie": "Figura. Matriz."},
    "venn": {"a": "Cable", "b": "Wi-Fi", "solo_a": ["Estable"], "ambos": ["Conectan"], "solo_b": ["Móvil"], "pie": "Figura. Venn."},
    "barras": {"titulo": "Equipos por aula", "datos": [["Aula 1", 12], ["Aula 2", 8]], "pie": "Figura. Barras."},
}


class FigureBlocks(unittest.TestCase):
    def test_every_figure_type_builds_with_its_caption(self):
        result, out = build(source_with(FIGURES))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = paragraphs(out)
        for data in FIGURES.values():
            self.assertIn(data["pie"], text)

    def test_image_block_places_the_given_picture(self):
        from PIL import Image
        folder = Path(tempfile.mkdtemp())
        Image.new("RGB", (400, 200), (90, 90, 90)).save(folder / "foto.png")
        text = source_with({"imagen": {"imagen": str(folder / "foto.png"), "pie": "Figura. Foto del aula."}})
        result, out = build(text)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Figura. Foto del aula.", paragraphs(out))
        media = [n for n in zipfile.ZipFile(out).namelist() if n.startswith("word/media/")]
        self.assertTrue(any(zipfile.ZipFile(out).read(n) == (folder / "foto.png").read_bytes() for n in media))


class BlockErrors(unittest.TestCase):
    def test_invalid_json_names_the_line(self):
        result, _ = build(f"# {UNIT}\n\n# Conceptos de red\n\n```componente tabla\n{{\"encabezados\": [\n```\n\n# Topologías\n\nT.\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("línea 5", result.stdout + result.stderr)

    def test_unknown_type_lists_the_valid_ones(self):
        result, _ = build(f"# {UNIT}\n\n# Conceptos de red\n\n```componente torta\n{{}}\n```\n\n# Topologías\n\nT.\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("torta", result.stdout + result.stderr)
        self.assertIn("cuadricula", result.stdout + result.stderr)

    def test_odd_grid_is_refused(self):
        bad = {"tarjetas": [{"titulo": "A", "campos": [["", "x"]]}]}
        result, _ = build(source_with({"cuadricula": bad}))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("par", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
