"""Genera la web en tres idiomas y los archivos para buscadores e IA.

Uso (desde la carpeta de la web):  python herramientas/construir.py

- index.html es la plantilla (castellano). Los textos de los tres idiomas
  están en herramientas/traducciones.json; los datos de SEO, aquí abajo.
- Genera: index.html (es), ca/index.html, en/index.html y sitemap.xml.
Ejecutarlo siempre después de cambiar textos o vídeos.
"""
import html
import json
import re
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = 'https://polilladedarwin.com/'
HOY = date.today().isoformat()
IDIOMAS = ['es', 'ca', 'en']
RUTA = {'es': '', 'ca': 'ca/', 'en': 'en/'}
LOCALE = {'es': 'es_ES', 'ca': 'ca_ES', 'en': 'en_GB'}

SEO = {
    'es': {
        'title': 'Aleix Canamasas Font · Biólogo y divulgador | La Polilla de Darwin',
        'desc': 'Aleix Canamasas Font, biólogo y divulgador científico. Vídeos sobre evolución humana, amor y pareja, poder y naturaleza en el canal La Polilla de Darwin.',
        'job': 'Biólogo y divulgador científico',
        'person': 'Biólogo especializado en antropología biológica y psicología evolucionista. Divulga sobre evolución humana, pareja, poder y naturaleza en YouTube como La Polilla de Darwin y es cofundador del programa SOMA.',
        'knows': ['Biología evolutiva', 'Antropología biológica', 'Psicología evolucionista', 'Evolución humana', 'Comportamiento humano', 'Selección sexual', 'Relaciones de pareja', 'Divulgación científica'],
        'img_alt': 'Aleix Canamasas Font, biólogo y divulgador · La Polilla de Darwin',
        'idiomas': 'Idioma',
    },
    'ca': {
        'title': 'Aleix Canamasas Font · Biòleg i divulgador | La Polilla de Darwin',
        'desc': 'Aleix Canamasas Font, biòleg i divulgador científic. Vídeos sobre evolució humana, amor i parella, poder i natura al canal La Polilla de Darwin.',
        'job': 'Biòleg i divulgador científic',
        'person': 'Biòleg especialitzat en antropologia biològica i psicologia evolucionista. Divulga sobre evolució humana, parella, poder i natura a YouTube com a La Polilla de Darwin i és cofundador del programa SOMA.',
        'knows': ['Biologia evolutiva', 'Antropologia biològica', 'Psicologia evolucionista', 'Evolució humana', 'Comportament humà', 'Selecció sexual', 'Relacions de parella', 'Divulgació científica'],
        'img_alt': 'Aleix Canamasas Font, biòleg i divulgador · La Polilla de Darwin',
        'idiomas': 'Idioma',
    },
    'en': {
        'title': 'Aleix Canamasas Font · Biologist and science communicator | La Polilla de Darwin',
        'desc': 'Aleix Canamasas Font, biologist and science communicator from Barcelona. Videos (in Spanish) on human evolution, love and relationships, power and nature.',
        'job': 'Biologist and science communicator',
        'person': 'Biologist specialising in biological anthropology and evolutionary psychology. He explains human evolution, relationships, power and nature on YouTube as La Polilla de Darwin and is a co-founder of the SOMA show.',
        'knows': ['Evolutionary biology', 'Biological anthropology', 'Evolutionary psychology', 'Human evolution', 'Human behaviour', 'Sexual selection', 'Romantic relationships', 'Science communication'],
        'img_alt': 'Aleix Canamasas Font, biologist and science communicator · La Polilla de Darwin',
        'idiomas': 'Language',
    },
}

REDES = [
    'https://www.youtube.com/@polilladedarwin',
    'https://www.instagram.com/polilladedarwin/',
    'https://www.tiktok.com/@polilladedarwin',
    'https://x.com/polilladedarwin',
    'https://es.linkedin.com/in/aleix-canamasas-font-b9b039157',
]

