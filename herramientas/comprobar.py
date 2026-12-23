"""Comprueba la web antes de publicarla. Si algo falla, GitHub no publica.

  python herramientas/comprobar.py             pruebas sin conexión (unos segundos)
  python herramientas/comprobar.py --enlaces   además abre todos los enlaces externos
  python herramientas/comprobar.py --borradores   ensayo: las mismas pruebas, como si los borradores completos
                                                  ya estuvieran aprobados. No toca nada ni publica nada

No necesita instalar nada. Cada fallo grave que aparezca debería acabar aquí como una prueba nueva.
"""
import argparse
import base64
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import construir
import importar
import paginas
import referencias

RAIZ, WEB = construir.RAIZ, 'https://polilladedarwin.com/'
VACIAS = {'meta', 'link', 'img', 'br', 'source', 'input', 'hr', 'wbr', 'area', 'base', 'col', 'embed', 'track'}
PRUEBAS = []


def prueba(nombre):
    def registrar(f):
        PRUEBAS.append((nombre, f))
        return f
    return registrar


class Lector(HTMLParser):
    """Recoge lo que hace falta de una página y avisa de etiquetas mal cerradas."""

    def __init__(self, texto):
        super().__init__(convert_charrefs=True)
        self.pila, self.fallos, self.ids, self.etiquetas, self.titulares, self.ld, self.estilos, self.texto = [], [], [], [], [], [], [], []
        self.recoge = None
        self.feed(texto)
        self.fallos += [f'<{t}> sin cerrar' for t in self.pila]

    def handle_starttag(self, t, a):
        a = dict(a)
        self.etiquetas.append((t, a))
        if 'id' in a:
            self.ids.append(a['id'])
        if t not in VACIAS and self.pila[-1:] not in (['svg'], ['symbol'], ['g']) or t in ('svg',):
            self.pila.append(t)
        elif t in ('symbol', 'g', 'circle', 'path', 'rect', 'use'):
            self.pila.append(t)
        if re.fullmatch(r'h[1-6]', t):
            self.titulares.append([int(t[1]), ''])
            self.recoge = 'h'
        elif t == 'script':
            self.recoge = 'ld' if a.get('type') == 'application/ld+json' else 'js'
        elif t == 'style':
            self.recoge = 'css'

    def handle_startendtag(self, t, a):
        self.etiquetas.append((t, dict(a)))

    def handle_endtag(self, t):
        if t in VACIAS:
            return
        if not self.pila or self.pila[-1] != t:
            self.fallos.append(f'</{t}> no cuadra con <{self.pila[-1] if self.pila else "nada"}>')
            if t in self.pila:
                while self.pila.pop() != t:
                    pass
        else:
            self.pila.pop()
        if re.fullmatch(r'h[1-6]|script|style', t):
            self.recoge = None

    def handle_data(self, d):
        if self.recoge == 'h':
            self.titulares[-1][1] += d
        if self.recoge == 'ld':
            self.ld.append(d)
        elif self.recoge == 'css':
            self.estilos.append(d)
        elif self.recoge == 'js' and d.strip():
            self.fallos.append('hay JavaScript dentro de la página')
        elif self.recoge != 'js':
            self.texto.append(d)


class Contexto:
    def __init__(self):
        fechas = construir.CONTENIDO / 'fechas.json'
        self.fechas_antes = fechas.read_text(encoding='utf-8') if fechas.exists() else ''
        self.publico = construir.construir()
        self.fechas_despues = fechas.read_text(encoding='utf-8')
        self.html = {f.relative_to(self.publico).as_posix(): f.read_text(encoding='utf-8') for f in sorted(self.publico.rglob('*.html'))}
        self.paginas = {n: Lector(t) for n, t in self.html.items()}
        self.S, self.T, self.V, self.E = (construir.leer(construir.CONTENIDO / f) for f in ('sitio.json', 'textos.json', 'videos.json', 'entrevistas.json'))

    def reales(self):
        return {n: p for n, p in self.paginas.items() if n != '404.html'}


def etiquetas(p, *nombres):
    return [a for t, a in p.etiquetas if t in nombres]


def meta(p, clave, valor):
    return next((a.get('content') for a in etiquetas(p, 'meta') if a.get(clave) == valor), None)


# ---------- La web generada ----------

