"""Genera la web en publico/ a partir de contenido/ (textos y datos) y plantillas/ (diseño).

Uso, desde la carpeta de la web:
  python herramientas/construir.py               genera publico/
  python herramientas/construir.py --ver         la genera y la abre en el navegador
  python herramientas/construir.py --borradores  añade las páginas de privado/borradores y prueba el orden
                                                 alternativo de secciones, si lo hay. Sale en
                                                 privado/vista-previa y nunca se publica

Solo necesita Python 3.12 o posterior. No hay que editar nada de publico/: se borra y se rehace.
"""
import argparse
import base64
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

import paginas

RAIZ = Path(__file__).resolve().parent.parent
CONTENIDO, PLANTILLAS, ESTATICOS = RAIZ / 'contenido', RAIZ / 'plantillas', RAIZ / 'estaticos'
PUBLICO, PRIVADO = RAIZ / 'publico', RAIZ / 'privado'
IDIOMAS = ['es', 'ca', 'en']
RUTA = {'es': '', 'ca': 'ca/', 'en': 'en/'}
LOCALE = {'es': 'es_ES', 'ca': 'ca_ES', 'en': 'en_GB'}
MESES = {
    'es': 'Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic'.split(),
    'ca': 'Gen. Febr. Març Abr. Maig Juny Jul. Ag. Set. Oct. Nov. Des.'.split(),
    'en': 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(),
}


# ---------- Utilidades ----------

def leer(ruta):
    try:
        return json.loads(ruta.read_text(encoding='utf-8'))
    except json.JSONDecodeError as e:
        raise SystemExit(f'{ruta.relative_to(RAIZ)}: hay un error de formato en la línea {e.lineno}: {e.msg}')


def esc(t):
    return html.escape(str(t), quote=True)


def marcado(t):
    """Texto de contenido/ → HTML. Admite **negrita**, *cursiva* y [enlace](dirección); lo demás se escapa."""
    t = esc(t)
    t = re.sub(r'\[([^\]]+)\]\((https://[^)\s]*)\)', r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)
    t = re.sub(r'\[([^\]]+)\]\(([#/][^)\s]*)\)', r'<a href="\2">\1</a>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(\d) %|(\ba\.) (?=C\.)', lambda m: f'{m[1]}\u00a0%' if m[1] else f'{m[2]}\u00a0', t)   # «84 %» y «a. C.» no se parten
    return re.sub(r'\*(.+?)\*', r'<em>\1</em>', t)


def llano(t):
    """El mismo texto sin marcas, para atributos y datos estructurados."""
    return re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', str(t)).replace('*', '')


def mes(fecha, l):
    a, m = fecha.split('-')[:2]
    return f'{MESES[l][int(m) - 1]} {a}'


def duracion(segundos):
    m = round(segundos / 60)
    return f'{m} min' if m < 60 else f'{m // 60} h {m % 60} min'


def dia(fecha):
    a, m, d = fecha.split('-')
    largo = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
    return f'{int(d)} de {largo[int(m) - 1]} de {a}'


def huella(datos, n=8):
    return hashlib.sha256(datos if isinstance(datos, bytes) else datos.encode('utf-8')).hexdigest()[:n]


def rellenar(plantilla, textos, valores, bloques, l):
    """Sustituye {{t clave}} (texto), {{a clave}} (atributo), {{v nombre}} (valor) y {{b nombre}} (bloque)."""
    def cambia(m):
        tipo, clave = m.group(1), m.group(2)
        fuente = {'t': textos, 'a': textos, 'v': valores, 'b': bloques}[tipo]
        if clave not in fuente:
            raise SystemExit(f'La plantilla pide «{clave}» y no existe en contenido/ (tipo {tipo}, idioma {l})')
        x = fuente[clave]
        return {'t': lambda: marcado(x[l]), 'a': lambda: esc(llano(x[l])), 'v': lambda: esc(x), 'b': lambda: x}[tipo]()
    return re.sub(r'\{\{([tavb]) ([\w.\-]+)\}\}', cambia, plantilla)