# Vídeos destacados: id, fecha de publicación, duración en segundos, tema
VIDEOS = [
    ('VXKp6XEykh8', '2026-02-16', 586, 'pareja'),
    ('EV5StmyBZJk', '2022-05-20', 766, 'pareja'),
    ('_OnATvrjlMo', '2022-12-20', 770, 'pareja'),
    ('Seqkd677ZBg', '2025-12-25', 8343, 'poder'),
    ('aPJSSO-wbZQ', '2022-09-25', 666, 'poder'),
    ('EUGbVY77FvM', '2022-10-02', 1105, 'poder'),
    ('WEzhFUjOLog', '2026-01-29', 4460, 'naturaleza'),
    ('qvB88IqPD1E', '2026-08-07', 2937, 'naturaleza'),
    ('LWLT_ArAmvY', '2026-02-12', 493, 'naturaleza'),
]
# Textos que usa el JavaScript de la página (el resto se escribe en el HTML)
CLAVES_JS = ['plate.typica', 'plate.carbonaria', 'plate.aria.typica', 'plate.aria.carbonaria', 'ct.copied', 'ct.fail']


def esc(t):
    return html.escape(t, quote=True)


def url(l):
    return WEB + RUTA[l]


def datos_estructurados(l, T):
    S = SEO[l]
    yo = WEB + '#aleix'
    videos = [{
        '@type': 'VideoObject',
        'name': T['vid.' + v],
        'description': f"{T['tema.' + tema]} · {T['vid.' + v]}",
        'thumbnailUrl': [f'{WEB}videos/{v}.jpg', f'https://i.ytimg.com/vi/{v}/hqdefault.jpg'],
        'uploadDate': fecha,
        'duration': f'PT{seg // 60}M{seg % 60}S',
        'embedUrl': f'https://www.youtube.com/embed/{v}',
        'url': f'https://www.youtube.com/watch?v={v}',
        'inLanguage': 'es',
        'author': {'@id': yo},
    } for v, fecha, seg, tema in VIDEOS]
    grafo = [
        {
            '@type': 'Person', '@id': yo,
            'name': 'Aleix Canamasas Font', 'givenName': 'Aleix', 'familyName': 'Canamasas Font',
            'jobTitle': S['job'], 'description': S['person'],
            'url': WEB, 'image': WEB + 'aleix.jpg',
            'contactPoint': {'@type': 'ContactPoint', 'contactType': 'press', 'url': WEB + '#contacto'},
            'homeLocation': {'@type': 'Place', 'name': 'Barcelona'},
            'alumniOf': [
                {'@type': 'CollegeOrUniversity', 'name': 'Universitat de Vic - Universitat Central de Catalunya (UVic)'},
                {'@type': 'CollegeOrUniversity', 'name': 'Universitat de Barcelona (UB)'},
                {'@type': 'CollegeOrUniversity', 'name': 'Universitat Autònoma de Barcelona (UAB)'},
            ],
            'knowsAbout': S['knows'],
            'affiliation': {'@type': 'Organization', 'name': 'SOMA', 'url': 'https://www.youtube.com/@SOMAprograma'},
            'sameAs': REDES,
        },
        {
            '@type': 'WebSite', '@id': WEB + '#web', 'url': WEB,
            'name': 'La Polilla de Darwin', 'alternateName': ['Polilla de Darwin', 'Aleix Canamasas Font'],
            'inLanguage': IDIOMAS, 'publisher': {'@id': yo},
        },
        {
            '@type': 'ProfilePage', '@id': url(l) + '#pagina', 'url': url(l),
            'name': S['title'], 'description': S['desc'], 'inLanguage': l,
            'isPartOf': {'@id': WEB + '#web'}, 'mainEntity': {'@id': yo}, 'about': {'@id': yo},
            'primaryImageOfPage': WEB + 'og.jpg', 'dateModified': HOY,
            'video': videos,
        },
    ]
    return json.dumps({'@context': 'https://schema.org', '@graph': grafo}, ensure_ascii=False, indent=1)


def cabecera_seo(l, T):
    S = SEO[l]
    alternos = ''.join(f'<link rel="alternate" hreflang="{x}" href="{url(x)}">\n' for x in IDIOMAS)
    otros = ''.join(f'<meta property="og:locale:alternate" content="{LOCALE[x]}">\n' for x in IDIOMAS if x != l)
    return f'''<!-- SEO: lo genera herramientas/construir.py -->
<title>{esc(S['title'])}</title>
<meta name="description" content="{esc(S['desc'])}">
<meta name="author" content="Aleix Canamasas Font">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<link rel="canonical" href="{url(l)}">
{alternos}<link rel="alternate" hreflang="x-default" href="{WEB}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="profile">
<meta property="og:site_name" content="La Polilla de Darwin">
<meta property="og:title" content="{esc(S['title'])}">
<meta property="og:description" content="{esc(S['desc'])}">
<meta property="og:url" content="{url(l)}">
<meta property="og:locale" content="{LOCALE[l]}">
{otros}<meta property="og:image" content="{WEB}og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(S['img_alt'])}">
<meta property="profile:first_name" content="Aleix">
<meta property="profile:last_name" content="Canamasas Font">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:site" content="@polilladedarwin">
<meta name="twitter:creator" content="@polilladedarwin">
<script type="application/ld+json">
{datos_estructurados(l, T)}
</script>
<!-- /SEO -->'''


