"""Actualiza las listas de columnas de opinion.html con las más recientes de diariopresente.mx/opinion.

Uso (desde la raíz del proyecto):
    python tools/fetch_opinion.py [cuántas_más_columnas]      (por omisión 16)

Reescribe TODAY (columnas del último día) y MORE (las siguientes) dentro de opinion.html.
Después hay que descargar el texto de cada columna:
    python tools/fetch_columnas.py
Es solo para el draft: en producción las columnas vendrían del CMS.
"""
import html
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = "https://www.diariopresente.mx"
UA = "Mozilla/5.0 (compatible; rediseno-draft/1.0)"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
PARTICULAS = {"de", "del", "la", "las", "los", "y", "e", "o", "en", "el", "al", "a", "con", "por", "para"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def js(s):
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def capitalizar(s, minusculas=PARTICULAS):
    palabras = s.lower().split(" ")
    return " ".join(w if (i and w in minusculas) else w[:1].upper() + w[1:] for i, w in enumerate(palabras))


def oracion(s):
    return s[:1].upper() + s[1:].lower() if s else s


def autores_conocidos():
    """Nombre en mayúsculas -> nombre bien escrito, tomado de las columnas ya descargadas y de opinion.html."""
    mapa = {}
    for f in (RAIZ / "data" / "columnas").glob("*.js"):
        t = f.read_text(encoding="utf-8")
        try:
            d = json.loads(t[t.index("(") + 1 : t.rindex(")")])
        except ValueError:
            continue
        if d.get("autor"):
            mapa[d["autor"].upper()] = d["autor"]
    return mapa


def parsear(pagina):
    conocidos = autores_conocidos()
    salida, vistas = [], set()
    corte = pagina.index("M&Aacute;S COLUMNAS")
    # Las de hoy vienen en un carrusel y las anteriores en una lista: cambia el marcado del autor
    bloques = [(b, r'<div class="name clearfix"[^>]*>(.*?)</div>') for b in re.split(r'(?=<div class="about-author2">)', pagina[:corte])[1:]]
    bloques += [(b, r'<span class="name"[^>]*>(.*?)</span>') for b in re.split(r'(?=<div class="detail">)', pagina[corte:])[1:]]
    for bloque, patron_autor in bloques:
        nombre = re.search(patron_autor, bloque, re.S)
        columna = re.search(r'<div class="small-caption2"><a href="(/opinion/([^"]*?/(\d{4,8})))"[^>]*>(.*?)</a>', bloque, re.S)
        fecha = re.search(r'(\d\d/\d\d/\d{4})', bloque)
        if not (nombre and columna and fecha) or columna.group(3) in vistas:
            continue
        titulo = re.search(r'<div(?![^>]*class)[^>]*><a href="/opinion/[^"]*"[^>]*>(.*?)</a></div>', bloque, re.S)
        autor = txt(nombre.group(1))
        if autor.upper().replace(" ", "") in ("SIT/REDACCIÓN", "SIT/REDACCION"):
            autor = "SIT / Redacción"
        else:
            autor = conocidos.get(autor.upper()) or (autor if autor != autor.upper() else capitalizar(autor))
        rotulo, tema = txt(columna.group(4)), txt(titulo.group(1)) if titulo else ""
        if len(rotulo) >= 25 and len(rotulo) >= 2 * len(tema):  # el CMS a veces invierte columna y titular
            rotulo, tema = tema, rotulo
        if rotulo == rotulo.upper():
            rotulo = capitalizar(rotulo)
        if tema == tema.upper() and re.search(r"[A-ZÁÉÍÓÚÑ]", tema):
            tema = oracion(tema)
        vistas.add(columna.group(3))
        salida.append((columna.group(2), rotulo, tema, autor, fecha.group(1)))
    return salida


def main():
    cuantas = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    cols = parsear(get(BASE + "/opinion"))
    if len(cols) < 6 + cuantas:
        sys.exit(f"Solo se encontraron {len(cols)} columnas; revisa tools/fetch_opinion.py")
    hoy, resto = cols[:6], cols[6 : 6 + cuantas]
    fila = lambda c: "  [" + ",".join(js(x) for x in c) + "]"  # noqa: E731

    ruta = RAIZ / "opinion.html"
    t = open(ruta, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.replace("\r\n", "\n")

    def reemplaza(texto, ini, fin, nuevo):
        a = texto.index(ini)
        return texto[:a] + nuevo + texto[texto.index(fin, a) :]

    t = reemplaza(t, "const TODAY=[\n", "\n];", "const TODAY=[\n" + ",\n".join(fila(c) for c in hoy))
    t = reemplaza(t, "const MORE=[\n", "\n];", "const MORE=[\n" + ",\n".join(fila(c) for c in resto))
    ahora = datetime.now()
    t = re.sub(r"Columnas reales de diariopresente\.mx/opinion \([^)]*\)",
               f"Columnas reales de diariopresente.mx/opinion ({ahora.day}-{MESES[ahora.month - 1]}-{ahora.year})", t)
    open(ruta, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print(f"hoy: {len(hoy)} columnas ({hoy[0][4]}); más: {len(resto)}")
    for c in hoy:
        print("  ", c[1], "|", c[2], "|", c[3])


if __name__ == "__main__":
    main()