@prueba('Generar dos veces da exactamente lo mismo')
def _(c):
    def foto(d):
        return {f.relative_to(d).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in d.rglob('*') if f.is_file()}
    una = foto(c.publico)
    with tempfile.TemporaryDirectory() as t:
        otra = foto(construir.construir(Path(t) / 'web', hoy='2099-01-01'))
    return [f'cambia {n}' for n in sorted(set(una) | set(otra)) if una.get(n) != otra.get(n)]


@prueba('El HTML está bien formado y sin restos de plantilla')
def _(c):
    f = []
    for n, p in c.paginas.items():
        f += [f'{n}: {x}' for x in p.fallos]
        f += [f'{n}: identificador repetido #{i}' for i in sorted({i for i in p.ids if p.ids.count(i) > 1})]
        f += [f'{n}: resto de plantilla {x}' for x in re.findall(r'\{\{[^}]*\}\}', c.html[n])]
        if '**' in ''.join(p.texto):
            f.append(f'{n}: hay asteriscos de formato a la vista')
    return f


@prueba('Cada página tiene un solo título principal y los titulares no saltan niveles')
def _(c):
    f = []
    for n, p in c.paginas.items():
        niveles = [k for k, _ in p.titulares]
        if niveles.count(1) != 1:
            f.append(f'{n}: tiene {niveles.count(1)} títulos principales')
        f += [f'{n}: salto de h{a} a h{b} en «{t.strip()}»' for a, (b, t) in zip(niveles, p.titulares[1:]) if b > a + 1]
    return f


@prueba('Los enlaces internos y los archivos existen')
def _(c):
    f = []
    for n, p in c.paginas.items():
        rutas = [a['href'] for a in etiquetas(p, 'a', 'link', 'use') if a.get('href')] + [a['src'] for a in etiquetas(p, 'img', 'script') if a.get('src')]
        rutas += [x.strip().split(' ')[0] for a in etiquetas(p, 'source') for x in a.get('srcset', '').split(',')]
        for r in rutas:
            r = r.replace(WEB, '/') if r.startswith(WEB) else r
            if r.startswith('#'):
                if r[1:] not in p.ids:
                    f.append(f'{n}: el enlace {r} no lleva a ninguna parte')
            elif r.startswith('/'):
                camino, _, ancla = r.partition('#')
                archivo = camino.split('?')[0].lstrip('/')
                archivo += 'index.html' if archivo == '' or archivo.endswith('/') else ''
                if not (c.publico / archivo).is_file():
                    f.append(f'{n}: no existe {r}')
                elif ancla and ancla not in c.paginas[archivo].ids:
                    f.append(f'{n}: {r} apunta a un apartado que no existe')
            elif not re.match(r'(https://|mailto:|data:)', r):
                f.append(f'{n}: dirección sospechosa {r}')
    return f


@prueba('Los enlaces que abren pestaña son seguros')
def _(c):
    return [f'{n}: {a["href"]}' for n, p in c.paginas.items() for a in etiquetas(p, 'a') if a.get('target') == '_blank' and 'noopener' not in a.get('rel', '')]


# ---------- Privacidad y seguridad ----------

@prueba('La página no pide nada a terceros')
def _(c):
    f = []
    for n, p in c.paginas.items():
        for t, a in p.etiquetas:
            u = [a.get('src', ''), a.get('srcset', ''), a.get('poster', '')] + ([a.get('href', '')] if t == 'link' and a.get('rel') not in ('canonical', 'alternate') else [])
            f += [f'{n}: <{t}> carga {x}' for x in u if re.search(r'(^|\s)(https?:)?//', x)]
        f += [f'{n}: un estilo carga {x}' for x in re.findall(r'url\("?((?:https?:)?//[^")]+)', ''.join(p.estilos))]
    f += [f'{x.name}: carga {u}' for x in c.publico.glob('*.js') for u in re.findall(r'https?://[^\s\'"]+', x.read_text(encoding='utf-8')) if 'youtube-nocookie.com' not in u]
    return f


