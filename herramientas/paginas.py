"""Páginas interiores a partir de archivos .md: vídeos con capítulos y fuentes, artículos y textos largos.

Cada archivo empieza con unas líneas «clave: valor», después una línea con --- y luego el texto:

  tipo: video                    (o «texto»)
  ruta: videos/mi-video          (dirección: polilladedarwin.com/videos/mi-video/)
  titulo: …
  descripcion: …                 (lo que se ve en los buscadores)
  idioma: es
  estado: borrador               (borrador → revisado → aprobado; solo se publica lo aprobado)
  actualizado: 2026-12-21
  video: EV5StmyBZJk             (solo en los vídeos, igual que tema, fecha y segundos)

Opcionales: publicado (fecha para el RSS), pie (texto del enlace en el pie de la web), buscadores: no.

El texto admite: ## título, ### subtítulo, - listas, > citas, Término :: definición, **negrita**, *cursiva*
y [enlaces](https://…). Tres apartados tienen formato propio:

  ## Datos clave    ### Titular del dato
                    Una o dos frases.
                    Fuente: [Autor (año)](https://doi.org/10.xxxx/yyyy)
  ## Capítulos      01:29 Estrategias reproductivas      (con [opinión] al final si toca)
  ## Fuentes del vídeo   - Autor (año). Título. Revista. doi:10.xxxx/yyyy

Cada dato clave tiene que salir de una obra de «Fuentes del vídeo»; detrás puede ir otra que lo confirme.

En «Fuentes» va solo lo que cita el vídeo. Lo que se añade después, como una crítica posterior, se enlaza en el
texto: [Autor (año)](https://doi.org/10.xxxx/yyyy). Las dos formas pasan por referencias.py.
"""
import re

ESTADOS = ('borrador', 'revisado', 'aprobado')
PENDIENTE = re.compile(r'\[(?:por completar|completar|pendiente)[^\]]*\]', re.I)
DOI = re.compile(r'\s*(?:doi:\s*|https://doi\.org/)(10\.\d{4,9}/[^\s]+?)\.?$')
EN_TEXTO = re.compile(r'\]\(https://doi\.org/(10\.[^)\s]+)\)')
OBRA = re.compile(r'([A-ZÁÉÍÓÚÑ][^\s,()\[\]]+)[^()\[\]]*\((\d{4})\)')   # «Buss (1989)», «Su y otros (2009)»
AVISOS = {
    'correction': 'Tiene una corrección publicada', 'corrigendum': 'Tiene una corrección publicada', 'erratum': 'Tiene una errata publicada',
    'retraction': 'Artículo retirado por la revista: no debería usarse como prueba', 'withdrawal': 'Artículo retirado: no debería usarse como prueba',
    'expression_of_concern': 'La revista ha publicado una advertencia sobre este artículo',
}


def segundos(t):
    total = 0
    for parte in t.split(':'):
        total = total * 60 + int(parte)
    return total


def leer(ruta):
    cabecera, corte, cuerpo = ruta.read_text(encoding='utf-8').partition('\n---\n')
    if not corte:
        raise SystemExit(f'{ruta.name}: falta la línea --- que separa los datos del texto')
    p = {'archivo': ruta.name, 'cuerpo': cuerpo.strip()}
    for linea in cabecera.splitlines():
        if linea.strip():
            clave, dos, valor = linea.partition(':')
            if not dos:
                raise SystemExit(f'{ruta.name}: no entiendo la línea «{linea}»')
            p[clave.strip()] = valor.strip()
    return p


