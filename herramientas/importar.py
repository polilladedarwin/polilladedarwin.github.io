"""Convierte lo que entrega el editor de vídeo en un borrador privado de página para la web.

  python herramientas/importar.py "C:/Polilla_Edicion/mi-video/montaje" --tema pareja [--video ID_DE_YOUTUBE]

Lee una carpeta con uno de estos dos archivos (formato completo en LEEME.md, «Contrato con el editor»):
  publicacion.json   formato publicacion/1, pensado para compartirlo entre marcas
  youtube.json       el que ya genera Podcast-edicion, junto a subtitulos/*.srt

Reglas: solo lee esa carpeta y nunca la modifica; el resultado es siempre un borrador en privado/borradores;
repetir la importación no duplica nada; y si el borrador se ha tocado a mano, no se pisa.
"""
import argparse
import hashlib
import json
import re
import tempfile
import unicodedata
from datetime import date
from pathlib import Path

import construir
import paginas

FORMATO = 'publicacion/1'
TIPOS = {'opinion': 'opinión', 'debate': 'debate', 'hipotesis': 'hipótesis'}


def nombre_web(t):
    t = unicodedata.normalize('NFD', t.lower())
    t = re.sub(r'[^a-z0-9]+', '-', ''.join(c for c in t if unicodedata.category(c) != 'Mn')).strip('-')
    return t[:60].rsplit('-', 1)[0] if len(t) > 60 else t


def reloj(s):
    s = int(s)
    return f'{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}' if s >= 3600 else f'{s // 60:02d}:{s % 60:02d}'


def final_srt(texto):
    """Segundo en que acaba el último subtítulo y transcripción seguida."""
    fin, lineas = 0, []
    for b in re.split(r'\n\s*\n', texto.strip()):
        L = b.splitlines()
        if len(L) >= 3 and '-->' in L[1]:
            h, m, s = L[1].split('-->')[1].strip().replace(',', '.').split(':')
            fin = max(fin, int(h) * 3600 + int(m) * 60 + float(s))
            lineas.append(' '.join(L[2:]))
    return fin, '\n'.join(lineas)


def leer_paquete(carpeta):
    carpeta = Path(carpeta)
    propio, editor = carpeta / 'publicacion.json', carpeta / 'youtube.json'
    if propio.is_file():
        p = json.loads(propio.read_text(encoding='utf-8'))
        if p.get('formato') != FORMATO:
            raise SystemExit(f'Formato «{p.get("formato")}» desconocido; esperaba {FORMATO}')
        if p.get('exclusiones_aplicadas') is not True:
            raise SystemExit('El paquete no confirma que se hayan quitado los fragmentos excluidos. No se importa')
        srt = carpeta / p['archivos']['subtitulos'] if p.get('archivos', {}).get('subtitulos') else None
        if srt and carpeta.resolve() not in srt.resolve().parents:
            raise SystemExit('El paquete apunta a un archivo de fuera de su carpeta')
    elif editor.is_file():
        y = json.loads(editor.read_text(encoding='utf-8'))
        srt = next(iter(sorted((carpeta / 'subtitulos').glob('* - Video completo.srt'))), None)
        # Estos textos salen de los subtítulos del vídeo final, ya sin los fragmentos descartados
        p = {'id': 'editor-' + nombre_web(carpeta.parent.name), 'titulos': y['titulos'], 'capitulos': y['capitulos'], 'huella': y['huella'],
             'resumen': re.split(r'\n\s*(?:Capítulos:|En este episodio:|Síguenos)', y['descripcion'])[0].strip()}
    else:
        raise SystemExit('No encuentro publicacion.json ni youtube.json en esa carpeta')
    p['fin'], p['transcripcion'] = final_srt(srt.read_text(encoding='utf-8')) if srt and srt.is_file() else (0, '')
    return p


