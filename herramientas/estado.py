"""Panel de salud de la web: mira desde fuera cómo está todo y lo resume en una página.

  python herramientas/estado.py          crea privado/estado.html y lo abre
  python herramientas/estado.py --texto  solo lo escribe en la ventana (sale con error si hay algo rojo)
  Con --desde-fuera se salta lo que solo se ve desde este ordenador: copias, borradores y costes.

Solo lee: no cambia nada de la web, del dominio ni de ninguna cuenta. El resultado se queda en este ordenador.
"""
import argparse
import html
import json
import re
import shutil
import socket
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import xml.etree.ElementTree as XML
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

import construir
import copia
import paginas

WEB, DOMINIO, REPO = 'https://polilladedarwin.com/', 'polilladedarwin.com', 'polilladedarwin/polilladedarwin.github.io'
BIEN, MIRAR, MAL, NOTA = 'bien', 'mirar', 'mal', 'nota'
SERVIDORES = {'185.199.108.153', '185.199.109.153', '185.199.110.153', '185.199.111.153'}


def pedir(url, seguir=True, **cab):
    """(código, dirección final, contenido). No lanza errores por códigos 4xx o 5xx."""
    class Quieto(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    abre = urllib.request.build_opener() if seguir else urllib.request.build_opener(Quieto)
    try:
        with abre.open(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (estado de la web)', **cab}), timeout=25) as r:
            return r.status, r.url, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get('Location', url), b''


def dns(nombre, tipo):
    _, _, d = pedir(f'https://cloudflare-dns.com/dns-query?name={nombre}&type={tipo}', accept='application/dns-json')
    return [a['data'].strip('"') for a in json.loads(d).get('Answer', [])]


def dias(fecha):
    return (date.fromisoformat(fecha[:10]) - date.today()).days


def en_castellano(fecha):
    return construir.dia(fecha[:10])


def web():
    f = []
    for ruta, espera in (('', 200), ('ca/', 200), ('en/', 200), ('robots.txt', 200), ('sitemap.xml', 200), ('og.jpg', 200), ('no-existe', 404)):
        c = pedir(WEB + ruta)[0]
        if c != espera:
            f.append(f'/{ruta} responde {c}')
    for origen in ('http://polilladedarwin.com/', 'https://www.polilladedarwin.com/'):
        if pedir(origen)[1] != WEB:
            f.append(f'{origen} no lleva a la dirección buena')
    yield (MAL, 'Web', 'Hay páginas que no responden bien: ' + '; '.join(f)) if f else (BIEN, 'Web', 'Funciona en los tres idiomas, con y sin www.')
    viejos = [r for r in ('version-oscura/', 'LEEME.md', 'herramientas/construir.py') if pedir(WEB + r)[0] == 200]
    if viejos:
        yield MIRAR, 'Archivos internos', 'Se ven desde internet: ' + ', '.join(viejos) + '. Desaparecen al publicar la versión nueva.'


def certificado():
    with socket.create_connection((DOMINIO, 443), 20) as s, ssl.create_default_context().wrap_socket(s, server_hostname=DOMINIO) as t:
        fin = datetime.fromtimestamp(ssl.cert_time_to_seconds(t.getpeercert()['notAfter']), timezone.utc).date().isoformat()
    n = dias(fin)
    yield (MAL if n < 10 else MIRAR if n < 25 else BIEN), 'Candado (https)', f'Válido hasta el {en_castellano(fin)}. GitHub lo renueva solo.'


def dominio():
    d = json.loads(pedir(f'https://rdap.verisign.com/com/v1/domain/{DOMINIO}')[2])
    fin = next(e['eventDate'] for e in d['events'] if e['eventAction'] == 'expiration')
    n, estados = dias(fin), ' '.join(d.get('status', []))
    if re.search('client hold|server hold|redemption|pending delete', estados):
        yield MAL, 'Dominio', f'Suspendido o a punto de perderse ({estados}). Entra en Cloudflare hoy mismo.'
    else:
        yield (MAL if n < 15 else MIRAR if n < 45 else BIEN), 'Dominio', f'Tuyo hasta el {en_castellano(fin)} ({n} días). Se renueva solo si la tarjeta de Cloudflare sigue activa.'
    if 'client transfer prohibited' not in estados:
        yield MIRAR, 'Bloqueo del dominio', 'El dominio no está bloqueado contra traslados.'
    if set(dns(DOMINIO, 'A')) != SERVIDORES or dns('www.' + DOMINIO, 'CNAME') != ['polilladedarwin.github.io.']:
        yield MAL, 'Dirección de la web (DNS)', 'Los registros no apuntan a GitHub como deberían.'
    else:
        yield BIEN, 'Dirección de la web (DNS)', 'Los registros apuntan donde toca.'
    falta = []
    if not any('v=DMARC1' in x and 'p=reject' in x for x in dns('_dmarc.' + DOMINIO, 'TXT')):
        falta.append('protección contra correos falsos en tu nombre (DMARC)')
    if not dns(DOMINIO, 'DS'):
        falta.append('firma del dominio (DNSSEC)')
    if not dns('_github-pages-challenge-polilladedarwin.' + DOMINIO, 'TXT'):
        falta.append('verificación del dominio en GitHub')
    yield (MIRAR, 'Protección del dominio', 'Falta: ' + '; '.join(falta) + '.') if falta else (BIEN, 'Protección del dominio', 'DMARC, DNSSEC y verificación en GitHub activos.')


def publicacion():
    gh = shutil.which('gh')
    if gh:
        r = subprocess.run([gh, 'api', f'repos/{REPO}/pages'], capture_output=True, text=True, encoding='utf-8')
        p = json.loads(r.stdout) if r.returncode == 0 else {}
        if p.get('status') == 'errored':
            yield MAL, 'Última publicación', 'GitHub no pudo publicar la última versión.'
        r = subprocess.run([gh, 'api', f'repos/{REPO}/deployments?per_page=1', '--jq', '.[0].created_at'], capture_output=True, text=True, encoding='utf-8')
        if r.returncode == 0 and r.stdout.strip():
            yield BIEN, 'Última publicación', f'{en_castellano(r.stdout.strip())}.'
        r = subprocess.run([gh, 'api', f'repos/{REPO}/actions/workflows', '--jq', '.workflows[] | select(.path | endswith("vigilar.yml")) | .state'],
                           capture_output=True, text=True, encoding='utf-8')
        if r.returncode == 0 and r.stdout.strip() not in ('', 'active'):
            yield MIRAR, 'Vigilancia semanal', 'GitHub la ha apagado por falta de actividad. Se reactiva en GitHub → Actions → Vigilar la web.'
    locales = subprocess.run(['git', 'log', '--oneline', 'origin/main..HEAD'], cwd=construir.RAIZ, capture_output=True, text=True, encoding='utf-8').stdout.splitlines()
    if locales:
        yield NOTA, 'Cambios sin publicar', f'{len(locales)} en este ordenador, a la espera de tu visto bueno.'


def copias():
    buenas = []
    for m in copia.POR_DEFECTO.glob('*/manifiesto.json') if copia.POR_DEFECTO.exists() else []:
        d = json.loads(m.read_text(encoding='utf-8'))
        if d.get('verificada'):
            buenas.append(d)
    if not buenas:
        yield MAL, 'Copia de seguridad', 'No hay ninguna copia verificada. Haz doble clic en «Hacer copia de seguridad».'
        return
    ultima = max(buenas, key=lambda d: d['verificada'])
    n = -dias(ultima['verificada'])
    yield (MIRAR if n > 35 else BIEN), 'Copia de seguridad', f'Última verificada: {en_castellano(ultima["verificada"])}. Se restauró y era idéntica.'
    if not any(d['otro_disco'] for d in buenas):
        yield MIRAR, 'Copia fuera del ordenador', 'Las copias están en el mismo disco que la web. Guarda una en un disco externo.'


def videos():
    V = construir.leer(construir.CONTENIDO / 'videos.json')['videos']
    canal = construir.leer(construir.CONTENIDO / 'sitio.json')['canal']['id']

    def existe(v):
        return pedir('https://www.youtube.com/oembed?format=json&url=' + urllib.parse.quote('https://www.youtube.com/watch?v=' + v['id']))[0]
    with ThreadPoolExecutor(4) as g:
        codigos = list(zip(V, g.map(existe, V)))
    rotos = [v['titulo']['es'] for v, c in codigos if c in (400, 401, 403, 404)]      # borrado, privado o sin permiso para incrustar
    if rotos:
        yield MAL, 'Vídeos de la portada', 'No disponibles: ' + ', '.join(rotos)
    elif all(c == 200 for _, c in codigos):
        yield BIEN, 'Vídeos de la portada', f'Los {len(V)} están disponibles en YouTube.'
    else:
        yield MIRAR, 'Vídeos de la portada', 'YouTube no ha querido contestar ahora. Prueba más tarde.'
    codigo, _, xml = pedir(f'https://www.youtube.com/feeds/videos.xml?channel_id={canal}')
    if codigo == 200:
        n = {'a': 'http://www.w3.org/2005/Atom', 'y': 'http://www.youtube.com/xml/schemas/2015'}
        ya = {v['id'] for v in V}
        nuevos = [e.findtext('a:title', namespaces=n) for e in XML.fromstring(xml).findall('a:entry', n)
                  if e.findtext('y:videoId', namespaces=n) not in ya and '/shorts/' not in e.find('a:link', n).get('href')]
        if nuevos:
            yield NOTA, 'Vídeos largos nuevos', 'En el canal y no en la web: ' + '; '.join(nuevos[:5]) + '.'


def contenido():
    R = construir.leer(construir.CONTENIDO / 'referencias.json')
    viejas = [k for k, x in R.items() if dias(x['comprobado']) < -120]
    retirados = [k for k, x in R.items() if any(a['tipo'] in ('retraction', 'withdrawal', 'expression_of_concern') for a in x['avisos'])]
    if retirados:
        yield MAL, 'Fuentes científicas', 'Hay artículos retirados o con advertencia: ' + ', '.join(retirados)
    else:
        yield (MIRAR if viejas else BIEN), 'Fuentes científicas', f'{len(R)} publicadas y comprobadas' + (f'; {len(viejas)} llevan más de cuatro meses sin revisar.' if viejas else '.')
    borradores = [paginas.leer(f) for f in sorted((construir.PRIVADO / 'borradores').glob('*.md'))]
    if borradores:
        yield NOTA, 'Borradores', '; '.join(f'{construir.llano(p["titulo"])} ({"faltan datos" if paginas.PENDIENTE.search(p["cuerpo"]) else p["estado"]})' for p in borradores) + '.'


def costes():
    ruta = construir.PRIVADO / 'costes.json'
    if ruta.exists():
        c = construir.leer(ruta)
        yield NOTA, 'Coste', (f'{sum(x["anual"] for x in c["servicios"]):.2f} $ al año: ' + '; '.join(f'{x["nombre"]} {x["anual"]:.2f}' for x in c['servicios'])).replace('.', ',').replace('polilladedarwin,com', DOMINIO) + '.'


def revisar(desde_fuera=False):
    salida = []
    for zona in (web, certificado, dominio, videos) if desde_fuera else (web, certificado, dominio, publicacion, copias, videos, contenido, costes):
        try:
            salida += list(zona())
        except Exception as e:   # una comprobación que falla no debe tapar las demás
            salida.append((MIRAR, zona.__name__.capitalize(), f'No he podido comprobarlo ({type(e).__name__}). Puede ser tu conexión.'))
    if desde_fuera:   # los registros de GitHub son públicos: la protección del dominio solo se mira desde este ordenador
        salida = [x for x in salida if x[1] != 'Protección del dominio']
    return salida


ESTILO = '''body{margin:0;background:#f4f0e6;color:#1e2a22;font:17px/1.55 system-ui,sans-serif}main{max-width:820px;margin:auto;padding:48px 20px 80px}
h1{font:600 2.1rem/1.15 Georgia,serif;margin:0 0 6px}p{margin:0}.fecha{color:#5b6559;margin-bottom:32px}ul{list-style:none;margin:0;padding:0;border-top:1px solid #d5cfbf}
li{display:grid;grid-template-columns:92px 1fr;gap:18px;padding:16px 0;border-bottom:1px solid #d5cfbf}b{display:block}.e{align-self:start;text-align:center;padding:3px 0;border-radius:4px;font-size:.82rem;font-weight:600}
.bien .e{background:#dbe8d5;color:#23431c}.mirar .e{background:#f6dfa9;color:#5c3f00}.mal .e{background:#a3230f;color:#fff}.nota .e{background:#e5ddca;color:#45503f}
@media(max-width:520px){li{grid-template-columns:1fr;gap:6px}.e{justify-self:start;padding:3px 12px}}'''
NOMBRE = {BIEN: 'Bien', MIRAR: 'Revisar', MAL: 'Actuar', NOTA: 'Dato'}


def pagina(res):
    orden = {MAL: 0, MIRAR: 1, NOTA: 2, BIEN: 3}
    cuenta = {k: sum(1 for x in res if x[0] == k) for k in orden}
    titular = 'Hay algo urgente' if cuenta[MAL] else f'Funciona. Hay {cuenta[MIRAR]} cosas que revisar' if cuenta[MIRAR] > 1 else 'Funciona. Hay una cosa que revisar' if cuenta[MIRAR] else 'Todo en orden'
    filas = ''.join(f'<li class="{e}"><span class="e">{NOMBRE[e]}</span><p><b>{html.escape(t)}</b>{html.escape(d)}</p></li>' for e, t, d in sorted(res, key=lambda x: orden[x[0]]))
    ahora = datetime.now()
    return (f'<!DOCTYPE html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Estado de la web</title><style>{ESTILO}</style>'
            f'<main><h1>{titular}</h1><p class="fecha">polilladedarwin.com · comprobado el {construir.dia(ahora.date().isoformat())} a las {ahora:%H:%M}</p><ul>{filas}</ul></main></html>')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = argparse.ArgumentParser(description='Panel de salud de la web')
    a.add_argument('--texto', action='store_true')
    a.add_argument('--desde-fuera', action='store_true')
    a = a.parse_args()
    print('Comprobando la web, el dominio, los vídeos y las copias…')
    resultado = revisar(a.desde_fuera)
    for e, t, d in resultado:
        print(f'{NOMBRE[e]:8} {t}: {d}')
    if a.texto:
        sys.exit(any(e == MAL for e, _, _ in resultado))
    construir.PRIVADO.mkdir(exist_ok=True)
    destino = construir.PRIVADO / 'estado.html'
    destino.write_text(pagina(resultado), encoding='utf-8')
    webbrowser.open(destino.as_uri())