def revisar(p, referencias, publicar):
    """Lista de problemas. Lo que se publica pasa un control más estricto que un borrador."""
    f, n = [], p['archivo']
    for k in ('tipo', 'ruta', 'titulo', 'descripcion', 'idioma', 'estado', 'actualizado'):
        if not p.get(k):
            f.append(f'{n}: falta «{k}»')
    if f:
        return f
    if not re.fullmatch(r'[a-z0-9-]+(/[a-z0-9-]+)*', p['ruta']):
        f.append(f'{n}: la ruta solo puede llevar minúsculas sin acento, números, guiones y /')
    if p['estado'] not in ESTADOS:
        f.append(f'{n}: estado «{p["estado"]}» desconocido')
    if p['tipo'] == 'video':
        for k in ('video', 'fecha', 'segundos', 'tema'):
            if not p.get(k):
                f.append(f'{n}: falta «{k}»')
        if p.get('segundos'):
            ts = [segundos(t) for t, _, _ in capitulos(p)]
            if ts and ts[0] != 0:
                f.append(f'{n}: el primer capítulo tiene que empezar en 00:00')
            if ts != sorted(set(ts)):
                f.append(f'{n}: los capítulos están desordenados o repetidos')
            f += [f'{n}: el capítulo «{t} {x}» empieza después del final del vídeo' for t, x, _ in capitulos(p) if segundos(t) >= int(p['segundos'])]
    if len(datos_clave(p)) > 3:
        f.append(f'{n}: caben tres datos clave y hay {len(datos_clave(p))}')
    for titular, texto, fuente in datos_clave(p):
        obra = OBRA.search(fuente)
        if not texto or '](https://' not in fuente:
            f.append(f'{n}: el dato «{titular}» necesita una frase y una línea «Fuente:» con enlace')
        elif not obra or not any(x.startswith(obra[1]) and f'({obra[2]})' in x for x in lineas_fuentes(p)):
            f.append(f'{n}: el dato «{titular}» no sale de ninguna fuente del vídeo')
    if publicar:
        if p['estado'] != 'aprobado':
            f.append(f'{n}: está en contenido/paginas pero su estado es «{p["estado"]}». Solo se publica lo aprobado')
        if not p.get('revisado_por') or not p.get('revisado'):
            f.append(f'{n}: para publicar hace falta «revisado_por» y «revisado» (fecha)')
        if PENDIENTE.search(p['cuerpo'] + p['titulo'] + p['descripcion']):
            f.append(f'{n}: quedan partes marcadas como pendientes')
        f += [f'{n}: la fuente doi:{d} no está comprobada. Ejecuta herramientas/referencias.py' for d in dois(p, todos=True) if d not in referencias]
    return f


def apartados(p):
    """Divide el texto en (título, contenido). El primero no tiene título."""
    trozos = re.split(r'(?m)^## +(.+)$', p['cuerpo'])
    return [('', trozos[0].strip())] + [(trozos[i].strip(), trozos[i + 1].strip()) for i in range(1, len(trozos), 2)]


def capitulos(p):
    for titulo, texto in apartados(p):
        if titulo.lower().startswith('capítulos'):
            return [(m[1], m[2].strip(), m[3]) for m in re.finditer(r'(?m)^(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+?)(?:\s+\[(opinión|debate|hipótesis)\])?$', texto)]
    return []


def datos_clave(p):
    """[(titular, texto, fuente)] del apartado «Datos clave»."""
    for titulo, contenido in apartados(p):
        if titulo.lower() == 'datos clave':
            trozos, salida = re.split(r'(?m)^### +(.+)$', contenido), []
            for titular, resto in zip(trozos[1::2], trozos[2::2]):
                texto, _, fuente = resto.partition('\nFuente: ')
                salida.append((titular.strip(), ' '.join(texto.split()), fuente.strip()))
            return salida
    return []


def ficha_dato(titular, texto, fuente, marcado):
    varias = len(re.findall(r'\b(?:19|20)\d\d\b', re.sub(r'\]\([^)\s]*\)', ']', fuente))) > 1   # cuenta los años, sin mirar las direcciones
    return f'<li><h3>{marcado(titular)}</h3><p>{marcado(texto)}</p><p class="fuente">{"Fuentes" if varias else "Fuente"}: {marcado(fuente)}</p></li>'


def lineas_fuentes(p):
    for titulo, texto in apartados(p):
        if titulo.lower().startswith('fuentes'):
            return [x[2:].strip() for x in texto.splitlines() if x.startswith('- ')]
    return []


def dois(p, todos=False):
    """Los DOI de la lista de fuentes. Con todos=True, también los enlazados dentro del texto."""
    lista = [m[1] for m in map(DOI.search, lineas_fuentes(p)) if m]
    return lista + EN_TEXTO.findall(p['cuerpo']) if todos else lista


