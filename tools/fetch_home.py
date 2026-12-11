"""Actualiza los bloques fijos de index.html con la portada actual de diariopresente.mx.

Uso (desde la raíz del proyecto):
    python tools/fetch_home.py

Qué actualiza (todo dentro de index.html):
  - la nota principal y las 5 notas laterales de la portada,
  - D.recent (barra "Última hora"), D.cats (bloques por sección),
    D.multimedia (galerías) y D.ranking (lo más popular),
  - la lista YA, para que "Lo más reciente" no repita lo que ya está en la portada.

Es solo para el draft: en producción la portada vendría del CMS.
Después de correrlo, descarga el contenido de las notas nuevas:
    python tools/fetch_secciones.py
    python tools/fetch_notas.py
    python tools/fetch_columnas.py
"""
import html
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = "https://www.diariopresente.mx"
UA = "Mozilla/5.0 (compatible; rediseno-draft/1.0)"
B2 = "https://blob.diariopresente.mx/images/"

ETIQUETA = {
    "TABASCO": "Tabasco", "VILLAHERMOSA": "Villahermosa", "SUCESOS": "Sucesos", "MEXICO": "México",
    "POLITICA": "Política", "MUNDO": "Mundo", "DEPORTES": "Deportes", "ESPECTACULOS": "Espectáculos",
    "ACTUALIDAD": "Actualidad", "CULTURA": "Cultura", "SOCIALES": "Sociales",
}
# bloques por sección que muestra el home del draft, en este orden
BLOQUES = ["Sucesos", "Villahermosa", "México", "Política", "Mundo", "Deportes", "Espectáculos", "Actualidad"]
SLUG = {"Sucesos": "sucesos", "Villahermosa": "villahermosa", "México": "mexico", "Política": "politica",
        "Mundo": "mundo", "Deportes": "deportes", "Espectáculos": "espectaculos", "Actualidad": "actualidad"}
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def js(s):
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


def img_js(url):
    return "B2+" + js(url[len(B2):]) if url.startswith(B2) else js(url)


def nota_de(seg):
    """Primera nota que aparece en un fragmento de HTML: id, enlace, título, imagen y etiqueta."""
    a = re.search(r'<a [^>]*?href="(/[^"]*?/(\d{4,8}))"[^>]*>', seg) or re.search(r'href="(/[^"]*?/(\d{4,8}))"', seg)
    if not a:
        return None
    titulo = re.search(r'title="([^"]+)"', seg[a.start():a.start() + 600])
    if not titulo:
        titulo = re.search(r'alt="([^"]+)"', seg)
    img = re.search(r'(?:data-original|src)="(https://blob\.diariopresente\.mx/images/20[^"]+)"', seg)
    etiqueta = re.search(r'class="textdestamovil[^"]*"[^>]*>([^<]+)<', seg)
    return {
        "id": a.group(2),
        "h": a.group(1),
        "t": html.unescape(titulo.group(1)).strip() if titulo else "",
        "i": img.group(1) if img else "",
        "s": ETIQUETA.get(re.sub(r"\s+", "", html.unescape(etiqueta.group(1))).upper(), "") if etiqueta else "",
    }


def unicas(segmento, patron, maximo):
    """Notas distintas de un fragmento, partido por el patrón dado."""
    salida, vistas = [], set()
    for trozo in re.split(patron, segmento):
        n = nota_de(trozo)
        if n and n["id"] not in vistas and n["t"] and n["i"]:
            vistas.add(n["id"])
            salida.append(n)
        if len(salida) == maximo:
            break
    return salida


def parsear(home, popular):
    # Principal y destacadas
    p1 = home.index('id="nota-1-priorizado-1"')
    p2 = home.index('<div class="col-md-4">', p1)
    principal = nota_de(home[p1:p2])
    fin_dest = home.index("<section", p2)
    destacadas = unicas(home[p2:fin_dest], r'(?=<div class="pic-with-overlay-2)', 2)

    secciones = re.split(r"<section>", home[fin_dest:])
    secciones = [s for s in secciones if "<article" in s and "/opinion/" not in s]
    recientes = unicas(secciones[0], r"(?=<article)", 6)
    por_etiqueta = {}
    for seg in secciones[1:]:
        titulo = re.search(r'class="capmovil"[^>]*>([^<]+)<', seg)
        nombre = ETIQUETA.get(re.sub(r"\s+", "", html.unescape(titulo.group(1))).upper(), "") if titulo else ""
        notas = unicas(seg, r"(?=<article)", 3)
        if len(notas) == 3 and nombre in BLOQUES and nombre not in por_etiqueta:
            por_etiqueta[nombre] = notas
    faltan = [b for b in BLOQUES if b not in por_etiqueta]
    if faltan:
        sys.exit(f"No se encontraron los bloques: {faltan}")

    m0 = home.index(">MULTIMEDIA<")
    m1 = home.index("<section", m0)
    multimedia = unicas(home[m0:m1], r'(?=<div class="pic-with-overlay-2)', 4)

    ranking = []
    for h, t in re.findall(r'<div class="caption2"><a href="([^"]+)"[^>]*>([^<]*)<', popular.split('id="comments"')[0]):
        t = html.unescape(t).strip()
        ranking.append((t[:1] + t[1:].lower() if t == t.upper() else t, h))
    return principal, destacadas, recientes, [por_etiqueta[b] for b in BLOQUES], multimedia, ranking[:5]


