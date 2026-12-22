"""Añade un vídeo del canal a la web: datos, miniatura propia y ficha en contenido/videos.json.

  python herramientas/anadir_video.py https://www.youtube.com/watch?v=XXXXXXXXXXX pareja

Temas: los de contenido/videos.json (pareja, poder, naturaleza). Necesita FFmpeg instalado.
Los títulos en catalán e inglés quedan copiados del castellano: hay que traducirlos después.
Si el vídeo ya está, solo rehace su miniatura (útil cuando cambia en YouTube).
"""
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from construir import CONTENIDO, ESTATICOS, leer

AVIF = ('-c:v libaom-av1 -still-picture 1 -crf 30 -cpu-used 3 -color_range pc -colorspace smpte170m '
        '-color_primaries bt709 -color_trc iec61966-2-1 -map_metadata -1').split()


def bajar(url, texto=True):
    pet = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'es', 'Cookie': 'SOCS=CAI'})
    datos = urllib.request.urlopen(pet, timeout=40).read()
    return datos.decode('utf-8', 'replace') if texto else datos


def tamano(jpg):
    """Ancho y alto de un JPG, leídos de su cabecera."""
    i = 2
    while i < len(jpg) - 9:
        marca, largo = jpg[i + 1], int.from_bytes(jpg[i + 2:i + 4], 'big')
        if marca in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(jpg[i + 7:i + 9], 'big'), int.from_bytes(jpg[i + 5:i + 7], 'big')
        i += 2 + largo
    return 0, 0


def miniatura(video):
    """La mejor miniatura disponible, recortada a 16:9 sin bandas negras y sin metadatos."""
    mejor = None
    for nombre in ('maxresdefault', 'hq720', 'sddefault', 'hqdefault', 'mqdefault'):
        try:
            datos = bajar(f'https://i.ytimg.com/vi/{video}/{nombre}.jpg', texto=False)
        except OSError:
            continue
        if tamano(datos)[0] > (tamano(mejor)[0] if mejor else 0):
            mejor = datos
        if tamano(datos)[0] >= 1280:
            break
    if not mejor:
        raise SystemExit('YouTube no devuelve ninguna miniatura')
    destino = ESTATICOS / 'videos'
    with tempfile.TemporaryDirectory() as t:
        origen = Path(t) / 'o.jpg'
        origen.write_bytes(mejor)
        base = "crop='min(iw,ih*16/9)':'min(ih,iw*9/16)',scale={}:{}:flags=lanczos:in_range=full:out_range=full:in_color_matrix=bt601:out_color_matrix=bt601"
        orden = ['ffmpeg', '-y', '-v', 'error', '-i', str(origen), '-vf']
        subprocess.run([*orden, base.format(640, 360) + ',format=yuvj420p', '-q:v', '4', '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact',
                        str(destino / f'{video}.jpg')], check=True)
        for ancho in (320, 640):
            subprocess.run([*orden, base.format(ancho, ancho * 9 // 16) + ',format=yuv420p', *AVIF, str(destino / f'{video}-{ancho}.avif')], check=True)
    return tamano(mejor)


def ficha(video):
    pagina = bajar(f'https://www.youtube.com/watch?v={video}')

    def dato(patron):
        m = re.search(patron, pagina)
        return m[1] if m else None
    titulo = json.loads('"' + (dato(r'"title":"((?:[^"\\]|\\.)*)","lengthSeconds"') or '') + '"')
    fecha, dura = dato(r'"(?:uploadDate|publishDate)":"(\d{4}-\d{2}-\d{2})'), dato(r'"lengthSeconds":"(\d+)"')
    if not (titulo and fecha and dura):
        raise SystemExit('No he podido leer los datos del vídeo. ¿Es público?')
    return titulo, fecha, int(dura)


def main(enlace, tema):
    m = re.search(r'(?:v=|youtu\.be/|live/|shorts/|embed/|^)([\w-]{11})(?:$|[?&/])', enlace)
    if not m:
        raise SystemExit('No reconozco el enlace de YouTube')
    ruta, video = CONTENIDO / 'videos.json', m[1]
    V = leer(ruta)
    if tema not in {t['id'] for t in V['temas']}:
        raise SystemExit('Temas posibles: ' + ', '.join(t['id'] for t in V['temas']))
    print('Miniatura original de %d×%d' % miniatura(video))
    if any(v['id'] == video for v in V['videos']):
        print('El vídeo ya estaba: solo he rehecho su miniatura.')
        return
    titulo, fecha, dura = ficha(video)
    V['videos'].append({'id': video, 'tema': tema, 'fecha': fecha, 'segundos': dura, 'titulo': {'es': titulo, 'ca': titulo, 'en': titulo}})
    ruta.write_text(json.dumps(V, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(f'Añadido «{titulo}» a {tema}. Falta traducir el título en contenido/videos.json y ejecutar construir.py')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