# ---------- Piezas de la página ----------

FLECHA = '<span aria-hidden="true">↗</span>'
PLAY = ('<svg class="play" viewBox="0 0 24 17" aria-hidden="true"><rect width="24" height="17" rx="4" fill="currentColor"/>'
        '<path d="M9.6 4.6v7.8l6.8-3.9z" fill="var(--play)"/></svg>')


def imagen(base, anchos, sizes, ancho, alto, alt='', extra=''):
    """Imagen en AVIF con varios tamaños y JPG de reserva."""
    srcset = ', '.join(f'/{base}-{a}.avif {a}w' for a in anchos)
    return (f'<picture><source type="image/avif" srcset="{srcset}" sizes="{sizes}">'
            f'<img src="/{base}.jpg" width="{ancho}" height="{alto}" alt="{esc(alt)}"{extra}></picture>')


def externo(url, clase, dentro):
    return f'<a class="{clase}" href="{esc(url)}" target="_blank" rel="noopener">{dentro}</a>'


def bloque_temas(V, T, l, propias):
    """propias: {id de YouTube: página} de los vídeos que ya tienen la suya, con sus fuentes."""
    columnas = []
    for t in V['temas']:
        videos = ''
        for v in (v for v in V['videos'] if v['tema'] == t['id']):
            fuentes = ''
            if v['id'] in propias:
                texto = T['vid.pagina' if paginas.capitulos(propias[v['id']]) else 'vid.resumen'][l]
                fuentes = f'<a class="ver-fuentes" href="/{propias[v["id"]]["ruta"]}/">{marcado(texto)}<span class="oculto">: {marcado(v["titulo"][l])}</span></a>'
                v = {**v, 'bibliografia': False}   # ya lo dice el enlace
            videos += f'\n            <li>{externo("https://www.youtube.com/watch?v=" + v["id"], "video", tarjeta(v, T, l))}{fuentes}</li>'
        columnas.append(f'''<div class="tema-col" id="tema-{t['id']}">
          <h3>{marcado(t['nombre'][l])}</h3>
          <ul>{videos}
          </ul>
        </div>''')
    return '\n        '.join(columnas)


def tarjeta(v, T, l):
    img = imagen(f'videos/{v["id"]}', [320, 640], '(max-width: 860px) 42vw, 380px', 640, 360, '', ' loading="lazy"')
    datos = [v['nota'][l]] if v.get('nota') else []
    datos += [duracion(v['segundos']), v['fecha'][:4]] + ([T['vid.biblio'][l]] if v.get('bibliografia') else [])
    return (f'<span class="miniatura">{img}{PLAY}</span><span class="video-texto"><span class="video-titulo">{marcado(v["titulo"][l])}</span>'
            f'<span class="video-datos">{marcado(" · ".join(datos))}</span></span>')


def bloque_relacionados(p, S, V, T, l, propias):
    """«Sigue por aquí»: hasta tres vídeos, primero los del mismo tema y los que ya tienen página."""
    otros = [v for v in V['videos'] if v['id'] != p['video']]
    otros.sort(key=lambda v: (v['tema'] != p['tema'], v['id'] not in propias))
    fichas = ''
    for v in otros[:3]:
        dentro = tarjeta(v, T, l)
        ficha = f'<a class="video" href="/{propias[v["id"]]["ruta"]}/">{dentro}</a>' if v['id'] in propias else externo('https://www.youtube.com/watch?v=' + v['id'], 'video', dentro)
        fichas += f'\n    <li>{ficha}</li>'
    suscribirse = externo(S['canal']['url'] + '?sub_confirmation=1', 'boton yt', f'{PLAY}<span>{marcado(T["vid.sub"][l])}</span>')
    return f'''<section class="relacionados">
  <h2>Sigue por aquí</h2>
  <ul>{fichas}
  </ul>
  <p class="acciones">{suscribirse}</p>
</section>'''