def redactar(p, tema, video, hoy):
    titulo = p['titulos'][0]
    resumen = ' '.join(p['resumen'].split())
    corta = resumen if len(resumen) <= 165 else resumen[:162].rsplit(' ', 1)[0] + '…'
    segundos = int(p.get('duracion_s') or p['fin'] or max([c['t_s'] for c in p['capitulos']] + [0]) + 60)
    cuerpo = [p['resumen']]
    if len(p['titulos']) > 1:
        cuerpo.append('[pendiente: elegir título. Otras propuestas: ' + ' / '.join(p['titulos'][1:]).replace(']', ')') + ']')
    if p['capitulos']:
        filas = [f'{reloj(c["t_s"])} {c["titulo"]}' + (f' [{TIPOS[c["tipo"]]}]' if c.get('tipo') in TIPOS else '') for c in p['capitulos'] if c['t_s'] < segundos]
        cuerpo.append('## Capítulos\n\n' + '\n'.join(filas))
    refs = [f'- {r["texto"].strip()}' + (f' doi:{r["doi"]}' if r.get('doi') else '') for r in p.get('referencias', [])]
    cuerpo.append('## Fuentes\n\n' + ('\n'.join(refs) if refs else '- [pendiente: añadir las fuentes del vídeo]'))
    cuerpo = '\n\n'.join(cuerpo)
    datos = {'tipo': 'video', 'ruta': 'videos/' + nombre_web(titulo), 'titulo': titulo, 'descripcion': corta, 'idioma': p.get('idioma', 'es'), 'estado': 'borrador',
             'actualizado': hoy, 'video': video or '[completar]', 'fecha': hoy, 'segundos': segundos, 'tema': tema,
             'origen': p['id'], 'huella': p['huella'], 'texto_importado': hashlib.sha256(cuerpo.encode()).hexdigest()[:16]}
    return datos, '\n'.join(f'{k}: {v}' for k, v in datos.items()) + '\n---\n' + cuerpo + '\n'


def importar(carpeta, tema, video=None, borradores=None, publicadas=None, hoy=None):
    """Devuelve (qué ha pasado, ruta del borrador)."""
    borradores, publicadas = borradores or construir.PRIVADO / 'borradores', publicadas or construir.CONTENIDO / 'paginas'
    p = leer_paquete(carpeta)
    datos, texto = redactar(p, tema, video, hoy or date.today().isoformat())
    for f in sorted(publicadas.glob('*.md')):
        if paginas.leer(f).get('origen') == p['id']:
            return 'ya está publicada: los cambios se hacen a mano', f
    destino = borradores / (nombre_web(p['titulos'][0]) + '.md')
    for f in sorted(borradores.glob('*.md')):
        viejo = paginas.leer(f)
        if viejo.get('origen') != p['id']:
            continue
        if viejo.get('huella') == p['huella']:
            return 'sin cambios', f
        if hashlib.sha256(viejo['cuerpo'].encode()).hexdigest()[:16] != viejo.get('texto_importado'):
            aparte = f.with_suffix('.version-nueva.txt')
            aparte.write_text(texto, encoding='utf-8', newline='\n')
            return 'el borrador se había tocado a mano: la versión nueva queda al lado', aparte
        destino = f
        break
    else:
        if destino.exists():
            raise SystemExit(f'Ya hay otro borrador llamado {destino.name}')
    borradores.mkdir(parents=True, exist_ok=True)
    nuevo = not destino.exists()
    destino.write_text(texto, encoding='utf-8', newline='\n')
    if p['transcripcion']:
        destino.with_suffix('.transcripcion.txt').write_text(p['transcripcion'] + '\n', encoding='utf-8', newline='\n')
    return 'borrador creado' if nuevo else 'borrador actualizado', destino