@prueba('La política de seguridad está puesta y coincide con los estilos')
def _(c):
    f = []
    for n, p in c.paginas.items():
        csp = meta(p, 'http-equiv', 'Content-Security-Policy') or ''
        if "default-src 'none'" not in csp or "script-src 'self'" not in csp and n != '404.html':
            f.append(f'{n}: falta la política de seguridad')
        if 'unsafe' in csp:
            f.append(f'{n}: la política permite código inseguro')
        for css in p.estilos:
            if base64.b64encode(hashlib.sha256(css.encode()).digest()).decode() not in csp:
                f.append(f'{n}: la política no reconoce los estilos de la página (se vería sin diseño)')
        f += [f'{n}: <{t}> lleva estilos o código en línea' for t, a in p.etiquetas if 'style' in a or any(k.startswith('on') for k in a)]
    return f


@prueba('No se publica información privada')
def _(c):
    f, correo = [], c.S['persona']['correo']
    secretos = r'(ghp_\w{20,}|github_pat_\w{20,}|sk-[\w-]{20,}|AIza[\w-]{30,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|xox[baprs]-[\w-]+)'
    for x in c.publico.rglob('*'):
        if x.suffix not in ('.html', '.txt', '.xml', '.js', '.svg', '.css'):
            continue
        t, n = x.read_text(encoding='utf-8'), x.relative_to(c.publico).as_posix()
        f += [f'{n}: correo inesperado {m}' for m in set(re.findall(r'[\w.+-]+@[\w-]+\.[a-z]{2,}', t)) if m != correo]
        f += [f'{n}: ruta de tu ordenador {m}' for m in set(re.findall(r'[A-Z]:[\\/](?:Users|Documents)[^\s"<]*', t))]
        f += [f'{n}: parece una clave secreta' for m in re.findall(secretos, t)]
        f += [f'{n}: teléfono {m}' for m in set(re.findall(r'\+34[\s\d]{9,}', t))]
    internos = [x.name for x in c.publico.iterdir() if x.suffix in ('.md', '.py', '.cmd') or x.name in ('herramientas', 'privado', 'contenido', 'plantillas', 'version-oscura')]
    f += [f'archivo interno en la web: {x}' for x in internos]
    if (RAIZ / '.git').exists():
        seguidos = subprocess.run(['git', 'ls-files', 'privado', 'publico'], cwd=RAIZ, capture_output=True, text=True).stdout.split()
        f += [f'git está guardando {x}, y el repositorio es público' for x in seguidos]
    return f


@prueba('Las imágenes no llevan datos ocultos (ubicación, cámara, autoría)')
def _(c):
    marcas = (b'Exif\x00\x00', b'http://ns.adobe.com/xap', b'<x:xmpmeta', b'Photoshop 3.0', b'eXIf', b'GPSLatitude')
    return [f'{x.relative_to(c.publico).as_posix()}: contiene metadatos' for x in c.publico.rglob('*')
            if x.suffix in ('.jpg', '.png', '.avif', '.webp') and any(m in x.read_bytes() for m in marcas)]


# ---------- Buscadores ----------

@prueba('Título, descripción e imagen para compartir')
def _(c):
    f = []
    for n, p in c.reales().items():
        titulo = re.search(r'<title>(.*?)</title>', c.html[n])[1]
        d = meta(p, 'name', 'description') or ''
        if not 15 <= len(titulo) <= 85:
            f.append(f'{n}: título de {len(titulo)} caracteres')
        if not 50 <= len(d) <= 170:
            f.append(f'{n}: descripción de {len(d)} caracteres (entre 50 y 170)')
        for k in ('og:title', 'og:description', 'og:url', 'og:image', 'og:image:alt', 'og:type'):
            if not meta(p, 'property', k):
                f.append(f'{n}: falta {k}')
    titulos = [re.search(r'<title>(.*?)</title>', t)[1] for n, t in c.html.items()]
    return f + [f'título repetido: {t}' for t in {t for t in titulos if titulos.count(t) > 1}]