def boton_ver(url, T, l, de, clave=None):
    """«Ver episodio ↗». El nombre del programa va oculto a la vista, para quien navega con lector de pantalla."""
    texto = T[clave or ('listen' if 'spotify.com' in url else 'watch')][l]
    return externo(url, 'ver', f'{marcado(texto)}<span class="oculto">: {marcado(de)}</span> {FLECHA}')


def bloque_soma(E, T, l):
    salida = []
    for x in E['soma']:
        arriba = T['type.debate'][l] if x.get('tipo') == 'debate' else mes(x['fecha'], l)
        salida.append(f'''<li class="invitado produccion">
          <span class="fecha">{marcado(arriba)}</span>
          <h3>{marcado(x['titulo'][l])}</h3>
          <p class="tema">{marcado(x['detalle'][l])}</p>
          {boton_ver(x['enlace'], T, l, x['titulo'][l])}
        </li>''')
    return '\n        '.join(salida)


def bloque_invitado(lista, T, l):
    salida = []
    for x in lista:
        fechas = ' · '.join(mes(f, l) for f in x['fechas'])
        if len(x['enlaces']) == 1:
            ver = boton_ver(x['enlaces'][0], T, l, x['programa'])
        else:
            ver = '<div class="vers">' + ''.join(boton_ver(u, T, l, x['programa'], f'v{i}') for i, u in enumerate(x['enlaces'], 1)) + '</div>'
        salida.append(f'''<li class="invitado">
          <span class="fecha">{fechas}</span>
          <h3>{marcado(x['programa'])}</h3>
          <p class="tema">{marcado(x['tema'][l])}</p>
          {ver}
        </li>''')
    return '\n        '.join(salida)


# ---------- Cabecera, buscadores y seguridad ----------

def datos_estructurados(S, l, fecha):
    web, p, seo = S['web'], S['persona'], S['seo'][l]
    yo = web + '#aleix'
    pagina = web + RUTA[l]
    return {'@context': 'https://schema.org', '@graph': [
        {
            '@type': 'Person', '@id': yo,
            'name': p['nombre'], 'givenName': p['nombre_pila'], 'familyName': p['apellidos'], 'alternateName': S['marca'],
            'jobTitle': seo['oficio'], 'description': seo['persona'], 'url': web, 'image': web + 'aleix.jpg',
            'contactPoint': {'@type': 'ContactPoint', 'contactType': 'press', 'url': web + '#contacto'},
            'homeLocation': {'@type': 'Place', 'name': p['ciudad']},
            'alumniOf': [{'@type': 'CollegeOrUniversity', 'name': n} for n in p['formacion']],
            'knowsAbout': seo['temas'],
            'affiliation': {'@type': 'Organization', 'name': S['soma']['nombre'], 'url': S['soma']['url'], 'sameAs': [S['soma']['canal']]},
            'sameAs': [r['url'] for r in S['redes']] + ['https://www.youtube.com/channel/' + S['canal']['id']],
        },
        {
            '@type': 'WebSite', '@id': web + '#web', 'url': web, 'name': S['marca'],
            'alternateName': ['Polilla de Darwin', p['nombre']], 'inLanguage': IDIOMAS, 'publisher': {'@id': yo},
        },
        {
            '@type': 'ProfilePage', '@id': pagina + '#pagina', 'url': pagina, 'name': seo['titulo'], 'description': seo['descripcion'],
            'inLanguage': l, 'isPartOf': {'@id': web + '#web'}, 'mainEntity': {'@id': yo},
            'primaryImageOfPage': web + 'og.jpg', 'dateModified': fecha,
        },
    ]}


def politica(css, marcos=''):
    """Política de seguridad: solo se carga lo que está en la propia web."""
    h = base64.b64encode(hashlib.sha256(css.encode('utf-8')).digest()).decode()
    return ("default-src 'none'; script-src 'self'; style-src 'sha256-" + h + "'; img-src 'self' data:; font-src 'self'; connect-src 'self'; "
            + (f'frame-src {marcos}; ' if marcos else '') + "base-uri 'none'; form-action 'none'")