def autoprueba():
    """Pruebas con datos inventados, en una carpeta temporal."""
    f = []
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        caja, bor, pub = t / 'Mi vídeo' / 'montaje', t / 'borradores', t / 'publicadas'
        for d in (caja / 'subtitulos', bor, pub):
            d.mkdir(parents=True)
        y = {'version': 1, 'huella': 'aaa', 'titulos': ['¿Por qué bostezamos?', 'El bostezo'], 'descripcion': 'Un vídeo de prueba.\n\nCapítulos:\n0:00 Inicio',
             'capitulos': [{'t_s': 0, 'titulo': 'Inicio'}, {'t_s': 70, 'titulo': 'Final'}, {'t_s': 500, 'titulo': 'Fuera del vídeo'}], 'etiquetas': []}
        (caja / 'youtube.json').write_text(json.dumps(y), encoding='utf-8')
        (caja / 'subtitulos' / 'x - Video completo.srt').write_text('1\n00:00:00,000 --> 00:00:02,000\nHola\n\n2\n00:01:30,000 --> 00:01:40,000\nAdiós\n', encoding='utf-8')
        antes = {x: x.read_bytes() for x in caja.rglob('*') if x.is_file()}
        que, ruta = importar(caja, 'naturaleza', 'a' * 11, bor, pub, '2026-01-01')
        p = paginas.leer(ruta)
        if que != 'borrador creado' or p['estado'] != 'borrador' or p['ruta'] != 'videos/por-que-bostezamos':
            f.append(f'no crea bien el borrador ({que}, {p["ruta"]})')
        if 'Fuera del vídeo' in p['cuerpo'] or '01:10 Final' not in p['cuerpo']:
            f.append('no filtra los capítulos que caen fuera del vídeo')
        if not any('Solo se publica lo aprobado' in x for x in paginas.revisar(p, {}, publicar=True)):
            f.append('un borrador importado se podría publicar sin revisión')
        if importar(caja, 'naturaleza', 'a' * 11, bor, pub)[0] != 'sin cambios' or len(list(bor.glob('*.md'))) != 1:
            f.append('repetir la importación duplica el borrador')
        (caja / 'youtube.json').write_text(json.dumps({**y, 'huella': 'bbb', 'descripcion': 'Texto corregido.'}), encoding='utf-8')
        if importar(caja, 'naturaleza', 'a' * 11, bor, pub)[0] != 'borrador actualizado' or 'corregido' not in ruta.read_text(encoding='utf-8'):
            f.append('no actualiza un borrador intacto')
        ruta.write_text(ruta.read_text(encoding='utf-8') + '\nNota de Aleix.\n', encoding='utf-8')
        (caja / 'youtube.json').write_text(json.dumps({**y, 'huella': 'ccc'}), encoding='utf-8')
        if 'a mano' not in importar(caja, 'naturaleza', 'a' * 11, bor, pub)[0] or 'Nota de Aleix' not in ruta.read_text(encoding='utf-8'):
            f.append('pisa un borrador corregido a mano')
        if any(x.read_bytes() != b for x, b in antes.items() if x.suffix == '.srt') or list(pub.iterdir()):
            f.append('modifica la carpeta del editor o escribe en lo publicado')
        otro = t / 'otro'
        otro.mkdir()
        base = {'formato': FORMATO, 'id': 'x', 'huella': 'h', 'titulos': ['Uno'], 'resumen': 'R', 'capitulos': []}
        for malo, busca in (({**base}, 'excluidos'), ({**base, 'formato': 'otra/9'}, 'desconocido'),
                            ({**base, 'exclusiones_aplicadas': True, 'archivos': {'subtitulos': '../fuera.srt'}}, 'de fuera')):
            (otro / 'publicacion.json').write_text(json.dumps(malo), encoding='utf-8')
            try:
                importar(otro, 'naturaleza', None, bor, pub)
                f.append(f'acepta un paquete que debería rechazar ({busca})')
            except SystemExit as e:
                if busca not in str(e):
                    f.append(f'rechaza el paquete por otro motivo: {e}')
    return f


if __name__ == '__main__':
    a = argparse.ArgumentParser(description='Crea un borrador de página a partir de lo que entrega el editor')
    a.add_argument('carpeta')
    a.add_argument('--tema', required=True, choices=[t['id'] for t in construir.leer(construir.CONTENIDO / 'videos.json')['temas']])
    a.add_argument('--video', help='identificador de YouTube, si ya está subido')
    a = a.parse_args()
    que, ruta = importar(a.carpeta, a.tema, a.video)
    print(f'{que}: {ruta}')