@prueba('Dirección canónica, idiomas y mapa de la web coinciden')
def _(c):
    f, mapa = [], (c.publico / 'sitemap.xml').read_text(encoding='utf-8')
    en_mapa = re.findall(r'<loc>(.*?)</loc>', mapa)
    for n, p in c.reales().items():
        url = WEB + n.removesuffix('index.html')
        canon = next((a['href'] for a in etiquetas(p, 'link') if a.get('rel') == 'canonical'), None)
        if canon != url:
            f.append(f'{n}: la dirección canónica es {canon}')
        indexable = 'noindex' not in (meta(p, 'name', 'robots') or '')
        if indexable != (url in en_mapa):
            f.append(f'{n}: {"falta en" if indexable else "sobra en"} sitemap.xml')
        alternos = {a['hreflang']: a['href'] for a in etiquetas(p, 'link') if a.get('hreflang')}
        for l, u in alternos.items():
            otra = c.paginas.get(u.replace(WEB, '') + 'index.html')
            if not otra or url not in [a.get('href') for a in etiquetas(otra, 'link') if a.get('hreflang')]:
                f.append(f'{n}: el idioma {l} no es recíproco')
    f += [f'sitemap.xml: {u} no existe' for u in en_mapa if u.replace(WEB, '') + 'index.html' not in c.paginas]
    robots = (c.publico / 'robots.txt').read_text(encoding='utf-8')
    if re.search(r'(?m)^Disallow:\s*/\s*$', robots) or 'Sitemap: ' + WEB + 'sitemap.xml' not in robots:
        f.append('robots.txt bloquea la web o no indica el mapa')
    return f


@prueba('Los datos estructurados son válidos y dicen lo mismo que la página')
def _(c):
    f = []
    for n, p in c.reales().items():
        try:
            nodos = {x['@type']: x for d in p.ld for x in json.loads(d)['@graph']}
        except (ValueError, KeyError) as e:
            f.append(f'{n}: datos estructurados ilegibles ({e})')
            continue
        texto = re.sub(r'\s+', ' ', ' '.join(p.texto))
        if 'Person' in nodos:
            if nodos['Person']['name'] not in re.sub(r'\s+', ' ', ' '.join(t for _, t in p.titulares)):
                f.append(f'{n}: el nombre de los datos no está en los titulares')
            enlaces = {a.get('href') for a in etiquetas(p, 'a')}
            f += [f'{n}: el perfil {u} no está enlazado en la página' for u in nodos['Person']['sameAs'] if u not in enlaces and '/channel/' not in u]
        if 'VideoObject' in nodos and nodos['VideoObject']['name'] not in texto:
            f.append(f'{n}: el vídeo de los datos no aparece en la página')
    return f


# ---------- Contenido ----------

@prueba('Contenido completo en los tres idiomas')
def _(c):
    try:
        construir.revisar_contenido(c.S, c.T, c.V, c.E)
    except SystemExit as e:
        return str(e).splitlines()[1:]
    usadas = set(re.findall(r'\{\{[ta] ([\w.\-]+)\}\}', ''.join(f.read_text(encoding='utf-8') for f in construir.PLANTILLAS.glob('*.html'))))
    codigo = Path(construir.__file__).read_text(encoding='utf-8')
    sobran = [k for k in c.T if k not in usadas and f"'{k}'" not in codigo and f'"{k}"' not in codigo and k not in ('listen', 'watch', 'v1', 'v2')]
    return [f'textos.json: «{k}» ya no se usa' for k in sobran]


@prueba('Los vídeos propios que son entrevistas en otros programas lo dicen')
def _(c):
    # Dos vídeos del canal son la misma conversación que ya aparece en Entrevistas
    return [f'{v["id"]}: falta la nota que explica de dónde sale' for v in c.V['videos'] if v['segundos'] > 3600 and not v.get('nota')]


@prueba('Las tarjetas enlazan al vídeo que anuncian')
def _(c):
    # 21-12-2026: la tarjeta «Un marxista contra 5» llevaba a otra entrevista con la misma persona
    enlaces = [x['enlace'] for x in c.E['soma']]
    otros = {x['enlace']: x['nombre'] for x in c.E['conversaciones']}
    return [f'«{x["titulo"]["es"]}» enlaza a la entrevista con {otros[x["enlace"]]}, no al debate' for x in c.E['soma']
            if x.get('tipo') == 'debate' and x['enlace'] in otros and 'contra' in x['titulo']['es'] and x['enlace'] != 'https://www.youtube.com/watch?v=WP-bIiH9dy8'] + \
           [f'enlace repetido en SOMA: {u}' for u in {u for u in enlaces if enlaces.count(u) > 1}]