def cabeza(S, l, css, titulo, descripcion, url, ld, scripts, tipo='profile', alternos=(), imagen_og=None, robots=None, marcos='', rss=False):
    web, seo = S['web'], S['seo'][l]
    enlaces = ''.join(f'<link rel="alternate" hreflang="{x}" href="{web + RUTA[x]}">\n' for x in alternos)
    if alternos:
        enlaces += f'<link rel="alternate" hreflang="x-default" href="{web}">\n'
    if rss:
        enlaces += f'<link rel="alternate" type="application/atom+xml" title="{esc(S["marca"])}" href="/feed.xml">\n'
    otros = ''.join(f'<meta property="og:locale:alternate" content="{LOCALE[x]}">\n' for x in alternos if x != l)
    perfil = (f'<meta property="profile:first_name" content="{esc(S["persona"]["nombre_pila"])}">\n'
              f'<meta property="profile:last_name" content="{esc(S["persona"]["apellidos"])}">\n') if tipo == 'profile' else ''
    og = imagen_og or (web + 'og.jpg', 1200, 630, seo['imagen_alt'])
    datos = json.dumps(ld, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    guiones = '\n'.join(f'<script src="/{n}?v={huella(js)}" defer></script>' for n, js in scripts)
    return f'''<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{politica(css, marcos)}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#f4f0e6">
<title>{esc(titulo)}</title>
<meta name="description" content="{esc(descripcion)}">
<meta name="author" content="{esc(S['persona']['nombre'])}">
<meta name="robots" content="{robots or 'index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1'}">
<link rel="canonical" href="{url}">
{enlaces}<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preload" href="/fuentes/source-serif-4.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fuentes/public-sans.woff2" as="font" type="font/woff2" crossorigin>
<meta property="og:type" content="{tipo}">
<meta property="og:site_name" content="{esc(S['marca'])}">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(descripcion)}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="{LOCALE[l]}">
{otros}<meta property="og:image" content="{og[0]}">
<meta property="og:image:width" content="{og[1]}">
<meta property="og:image:height" content="{og[2]}">
<meta property="og:image:alt" content="{esc(og[3])}">
{perfil}<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="{S['canal']['usuario']}">
<meta name="twitter:creator" content="{S['canal']['usuario']}">
<style>{css}</style>
<script type="application/ld+json">{datos}</script>
{guiones}'''


def selector_idiomas(S, l):
    enlaces = ''
    for x in IDIOMAS:
        actual = ' aria-current="page"' if x == l else ''
        enlaces += f'<a href="/{RUTA[x]}" hreflang="{x}" lang="{x}"{actual}>{x.upper()}</a>'
    return f'<nav class="idiomas" aria-label="{esc(S["seo"][l]["idioma"])}">{enlaces}</nav>'


def comprimir_css(css):
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    partes = re.split(r'("(?:[^"\\]|\\.)*")', css)          # no se toca lo que va entre comillas
    for i in range(0, len(partes), 2):
        partes[i] = re.sub(r'\s*([{};,>])\s*', r'\1', re.sub(r'\s+', ' ', partes[i])).replace(';}', '}')
        partes[i] = re.sub(r'(?<=[a-z\-]):\s+', ':', partes[i])
    return ''.join(partes).strip()


# ---------- Archivos para buscadores ----------

def mapa(S, fechas, interiores):
    alternos = ''.join(f'\n    <xhtml:link rel="alternate" hreflang="{x}" href="{S["web"] + RUTA[x]}"/>' for x in IDIOMAS) + \
        f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{S["web"]}"/>'
    urls = ''.join(f'\n  <url>\n    <loc>{S["web"] + RUTA[l]}</loc>\n    <lastmod>{fechas[l]["fecha"]}</lastmod>{alternos}\n  </url>' for l in IDIOMAS)
    urls += ''.join(f'\n  <url>\n    <loc>{S["web"]}{p["ruta"]}/</loc>\n    <lastmod>{p["actualizado"]}</lastmod>\n  </url>' for p in interiores)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            f'xmlns:xhtml="http://www.w3.org/1999/xhtml">{urls}\n</urlset>\n')