def bloques(texto, marcado):
    """Texto con marcas sencillas → HTML."""
    salida = []
    for b in re.split(r'\n\s*\n', texto):
        L = [x.rstrip() for x in b.strip().splitlines()]
        if not L:
            continue
        if L[0].startswith('### '):
            salida.append(f'<h3>{marcado(L[0][4:])}</h3>')
            L = L[1:]
            if not L:
                continue
        if all(x.startswith('- ') for x in L):
            salida.append('<ul>' + ''.join(f'<li>{marcado(x[2:])}</li>' for x in L) + '</ul>')
        elif all(re.match(r'\d+\. ', x) for x in L):
            salida.append('<ol>' + ''.join(f'<li>{marcado(re.sub(r"^\d+\. ", "", x))}</li>' for x in L) + '</ol>')
        elif all(' :: ' in x for x in L):
            salida.append('<dl>' + ''.join('<dt>{}</dt><dd>{}</dd>'.format(*map(marcado, x.split(' :: ', 1))) for x in L) + '</dl>')
        elif all(x.startswith('> ') for x in L):
            salida.append(f'<blockquote class="filosofia">{marcado(" ".join(x[2:] for x in L))}</blockquote>')
        else:
            salida.append(f'<p>{marcado(" ".join(L))}</p>')
    return '\n'.join(salida)


def resumen_fuentes(p, referencias, dia):
    """Una línea que dice cuántas fuentes hay, cuántas llevan a su original y si alguna está corregida."""
    n, con = len(lineas_fuentes(p)), [d for d in dois(p) if d in referencias]
    t = f'{n} obras' if n > 1 else 'Una obra'
    if con:
        t += f'. {len(con)} enlazan al original, comprobadas el {dia(min(referencias[d]["comprobado"] for d in con))}'
    avisos = sum(1 for d in con if referencias[d].get('avisos'))
    if avisos:
        t += '. Una tiene una corrección publicada: está señalada' if avisos == 1 else f'. {avisos} tienen correcciones publicadas: están señaladas'
    return t + '.'


def fuentes_html(p, referencias, marcado):
    salida = []
    for linea in lineas_fuentes(p):
        m = DOI.search(linea)
        if not m:
            salida.append(f'<li>{marcado(linea)}</li>')
            continue
        avisos = ''
        for a in referencias.get(m[1], {}).get('avisos', []):
            enlace = f' <a href="https://doi.org/{a["doi"]}" target="_blank" rel="noopener">Ver ({a["anio"]})</a>' if a.get('doi') else ''
            avisos += f'<span class="alerta">{AVISOS.get(a["tipo"], "La revista ha publicado una actualización")}.{enlace}</span>'
        salida.append(f'<li>{marcado(DOI.sub("", linea))} <a href="https://doi.org/{m[1]}" target="_blank" rel="noopener">doi.org/{m[1]}</a>{avisos}</li>')
    lista = '<ol class="fuentes">' + '\n'.join(salida) + '</ol>'
    if len(salida) <= 6:
        return lista
    return f'<details class="mas"><summary>Ver las {len(salida)} fuentes</summary>{lista}</details>'