@prueba('Todos los caracteres están en las fuentes de la web')
def _(c):
    cubiertos = set((RAIZ / 'herramientas/fuentes-caracteres.txt').read_text(encoding='utf-8')) | set(' \n\t\xa0↗→')
    griego = {chr(x) for x in range(0x391, 0x3CA)}   # en un archivo aparte que la portada no carga
    f = []
    for n, p in c.paginas.items():
        faltan = set(''.join(p.texto)) - cubiertos - (griego if 'griego.woff2' in ''.join(p.estilos) else set())
        f += [f'{n}: no hay letra para «{x}» (U+{ord(x):04X}); se vería con otra tipografía' for x in sorted(faltan)]
    return f


@prueba('Ninguna referencia científica está sin comprobar')
def _(c):
    registro = construir.leer(referencias.REGISTRO)
    return [f'{donde}: {doi}. Ejecuta herramientas/referencias.py' for doi, (_, donde) in referencias.citas().items() if doi not in registro]


# ---------- Accesibilidad y peso ----------

def luz(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


@prueba('La letra se lee bien sobre todos los fondos (contraste 4,5 o más)')
def _(c):
    v = dict(re.findall(r'--([\w-]+):\s*(#[0-9a-f]{6})', (construir.PLANTILLAS / 'estilos.css').read_text(encoding='utf-8')))
    pares = [(a, b) for a in ('tinta', 'tinta-2', 'gris', 'naranja-texto') for b in ('papel', 'papel-2', 'ficha')]
    f = []
    for a, b in pares + [('naranja', '#ffffff')]:
        x, y = luz(v[a]), luz(v.get(b, b))
        r = (max(x, y) + .05) / (min(x, y) + .05)
        if r < 4.5:
            f.append(f'{a} sobre {b}: {r:.2f}')
    return f


@prueba('Imágenes con tamaño y texto alternativo; botones y enlaces con nombre')
def _(c):
    f = []
    for n, p in c.paginas.items():
        f += [f'{n}: {a.get("src")} no indica su tamaño o su texto alternativo' for a in etiquetas(p, 'img') if not (a.get('width') and a.get('height') and 'alt' in a)]
        f += [f'{n}: marco sin título' for a in etiquetas(p, 'iframe') if not a.get('title')]
        html = c.html[n]
        for m in re.finditer(r'<(a|button)\b([^>]*)>(.*?)</\1>', html, re.S):
            if 'aria-label' not in m[2] and not re.sub(r'<[^>]+>|\s', '', re.sub(r'<svg.*?</svg>', '', m[3], flags=re.S)):
                f.append(f'{n}: hay un <{m[1]}> sin nombre')
        if not re.search(r'<html lang="(es|ca|en)"', html):
            f.append(f'{n}: falta el idioma')
    return f


@prueba('La web pesa poco')
def _(c):
    f = []
    for n, t in c.html.items():
        kb = len(gzip.compress(t.encode())) / 1024
        if kb > 22:
            f.append(f'{n}: {kb:.0f} KB comprimidos (máximo 22)')
    fuentes = sum(x.stat().st_size for x in (c.publico / 'fuentes').glob('*.woff2')) / 1024
    if fuentes > 110:
        f.append(f'fuentes: {fuentes:.0f} KB (máximo 110)')
    f += [f'{x.name}: {x.stat().st_size // 1024} KB (máximo 60)' for x in c.publico.rglob('*.avif') if x.stat().st_size > 60 * 1024]
    total = sum(x.stat().st_size for x in c.publico.rglob('*') if x.is_file()) / 1024 ** 2
    return f + ([f'la web entera ocupa {total:.0f} MB; GitHub Pages admite 1.000'] if total > 800 else [])


# ---------- Herramientas ----------

@prueba('Los controles de las páginas detectan errores reales')
def _(c):
    def p(**k):
        base = dict(archivo='x.md', tipo='video', ruta='videos/x', titulo='T', descripcion='D', idioma='es', estado='aprobado', actualizado='2026-01-01', video='a' * 11,
                    fecha='2026-01-01', segundos='586', tema='pareja', revisado='2026-01-01', revisado_por='A', cuerpo='Hola')
        return {**base, **k}
    casos = [
        ('un capítulo después del final del vídeo', p(cuerpo='## Capítulos\n\n00:00 A\n10:30 B'), 'después del final'),
        ('publicar un borrador', p(estado='borrador'), 'Solo se publica lo aprobado'),
        ('dejar algo por completar', p(cuerpo='NIF [completar: NIF]'), 'pendientes'),
        ('una fuente sin comprobar', p(cuerpo='## Fuentes\n\n- Autor (2020). Título. doi:10.1234/abc'), 'no está comprobada'),
        ('una fuente sin comprobar dentro del texto', p(cuerpo='Lo discute [Autor (2020)](https://doi.org/10.1234/abc).'), 'no está comprobada'),
        ('una ruta con acentos', p(ruta='vídeos/x'), 'la ruta solo puede'),
        ('un dato clave sin fuente', p(cuerpo='## Datos clave\n\n### El 84 %\nTexto.\n\n## Fuentes\n\n- Buss, D. M. (1989). Título.'), 'necesita una frase y una línea'),
        ('un dato clave de una obra que el vídeo no cita', p(cuerpo='## Datos clave\n\n### El 84 %\nTexto.\nFuente: [Otro (1989)](https://x.org)\n\n## Fuentes\n\n- Buss, D. M. (1989). Título.'),
         'no sale de ninguna fuente'),
        ('más de tres datos clave', p(cuerpo='## Datos clave\n' + '\n### Dato\nTexto.\nFuente: [Buss (1989)](https://x.org)\n' * 4 + '\n## Fuentes\n\n- Buss, D. M. (1989). Título.'), 'caben tres'),
    ]
    f = [f'no detecta {n}' for n, x, busca in casos if not any(busca in y for y in paginas.revisar(x, {}, publicar=True))]
    dato = '## Datos clave\n\n### El 84 %\nTexto.\nFuente: [Buss (1989)](https://x.org)\n\n## Fuentes\n\n- Buss, D. M. (1989). Título.'
    if paginas.revisar(p(), {}, publicar=True) or paginas.revisar(p(cuerpo=dato), {}, publicar=True):
        f.append('rechaza una página correcta')
    if construir.marcado('<script>*a* **b** [c](javascript:1)') != '&lt;script&gt;<em>a</em> <strong>b</strong> [c](javascript:1)':
        f.append('el texto de contenido/ puede colar código en la página')
    return f


@prueba('El control de referencias detecta un DOI falso, uno cambiado y una corrección')
def _(c):
    # Datos inventados
    falsa = {'10.1/bien': {'title': ['Urban birds and the timing of the dawn chorus'], 'issued': {'date-parts': [[2019]]},
                           'updated-by': [{'type': 'correction', 'DOI': '10.1/c', 'updated': {'date-parts': [[2020]]}}]},
             '10.1/otro': {'title': ['Soil temperature in alpine meadows during late spring'], 'issued': {'date-parts': [[2009]]}}}
    lista = {'10.1/bien': ('Ejemplo, A. (2019). Urban birds and the timing of the dawn chorus. Revista', 'a'),
             '10.1/otro': ('Ejemplo, B. (2009). Wing colour variation in island moths. Revista', 'b'), '10.1/nada': ('Inventado', 'c')}
    _, errores, avisos = referencias.comprobar(lista, {}, pedir=falsa.get)
    f = [] if any('no existe' in e for e in errores) else ['no detecta el DOI inexistente']
    f += [] if any('de otro artículo' in e for e in errores) else ['no detecta el DOI de otro artículo']
    return f + ([] if len(errores) == 2 and len(avisos) == 1 else [f'esperaba 2 errores y 1 aviso, hay {len(errores)} y {len(avisos)}'])


@prueba('La importación desde el editor crea borradores y nunca duplica ni publica')
def _(c):
    return importar.autoprueba()


# ---------- Enlaces externos ----------

def abrir(url):
    """Devuelve None si el enlace responde, o el motivo por el que no."""
    video = re.match(r'https://www\.youtube\.com/(?:watch\?v=|live/)([\w-]{11})', url)
    destino = ('https://www.youtube.com/oembed?format=json&url=' + urllib.parse.quote(f'https://www.youtube.com/watch?v={video[1]}')) if video else url
    if 'open.spotify.com' in url:
        destino = 'https://open.spotify.com/oembed?url=' + urllib.parse.quote(url)
    pet = urllib.request.Request(destino, headers={'User-Agent': 'Mozilla/5.0 (comprobador de enlaces)', 'Accept-Language': 'es'})
    motivo = None
    for _ in range(2):
        try:
            with urllib.request.urlopen(pet, timeout=30) as r:
                r.read(2000)
                return None
        except urllib.error.HTTPError as e:
            motivo = {401: 'el vídeo no permite incrustarse o es privado', 403: 'acceso restringido', 404: 'ya no existe'}.get(e.code, f'error {e.code}')
            if e.code == 429 or e.code >= 500 or (e.code == 403 and not video):
                return ('dudoso', motivo)   # hay webs que rechazan a los robots: no es prueba de que esté roto
        except (OSError, ValueError) as e:
            motivo = f'no responde ({type(e).__name__})'
    return ('roto', motivo)


def enlaces(c):
    urls = sorted({a['href'] for p in c.paginas.values() for a in etiquetas(p, 'a') if a.get('href', '').startswith('https://')
                   and not a['href'].startswith((WEB, 'https://doi.org/'))})   # los DOI los mira referencias.py
    with ThreadPoolExecutor(6) as g:
        res = dict(zip(urls, g.map(abrir, urls)))
    for u, r in res.items():
        if r and r[0] == 'dudoso':
            print(f'  ? {u}: {r[1]}. Ábrelo a mano')
    print(f'  {len(urls)} enlaces externos comprobados')
    return [f'{u}: {r[1]}' for u, r in res.items() if r and r[0] == 'roto']


def ensayo(carpeta):
    """Copia contenido/ en una carpeta temporal, con los borradores completos como si Aleix los hubiera aprobado."""
    contenido, dentro, fuera = carpeta / 'contenido', [], []
    shutil.copytree(construir.CONTENIDO, contenido)
    (contenido / 'paginas').mkdir(exist_ok=True)
    for b in sorted((construir.PRIVADO / 'borradores').glob('*.md')):
        texto = b.read_text(encoding='utf-8')
        if paginas.PENDIENTE.search(texto):
            fuera.append(b.name)
            continue
        texto = re.sub(r'(?m)^estado: .*$', f'estado: aprobado\nrevisado: {date.today()}\nrevisado_por: Ensayo', texto, count=1)
        construir.escribir(contenido / 'paginas' / b.name, texto)
        dentro.append(b.name)
    registro = {**construir.leer(referencias.REGISTRO_PRIVADO), **construir.leer(referencias.REGISTRO)}
    construir.escribir(contenido / 'referencias.json', json.dumps(registro, ensure_ascii=False))
    construir.CONTENIDO = referencias.CONTENIDO = contenido
    construir.PUBLICO, referencias.REGISTRO = carpeta / 'publico', contenido / 'referencias.json'
    print(f'Ensayo, sin tocar ni publicar nada. Como si estuvieran aprobados: {", ".join(dentro) or "ninguno"}')
    print(f'Fuera del ensayo porque les faltan datos: {", ".join(fuera) or "ninguno"}\n')


def main():
    a = argparse.ArgumentParser(description='Comprueba la web antes de publicarla')
    a.add_argument('--enlaces', action='store_true', help='abrir también los enlaces externos')
    a.add_argument('--borradores', action='store_true', help='ensayar la publicación de los borradores completos')
    a = a.parse_args()
    temporal = tempfile.TemporaryDirectory()
    if a.borradores:
        ensayo(Path(temporal.name))
    try:
        c = Contexto()
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 1
    if c.fechas_antes != c.fechas_despues and not a.borradores:
        # No impide publicar: así se puede editar el contenido desde la web de GitHub
        print('· contenido/fechas.json se ha actualizado. Si trabajas en tu ordenador, guárdalo también\n')
    pruebas = PRUEBAS + ([('Los enlaces externos funcionan', enlaces)] if a.enlaces else [])
    mal = 0
    for nombre, f in pruebas:
        fallos = f(c)
        mal += bool(fallos)
        print(('✗ ' if fallos else '✓ ') + nombre)
        for x in fallos[:12]:
            print('    ' + x)
        if len(fallos) > 12:
            print(f'    … y {len(fallos) - 12} más')
    print(f'\n{len(pruebas) - mal} de {len(pruebas)} pruebas superadas')
    return 1 if mal else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())