def canal_rss(S, interiores):
    """feed.xml: la audiencia puede seguir la web sin depender de YouTube ni de ninguna red."""
    web, lista = S['web'], sorted((p for p in interiores if p['tipo'] == 'video'), key=lambda p: p.get('publicado', p['actualizado']), reverse=True)
    entradas = ''.join(f'''
  <entry>
    <id>{web}{p['ruta']}/</id>
    <title>{esc(llano(p['titulo']))}</title>
    <link href="{web}{p['ruta']}/"/>
    <published>{p.get('publicado', p['actualizado'])}T00:00:00Z</published>
    <updated>{p['actualizado']}T00:00:00Z</updated>
    <summary>{esc(p['descripcion'])}</summary>
  </entry>''' for p in lista)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="es">
  <id>{web}</id>
  <title>{esc(S['marca'])}</title>
  <link rel="self" href="{web}feed.xml"/>
  <link href="{web}"/>
  <author><name>{esc(S['persona']['nombre'])}</name></author>
  <updated>{lista[0]['actualizado']}T00:00:00Z</updated>{entradas}
</feed>
'''


def resumen_ia(S, V, E, propias):
    """llms.txt: resumen en texto. Google no lo usa; otros asistentes pueden leerlo. Sale solo de contenido/."""
    p, seo, web = S['persona'], S['seo'], S['web']
    lineas = [f'# {S["marca"]} · {p["nombre"]}', '', f'> {seo["es"]["persona"]}', '', '## Datos', '',
              f'- Nombre: {p["nombre"]} (en redes: {S["canal"]["usuario"]})', f'- {seo["es"]["oficio"]}, {p["ciudad"]}',
              f'- Formación: {"; ".join(p["formacion"])}', f'- Contacto: {web}#contacto', '',
              '## Canales', '', f'- [Web]({web}), también en [catalán]({web}ca/) y en [inglés]({web}en/)']
    lineas += [f'- [{r["nombre"]}]({r["url"]})' for r in S['redes']]
    for t in V['temas']:
        lineas += ['', f'## Vídeos · {t["nombre"]["es"]}', '']
        for v in (v for v in V['videos'] if v['tema'] == t['id']):
            fuentes = f'. Con sus fuentes: {web}{propias[v["id"]]["ruta"]}/' if v['id'] in propias else ''
            lineas.append(f'- [{llano(v["titulo"]["es"])}](https://www.youtube.com/watch?v={v["id"]}) ({v["fecha"][:4]}){fuentes}')
    lineas += ['', '## Entrevistas como invitado', '']
    lineas += [f'- {x["programa"]}: {llano(x["tema"]["es"])}. ' + ' '.join(x['enlaces']) for x in E['invitado']]
    lineas += ['', '## In English', '', seo['en']['persona'], '']
    return '\n'.join(lineas)


# ---------- Comprobación del contenido ----------

def ordenar(plantilla, orden):
    """Coloca las secciones de la portada en el orden de sitio.json y alterna el fondo."""
    patron = re.compile(r'  <section class="seccion" id="([\w-]+)">\n.*?\n  </section>\n', re.S)
    hallados = list(patron.finditer(plantilla))
    trozos = {m[1]: m[0] for m in hallados}
    if sorted(trozos) != sorted(orden):
        raise SystemExit(f'sitio.json · orden: tiene que incluir exactamente estas secciones: {", ".join(trozos)}')
    nuevo = '\n'.join(trozos[i].replace('class="seccion"', 'class="seccion alterna"', 1) if n % 2 else trozos[i] for n, i in enumerate(orden))
    return plantilla[:hallados[0].start()] + nuevo + plantilla[hallados[-1].end():]


def revisar_contenido(S, T, V, E):
    fallos = []

    def tri(x, donde):
        for l in IDIOMAS:
            if not isinstance(x, dict) or not str(x.get(l, '')).strip():
                fallos.append(f'{donde}: falta el texto en «{l}»')

    for k, x in T.items():
        tri(x, f'textos.json · {k}')
    temas = {t['id'] for t in V['temas']}
    for t in V['temas']:
        tri(t['nombre'], f'videos.json · tema {t["id"]}')
    vistos = set()
    for v in V['videos']:
        d = f'videos.json · {v.get("id")}'
        if not re.fullmatch(r'[\w-]{11}', v.get('id', '')):
            fallos.append(f'{d}: el identificador de YouTube tiene que tener 11 caracteres')
        if v['id'] in vistos:
            fallos.append(f'{d}: está repetido')
        vistos.add(v['id'])
        if v.get('tema') not in temas:
            fallos.append(f'{d}: el tema «{v.get("tema")}» no existe')
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v.get('fecha', '')):
            fallos.append(f'{d}: la fecha tiene que ser AAAA-MM-DD')
        for a in ('.jpg', '-320.avif', '-640.avif'):
            if not (ESTATICOS / 'videos' / (v['id'] + a)).exists():
                fallos.append(f'{d}: falta la miniatura estaticos/videos/{v["id"]}{a}')
        tri(v['titulo'], d)
    for i, x in enumerate(E['soma'], 1):
        tri(x['titulo'], f'entrevistas.json · soma {i}')
        tri(x['detalle'], f'entrevistas.json · soma {i}')
    for x in E['invitado']:
        tri(x['tema'], f'entrevistas.json · {x["programa"]}')
    for l in IDIOMAS:
        for k in ('titulo', 'descripcion', 'oficio', 'persona', 'imagen_alt'):
            if not S['seo'][l].get(k):
                fallos.append(f'sitio.json · seo {l}: falta «{k}»')
    if fallos:
        raise SystemExit('El contenido tiene errores. No se ha generado nada:\n- ' + '\n- '.join(fallos))


# ---------- Generar ----------

def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding='utf-8', newline='\n')


def construir(destino=None, hoy=None, borradores=False):
    destino = destino or (PRIVADO / 'vista-previa' if borradores else PUBLICO)
    hoy = hoy or date.today().isoformat()
    S, T, V, E = (leer(CONTENIDO / f) for f in ('sitio.json', 'textos.json', 'videos.json', 'entrevistas.json'))
    referencias = leer(CONTENIDO / 'referencias.json')
    if borradores and (PRIVADO / 'referencias.json').exists():
        referencias = {**leer(PRIVADO / 'referencias.json'), **referencias}
    revisar_contenido(S, T, V, E)

    interiores = [paginas.leer(f) for f in sorted((CONTENIDO / 'paginas').glob('*.md'))]
    fallos = [x for p in interiores for x in paginas.revisar(p, referencias, publicar=True)]
    if borradores:
        nuevos = [paginas.leer(f) for f in sorted((PRIVADO / 'borradores').glob('*.md'))]
        fallos += [x for p in nuevos for x in paginas.revisar(p, referencias, publicar=False)]
        interiores += nuevos
    rutas = [p['ruta'] for p in interiores]
    fallos += [f'La dirección /{x}/ está repetida' for x in {x for x in rutas if rutas.count(x) > 1}]
    ficha = {v['id']: v for v in V['videos']}
    fallos += [f'{p["archivo"]}: «{k}» dice {p.get(k)} y en videos.json es {ficha[p["video"]][k]}' for p in interiores if p.get('video') in ficha
               for k in ('tema', 'fecha', 'segundos') if str(ficha[p['video']][k]) != p.get(k)]
    if fallos:
        raise SystemExit('Hay páginas con errores. No se ha generado nada:\n- ' + '\n- '.join(fallos))

    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(ESTATICOS, destino)
    pieza = lambda n: (PLANTILLAS / n).read_text(encoding='utf-8')
    base = pieza('estilos.css')
    css = comprimir_css(base)
    js = pieza('polilla.js')
    escribir(destino / 'polilla.js', js)

    simbolos = pieza('simbolos.svg').strip()
    valores = {'nombre': S['persona']['nombre'], 'ciudad': S['persona']['ciudad'], 'correo': S['persona']['correo'], 'marca': S['marca'],
               'canal': S['canal']['url'], 'canal_usuario': S['canal']['usuario']}
    propias = {p['video']: p for p in interiores if p['tipo'] == 'video'}
    pie = ''.join(f'<a class="etiqueta" href="/{p["ruta"]}/">{esc(p["pie"])}</a>' for p in interiores if p.get('pie'))
    rss = bool(propias)
    if rss:
        pie += '<a class="etiqueta" href="/feed.xml">RSS</a>'
        escribir(destino / 'feed.xml', canal_rss(S, interiores))

    # Portada en cada idioma
    orden = S.get('orden_propuesto') if borradores and S.get('orden_propuesto') else S['orden']
    plantilla = ordenar(pieza('inicio.html'), orden)
    ruta_fechas = CONTENIDO / 'fechas.json'
    fechas = leer(ruta_fechas) if ruta_fechas.exists() else {}
    destacadas = [x for x in E['invitado'] if x.get('destacada')]
    resto = [x for x in E['invitado'] if not x.get('destacada')]
    for l in IDIOMAS:
        seo = S['seo'][l]
        bloques = {
            'simbolos': simbolos, 'play': PLAY, 'flecha': FLECHA, 'idiomas': selector_idiomas(S, l), 'pie': pie,
            'temas': bloque_temas(V, T, l, propias), 'soma': bloque_soma(E, T, l),
            'retrato': imagen('aleix', [320, 480, 640], '(max-width: 860px) 150px, 414px', 640, 800, llano(T['about.alt'][l]), ' fetchpriority="high"'),
            'retrato_sobre': imagen('aleix-podcast', [320, 480, 640], '(max-width: 860px) 240px, 320px', 800, 1208, llano(T['about.alt'][l]), ' loading="lazy"'),
            'franja': '\n        '.join(f'<li><a href="{esc(x["enlace"])}" target="_blank" rel="noopener">{esc(x["nombre"])}</a></li>' for x in E['franja']),
            'invitado_destacado': bloque_invitado(destacadas, T, l), 'invitado_resto': bloque_invitado(resto, T, l),
            'mas_entrevistas': marcado(T['ch.more'][l].replace('{n}', str(len(resto)))),
            'conversaciones': '\n          '.join(
                '<li>' + externo(x['enlace'], 'fila-col', f'<span class="n">{esc(x["nombre"])}</span><span class="f" aria-hidden="true">↗</span>') + '</li>'
                for x in E['conversaciones']),
            'redes': '\n            '.join(
                f'<li><a href="{esc(r["url"])}" target="_blank" rel="noopener"><span class="red">{esc(r["nombre"])}</span><span class="usuario">{esc(r["usuario"])} {FLECHA}</span></a></li>'
                for r in S['redes']),
        }

        def portada(fecha):
            cab = cabeza(S, l, css, seo['titulo'], seo['descripcion'], S['web'] + RUTA[l], datos_estructurados(S, l, fecha), [('polilla.js', js)],
                         alternos=IDIOMAS, robots='noindex, nofollow' if borradores else None, rss=rss)
            return rellenar(plantilla, T, {**valores, 'idioma': l}, {**bloques, 'cabeza': cab}, l)

        # La fecha de «última modificación» solo cambia si cambia la página
        h = huella(portada(''), 16)
        fecha = fechas.get(l, {}).get('fecha')
        if fechas.get(l, {}).get('huella') != h:
            fecha = hoy
            if not borradores:
                fechas[l] = {'huella': h, 'fecha': hoy}
        escribir(destino / RUTA[l] / 'index.html', portada(fecha))

    # Páginas interiores
    if interiores:
        css_pagina = comprimir_css(base + pieza('pagina.css'))
        js_video = pieza('video.js')
        molde = pieza('pagina.html')
        temas = {t['id']: t['nombre'] for t in V['temas']}
        if propias:
            escribir(destino / 'video.js', js_video)
        for p in interiores:
            l, video = p['idioma'], p['tipo'] == 'video'
            url = f'{S["web"]}{p["ruta"]}/'
            ctx = {'marcado': marcado, 'esc': esc, 'play': PLAY, 'referencias': referencias, 'dia': dia, 'actualizado': dia(p['actualizado'])}
            if video:
                oficio = S['seo'][l]['oficio'].split()[0].lower()   # solo «biólogo»: en el móvil cabe en una línea
                ctx.update(autor=f'<a href="/{RUTA[l]}#sobre-mi" rel="author">{esc(S["persona"]["nombre"])}</a>, {esc(oficio)}')
                ctx.update(relacionados=bloque_relacionados(p, S, V, T, l, propias), tema=marcado(temas[p['tema']][l]), duracion=duracion(int(p['segundos'])), fecha=dia(p['fecha']),
                           imagen=imagen(f'videos/{p["video"]}', [320, 640], '(max-width: 800px) 100vw, 760px', 640, 360, '', ' fetchpriority="high"'))
            cab = cabeza(S, l, css_pagina, f'{llano(p["titulo"])} | {S["marca"]}', p['descripcion'], url,
                         paginas.datos_estructurados(p, S['web'], url, S['persona']['nombre'], llano), [('video.js', js_video)] if video else [],
                         tipo='video.other' if video else 'article',
                         imagen_og=(f'{S["web"]}videos/{p["video"]}.jpg', 640, 360, llano(p['titulo'])) if video else None,
                         robots='noindex, nofollow' if borradores or p.get('buscadores') == 'no' else None,
                         marcos='https://www.youtube-nocookie.com' if video else '', rss=rss)
            html_pagina = rellenar(molde, T, {**valores, 'idioma': l, 'ruta_idioma': RUTA[l]},
                                   {'cabeza': cab, 'simbolos': simbolos, 'play': PLAY, 'articulo': paginas.articulo(p, ctx), 'pie': pie}, l)
            escribir(destino / p['ruta'] / 'index.html', html_pagina)

    css404 = comprimir_css(pieza('error404.css'))
    escribir(destino / '404.html', rellenar(pieza('error404.html'), T, valores, {'css': css404, 'politica': politica(css404)}, 'es'))
    escribir(destino / 'sitemap.xml', mapa(S, fechas, [p for p in interiores if p.get('buscadores') != 'no']))
    escribir(destino / 'llms.txt', resumen_ia(S, V, E, propias))
    if borradores:
        escribir(destino / 'robots.txt', 'User-agent: *\nDisallow: /\n')
    else:
        nuevo = json.dumps(fechas, ensure_ascii=False, indent=2) + '\n'
        if not ruta_fechas.exists() or ruta_fechas.read_text(encoding='utf-8') != nuevo:
            escribir(ruta_fechas, nuevo)
    return destino


def servir(carpeta, puerto=8000):
    import functools
    import http.server
    import webbrowser
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(carpeta))
    with http.server.ThreadingHTTPServer(('127.0.0.1', puerto), manejador) as s:
        print(f'Web abierta en http://127.0.0.1:{puerto}  (cierra esta ventana para terminar)')
        webbrowser.open(f'http://127.0.0.1:{puerto}')
        s.serve_forever()


if __name__ == '__main__':
    a = argparse.ArgumentParser(description='Genera la web de La Polilla de Darwin')
    a.add_argument('--ver', action='store_true', help='abrirla en el navegador')
    a.add_argument('--borradores', action='store_true', help='incluir los borradores privados (no se publica)')
    a = a.parse_args()
    try:
        salida = construir(borradores=a.borradores)
    except SystemExit as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    print(f'Web generada en {salida.relative_to(RAIZ)} ({sum(1 for f in salida.rglob("*") if f.is_file())} archivos)')
    if a.ver:
        servir(salida, 8001 if a.borradores else 8000)