def selector_idiomas(l):
    base = '../' if RUTA[l] else ''
    enlaces = ''.join(
        f'<a href="{(base + RUTA[x]) or "./"}" hreflang="{x}" lang="{x}"{" aria-current=\"page\"" if x == l else ""}>{x.upper()}</a>'
        for x in IDIOMAS)
    return f'<!-- IDIOMAS --><nav class="idiomas" aria-label="{SEO[l]["idiomas"]}">{enlaces}</nav><!-- /IDIOMAS -->'


def traducir(s, T, l):
    def texto(m):
        tag, antes, tipo, clave, despues, _ = m.groups()
        if clave not in T:
            raise KeyError(f'Falta la traducción "{clave}" ({l})')
        v = T[clave] if tipo == '-html' else esc(T[clave])
        return f'<{tag}{antes} data-i18n{tipo}="{clave}"{despues}>{v}</{tag}>'
    s = re.sub(r'<(\w+)\b([^>]*?) data-i18n(|-html)="([^"]+)"([^>]*)>(.*?)</\1>', texto, s, flags=re.S)
    for attr, nombre in (('aria', 'aria-label'), ('alt', 'alt'), ('ph', 'placeholder')):
        def atributo(m):
            etiqueta, clave = m.group(0), m.group(1)
            etiqueta = re.sub(r'\s%s="[^"]*"' % nombre, '', etiqueta)
            return etiqueta.replace(f' data-i18n-{attr}=', f' {nombre}="{esc(T[clave])}" data-i18n-{attr}=', 1)
        s = re.sub(r'<[^>]*\sdata-i18n-%s="([^"]+)"[^>]*>' % attr, atributo, s)
    return s


def construir():
    plantilla = (RAIZ / 'index.html').read_text(encoding='utf-8')
    TR = json.loads((RAIZ / 'herramientas' / 'traducciones.json').read_text(encoding='utf-8'))
    for l in IDIOMAS:
        T = {**TR['es'], **TR[l]}
        s = traducir(plantilla, T, l)
        s = re.sub(r'<html lang="[^"]*"', f'<html lang="{l}"', s, count=1)
        s = re.sub(r'<!-- SEO:.*?<!-- /SEO -->', lambda m: cabecera_seo(l, T), s, count=1, flags=re.S)
        s = re.sub(r'<!-- IDIOMAS -->.*?<!-- /IDIOMAS -->', lambda m: selector_idiomas(l), s, count=1, flags=re.S)
        js = {x: {k: TR[x][k] for k in CLAVES_JS if k in TR[x]} for x in IDIOMAS}
        s = re.sub(r'/\*I18N\*/.*?/\*/I18N\*/', lambda m: '/*I18N*/' + json.dumps(js, ensure_ascii=False) + '/*/I18N*/', s, count=1, flags=re.S)
        if RUTA[l]:
            s = re.sub(r'\b(src|href)="(?![a-z]+:|#|/|\.\./)([^"]+)"',
                       lambda m: f'{m[1]}="../{m[2]}"' if not m[2].startswith(('./', 'ca/', 'en/')) else m[0], s)
        destino = RAIZ / RUTA[l] / 'index.html'
        destino.parent.mkdir(exist_ok=True)
        destino.write_text(s, encoding='utf-8', newline='\n')
        print('ok', destino.relative_to(RAIZ))

    alternos = lambda: ''.join(f'\n    <xhtml:link rel="alternate" hreflang="{x}" href="{url(x)}"/>' for x in IDIOMAS) + \
        f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{WEB}"/>'
    urls = ''.join(f'''
  <url>
    <loc>{url(l)}</loc>
    <lastmod>{HOY}</lastmod>{alternos()}
  </url>''' for l in IDIOMAS)
    (RAIZ / 'sitemap.xml').write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        f'xmlns:xhtml="http://www.w3.org/1999/xhtml">{urls}\n</urlset>\n', encoding='utf-8', newline='\n')
    print('ok sitemap.xml')


if __name__ == '__main__':
    construir()