def articulo(p, ctx):
    """HTML del contenido principal. ctx trae marcado, imagen, play, referencias, tema y duración ya formateada."""
    marcado, h = ctx['marcado'], []
    if p['estado'] != 'aprobado':
        h.append('<p class="borrador"><strong>Borrador.</strong> Esta página solo existe en tu ordenador. No está publicada ni la ven los buscadores.</p>')
    migas = '<a href="/">Inicio</a>' + (' › <a href="/#videos">Vídeos</a>' if p['tipo'] == 'video' else '')
    h.append(f'<nav class="migas" aria-label="Estás en">{migas}</nav>')
    h.append(f'<h1>{marcado(p["titulo"])}</h1>')
    if p['tipo'] == 'video':
        n = len(lineas_fuentes(p))
        fuentes = f' · <a href="#fuentes">{n} fuentes</a>' if n > 1 else ''
        h.append(f'<p class="datos">Por {ctx["autor"]}<br>{ctx["tema"]} · {ctx["duracion"]} · Vídeo del {ctx["fecha"]}{fuentes}</p>')
        h.append(f'<a class="reproductor" href="https://www.youtube.com/watch?v={p["video"]}" data-video="{p["video"]}" data-titulo="{ctx["esc"](p["titulo"])}">'
                 f'{ctx["imagen"]}{ctx["play"]}<span class="oculto">Reproducir el vídeo</span></a>')
        h.append('<p class="datos aviso-yt">Al pulsar, el vídeo se carga desde YouTube, que recibe datos de tu visita. '
                 f'También puedes <a href="https://www.youtube.com/watch?v={p["video"]}" target="_blank" rel="noopener">abrirlo en YouTube</a>.</p>')
    else:
        h.append(f'<p class="datos">Actualizado el {ctx["actualizado"]}</p>')
    h.append('<div class="cuerpo">')
    for titulo, texto in apartados(p):
        if titulo:
            ancla = ' id="fuentes"' if titulo.lower().startswith('fuentes') else ''
            h.append(f'<h2{ancla}>{marcado(titulo)}</h2>')
        if titulo.lower().startswith('capítulos'):
            filas = ''.join(
                f'<li><a href="https://www.youtube.com/watch?v={p["video"]}&amp;t={segundos(t)}s" data-t="{segundos(t)}"><span class="t">{t}</span><span class="n">{marcado(x)}</span>'
                + (f'<span class="sello">{s}</span>' if s else '') + '</a></li>' for t, x, s in capitulos(p))
            h.append(f'<ol class="capitulos">{filas}</ol>')
        elif titulo.lower() == 'datos clave':
            h.append(f'<ul class="datos-clave">{"".join(ficha_dato(*d, marcado) for d in datos_clave(p))}</ul>')
        elif titulo.lower().startswith('fuentes'):
            previas = '\n\n'.join(b for b in re.split(r'\n\s*\n', texto) if not b.startswith('- '))
            if previas:
                h.append(bloques(previas, marcado))
            h.append(f'<p class="datos">{resumen_fuentes(p, ctx["referencias"], ctx["dia"])}</p>')
            h.append(fuentes_html(p, ctx['referencias'], marcado))
        elif texto:
            h.append(bloques(texto, marcado))
    h.append('</div>')
    if p['tipo'] == 'video':
        h.append(ctx['relacionados'])
        firma = f'Revisado por {ctx["esc"](p["revisado_por"])} el {ctx["dia"](p["revisado"])}' if p.get('revisado') else f'Actualizado el {ctx["actualizado"]}, sin revisar todavía'
        h.append(f'<p class="datos revision">{firma}. ¿Ves un error? <a href="/#contacto">Escríbeme</a>.</p>')
    return '\n'.join(h)


def datos_estructurados(p, web, url, persona, llano):
    migas = [('Inicio', web)] + ([('Vídeos', web + '#videos')] if p['tipo'] == 'video' else []) + [(llano(p['titulo']), url)]
    grafo = [{'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': n, 'item': u} for i, (n, u) in enumerate(migas, 1)]}]
    if p['tipo'] == 'video':
        s, v = int(p['segundos']), p['video']
        grafo.append({
            '@type': 'VideoObject', '@id': url + '#video', 'name': llano(p['titulo']), 'description': p['descripcion'], 'url': url,
            'thumbnailUrl': [f'{web}videos/{v}.jpg'], 'uploadDate': p['fecha'], 'duration': f'PT{s // 60}M{s % 60}S',
            'embedUrl': f'https://www.youtube.com/embed/{v}', 'inLanguage': p['idioma'], 'dateModified': p['actualizado'],
            'author': {'@type': 'Person', '@id': web + '#aleix', 'name': persona}, 'sameAs': f'https://www.youtube.com/watch?v={v}',
            'citation': [{'@type': 'CreativeWork', 'name': llano(DOI.sub('', x)), **({'sameAs': 'https://doi.org/' + DOI.search(x)[1]} if DOI.search(x) else {})} for x in lineas_fuentes(p)] or None,
        })
        grafo[-1] = {k: x for k, x in grafo[-1].items() if x is not None}
    return {'@context': 'https://schema.org', '@graph': grafo}
