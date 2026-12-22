"""Comprueba en Crossref las referencias científicas y guarda el resultado en contenido/referencias.json.

  python herramientas/referencias.py            comprueba las nuevas y las que llevan más de 90 días sin mirar
  python herramientas/referencias.py --todas    vuelve a comprobarlas todas

Detecta: DOI que no existen, DOI que corresponden a otro artículo, y artículos corregidos o retirados.
Las de los borradores se guardan aparte, en privado/referencias.json: el repositorio es público.
Crossref es el registro oficial de DOI: gratuito y sin cuenta. No se envía ningún dato personal.
"""
import argparse
import difflib
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

import paginas
from construir import CONTENIDO, PRIVADO, leer

REGISTRO, REGISTRO_PRIVADO = CONTENIDO / 'referencias.json', PRIVADO / 'referencias.json'
CADUCA = 90


def normal(t):
    t = unicodedata.normalize('NFD', re.sub(r'<[^>]+>', '', t).lower())
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in t if unicodedata.category(c) != 'Mn')).strip()


def parecido(titulo, cita):
    """Qué parte del título oficial aparece seguida en la cita (0 a 1). Vale el título sin su subtítulo."""
    b, mejor, corto = normal(cita), 0, re.split(r'[:.?] ', titulo)[0]
    for t in {titulo, corto if len(corto.split()) >= 4 else titulo}:
        a = normal(t)
        mejor = max(mejor, difflib.SequenceMatcher(None, a, b, autojunk=False).find_longest_match().size / max(1, len(a)))
    return mejor


def consultar(doi):
    pet = urllib.request.Request('https://api.crossref.org/works/' + urllib.parse.quote(doi, safe='/'), headers={'User-Agent': 'comprobador-de-referencias/1.0'})
    for intento in range(3):
        try:
            return json.load(urllib.request.urlopen(pet, timeout=40))['message']
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except OSError:
            pass
        time.sleep(2 * (intento + 1))
    raise ConnectionError('Crossref no responde')


def ficha(m):
    def anio(x):
        return ((x or {}).get('date-parts') or [[None]])[0][0]
    return {
        'titulo': (m.get('title') or [''])[0], 'anio': anio(m.get('issued')), 'revista': (m.get('container-title') or [''])[0],
        'comprobado': date.today().isoformat(),
        'avisos': [{'tipo': u.get('type'), 'doi': u.get('DOI'), 'anio': anio(u.get('updated'))} for u in m.get('updated-by', [])],
    }


def citas(borradores=False):
    """{doi: (texto de la cita o None, dónde aparece)}: lo publicado o, aparte, los borradores."""
    salida = {}
    for f in sorted((PRIVADO / 'borradores' if borradores else CONTENIDO / 'paginas').glob('*.md')):
        p = paginas.leer(f)
        for linea in paginas.lineas_fuentes(p):
            m = paginas.DOI.search(linea)
            if m:
                salida[m[1]] = (paginas.DOI.sub('', linea), f.name)
        for doi in paginas.dois(p, todos=True):
            salida.setdefault(doi, (None, f.name))
    if not borradores:
        for clave, x in leer(CONTENIDO / 'textos.json').items():
            for doi in re.findall(r'https://doi\.org/(10\.[^)\s]+)', ' '.join(x.values())):
                salida.setdefault(doi, (None, f'textos.json · {clave}'))
    return salida


def comprobar(lista, registro, todas=False, pedir=consultar):
    """Devuelve (registro actualizado, errores, avisos)."""
    registro = dict(registro)
    limite = (date.today() - timedelta(days=CADUCA)).isoformat()
    errores, avisos = [], []
    for doi, (cita, donde) in lista.items():
        r = registro.get(doi)
        if todas or not r or r['comprobado'] < limite:
            m = pedir(doi)
            if m is None:
                registro.pop(doi, None)
                errores.append(f'{donde}: el DOI {doi} no existe')
                continue
            r = registro[doi] = ficha(m)
        if cita and parecido(r['titulo'], cita) < .8:
            errores.append(f'{donde}: el DOI {doi} es de otro artículo: «{r["titulo"]}»')
        for a in r['avisos']:
            avisos.append(f'{donde}: {doi} · {paginas.AVISOS.get(a["tipo"], a["tipo"])} ({a["anio"]}, doi:{a["doi"]})')
    return {k: registro[k] for k in sorted(registro) if k in lista}, errores, avisos


if __name__ == '__main__':
    a = argparse.ArgumentParser(description='Comprueba las referencias científicas')
    a.add_argument('--todas', action='store_true')
    a = a.parse_args()
    total, errores, avisos = 0, [], []
    for archivo, borradores in ((REGISTRO, False), (REGISTRO_PRIVADO, True)):
        if borradores and not PRIVADO.exists():
            continue
        try:
            nuevo, e, v = comprobar(citas(borradores), leer(archivo) if archivo.exists() else {}, a.todas)
        except ConnectionError as fallo:
            print(fallo, file=sys.stderr)
            sys.exit(2)
        archivo.write_text(json.dumps(nuevo, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        total, errores, avisos = total + len(nuevo), errores + e, avisos + v
    for x in avisos:
        print('aviso ·', x)
    for x in errores:
        print('ERROR ·', x, file=sys.stderr)
    print(f'{total} referencias comprobadas, {len(errores)} con error, {len(avisos)} con correcciones o avisos')
    sys.exit(1 if errores else 0)