def reemplaza(texto, ini, fin, nuevo):
    a = texto.index(ini)
    b = texto.index(fin, a)
    return texto[:a] + nuevo + texto[b:]


def main():
    home = get(BASE + "/")
    popular = get(BASE + "/lomaspopular/")
    principal, destacadas, recientes, bloques, multimedia, ranking = parsear(home, popular)
    laterales = (destacadas + [n for n in recientes if n["id"] not in {d["id"] for d in destacadas}])[:5]
    if len(laterales) < 5 or not principal["i"] or len(multimedia) < 4:
        sys.exit("La portada actual no tiene la estructura esperada; revisa tools/fetch_home.py")

    ruta = RAIZ / "index.html"
    t = open(ruta, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.replace("\r\n", "\n")

    esc = lambda s: html.escape(s, quote=False)  # noqa: E731
    esc_attr = lambda s: html.escape(s, quote=True)  # noqa: E731

    # Nota principal (se conserva la bajada y el pie del borrador)
    resumen = re.search(r'<p class="summary">.*?</p>', t[t.index('<article class="story hero">'):], re.S).group(0)
    meta = re.search(r'<div class="meta"><span>Redacción</span><span>[^<]*</span></div>', t).group(0)
    hero = (
        f'<article class="story hero">\n'
        f'      <a href="{principal["h"]}"><div class="media"><img src="{principal["i"]}" alt="{esc_attr(principal["t"])}" loading="eager" onerror="this.remove()"></div></a>\n'
        f'      <span class="topic">{principal["s"]}</span>\n'
        f'      <h1 id="principal"><a href="{principal["h"]}">{esc(principal["t"])}</a></h1>\n'
        f'      {resumen}\n'
        f'      {meta}\n'
        f'    </article>'
    )
    t = reemplaza(t, '<article class="story hero">', '\n    <div class="side-list"', hero)

    lat = "".join(
        f'      <article class="side-story story"><div class="media"><img src="{n["i"]}" alt="" loading="lazy" onerror="this.remove()"></div>'
        f'<div><span class="topic">{n["s"]}</span><h3><a href="{n["h"]}">{esc(n["t"])}</a></h3><div class="meta"><span>Hoy</span></div></div></article>\n'
        for n in laterales
    )
    t = reemplaza(t, '      <article class="side-story story">', "    </div>\n  </section>", lat)

    # Datos del script
    fecha = datetime.now()
    t = re.sub(r"Datos reales de la portada de diariopresente\.mx \([^)]*\)",
               f"Datos reales de la portada de diariopresente.mx ({fecha.day}-{MESES[fecha.month - 1]}-{fecha.year})", t)
    rec = ",\n".join(f"    {{s:{js(n['s'])},t:{js(n['t'])},h:{js(n['h'])},i:{img_js(n['i'])}}}" for n in recientes)
    t = reemplaza(t, "  recent:[\n", "\n  ],\n  /* Cada nota", "  recent:[\n" + rec)
    cats = ",\n".join(
        f"    {{n:{js(b)},u:'seccion.html?s={SLUG[b]}',a:[\n"
        + ",\n".join(f"      [{js(n['t'])},{js(n['h'])},{img_js(n['i'])}]" for n in notas)
        + "]}"
        for b, notas in zip(BLOQUES, bloques)
    )
    t = reemplaza(t, "  cats:[\n", "\n  ],\n  /* Multimedia", "  cats:[\n" + cats)
    mm = ",\n".join(f"    [{js(n['t'])},{js(n['h'])},{img_js(n['i'])}]" for n in multimedia)
    t = reemplaza(t, "  multimedia:[\n", "\n  ],\n  ranking:[", "  multimedia:[\n" + mm)
    rk = ",\n".join(f"    [{js(ti)},{js(h)}]" for ti, h in ranking)
    t = reemplaza(t, "  ranking:[\n", "]\n};", "  ranking:[\n" + rk)
    ya = ",".join(js(n["id"]) for n in [principal] + laterales)
    t = re.sub(r"const YA=new Set\(\[[^\]]*\]\);", f"const YA=new Set([{ya}]);", t)

    open(ruta, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    # "Última hora" de las demás páginas: las 4 notas más recientes
    tick = ",\n".join(f"  [{js(n['t'])},{js(n['h'])}]" for n in recientes[:4])
    for nombre in ["nota", "seccion", "columna", "opinion", "edicion"]:
        p = RAIZ / f"{nombre}.html"
        x = open(p, encoding="utf-8", newline="").read()
        fin_linea = "\r\n" if "\r\n" in x else "\n"
        x = x.replace("\r\n", "\n")
        x = reemplaza(x, "const TICK=[\n", "\n];", "const TICK=[\n" + tick)
        open(p, "w", encoding="utf-8", newline="").write(x.replace("\n", fin_linea))

    ids = [principal["id"]] + [n["id"] for n in laterales] + [n["id"] for n in recientes]
    ids += [n["id"] for notas in bloques for n in notas] + [n["id"] for n in multimedia]
    print(f"principal: {principal['t']}")
    print(f"laterales: {len(laterales)}; recientes: {len(recientes)}; bloques: {len(bloques)}; multimedia: {len(multimedia)}; ranking: {len(ranking)}")
    print("ids de la portada:", " ".join(dict.fromkeys(ids)))


if __name__ == "__main__":
    main()
