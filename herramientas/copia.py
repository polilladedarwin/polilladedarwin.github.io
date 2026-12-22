"""Hace una copia de seguridad de la web y la prueba restaurándola de verdad en una carpeta temporal.

  python herramientas/copia.py                     guarda en Documentos/Copias web Polilla
  python herramientas/copia.py --destino E:/Copias guarda en otro disco (lo recomendable una vez al mes)
  python herramientas/copia.py --probar CARPETA    comprueba una copia antigua sin crear otra

Cada copia incluye todo el historial, la web lista para subir a cualquier alojamiento, tu carpeta privada
y los registros DNS. Solo cuenta como «verificada» si, partiendo solo de la copia, se regenera una web
idéntica y pasa todas las pruebas. No borra copias anteriores.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

import construir

RAIZ = construir.RAIZ
POR_DEFECTO = RAIZ.parent / 'Copias web Polilla'
DOMINIO = 'polilladedarwin.com'

RESTAURAR = '''CÓMO RECUPERAR polilladedarwin.com CON ESTA COPIA

Si solo quieres que la web vuelva a verse (15 minutos, sin saber programar)
1. Descomprime «web-lista.zip».
2. Súbela a un alojamiento de webs estáticas. Por ejemplo, en Cloudflare: Workers & Pages → Create →
   sube la carpeta. Te da una dirección provisional para comprobar que se ve bien.
3. En ese mismo servicio, añade el dominio polilladedarwin.com y sigue sus instrucciones de DNS.
   Los registros que había están en «dns.txt».

Si quieres recuperar el proyecto entero para seguir trabajando
1. Instala Git (git-scm.com) y Python 3.12 o posterior (python.org).
2. Abre una terminal en esta carpeta y ejecuta:
      git clone repositorio.bundle web-polilladedarwin
3. Descomprime «privado.zip» dentro de esa carpeta (informes, borradores y manual).
4. Comprueba que todo funciona:
      cd web-polilladedarwin
      python herramientas/comprobar.py
5. Lee LEEME.md: explica cómo está hecha y cómo se publica.

«manifiesto.json» dice qué versión es y la huella de cada archivo.
'''


def git(*orden, en=RAIZ):
    r = subprocess.run(['git', *orden], cwd=en, capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        raise SystemExit(f'git {orden[0]}: {r.stderr.strip()}')
    return r.stdout.strip()


def sha(ruta):
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def comprimir(carpeta, zip_, omitir=()):
    n = 0
    with zipfile.ZipFile(zip_, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(carpeta.rglob('*')):
            r = f.relative_to(carpeta)
            if f.is_file() and r.parts[0] not in omitir and '__pycache__' not in r.parts:
                z.write(f, r.as_posix())
                n += 1
    return n


def registros_dns():
    lineas = []
    for nombre, tipos in ((DOMINIO, 'A AAAA MX TXT NS CAA DS'), ('www.' + DOMINIO, 'CNAME'), ('_dmarc.' + DOMINIO, 'TXT')):
        for tipo in tipos.split():
            pet = urllib.request.Request(f'https://cloudflare-dns.com/dns-query?name={nombre}&type={tipo}', headers={'accept': 'application/dns-json'})
            try:
                resp = json.load(urllib.request.urlopen(pet, timeout=20)).get('Answer', [])
            except OSError:
                return 'No se han podido consultar (sin conexión)\n'
            lineas += [f'{nombre}\t{tipo}\t{a["data"]}' for a in resp] or [f'{nombre}\t{tipo}\t(ninguno)']
    return '\n'.join(lineas) + '\n'


def contenido_zip(zip_):
    with zipfile.ZipFile(zip_) as z:
        return {n: hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}


def probar(copia):
    """Restaura la copia en una carpeta temporal y devuelve la lista de problemas (vacía si es buena)."""
    m = json.loads((copia / 'manifiesto.json').read_text(encoding='utf-8'))
    fallos = [f'{n} está dañado o falta' for n, h in m['archivos'].items() if not (copia / n).is_file() or sha(copia / n) != h]
    if fallos:
        return fallos
    with tempfile.TemporaryDirectory() as t:
        t = Path(t) / 'restaurada'
        git('clone', '-q', str(copia / 'repositorio.bundle'), str(t), en=copia)
        git('checkout', '-q', m['version'], en=t)
        r = subprocess.run([sys.executable, '-X', 'utf8', 'herramientas/comprobar.py'], cwd=t, capture_output=True, text=True, encoding='utf-8')
        if r.returncode:
            return ['la web restaurada no pasa las pruebas: ' + (r.stdout + r.stderr).strip()[-600:]]
        nueva = {f.relative_to(t / 'publico').as_posix(): sha(f) for f in (t / 'publico').rglob('*') if f.is_file()}
        guardada = contenido_zip(copia / 'web-lista.zip')
        return [f'la web regenerada difiere en {n}' for n in sorted(set(nueva) | set(guardada)) if nueva.get(n) != guardada.get(n)]


def crear(destino):
    pendientes = git('status', '--porcelain')
    if pendientes:
        raise SystemExit('Hay cambios sin guardar en git. Guárdalos antes (commit) para que la copia los incluya:\n' + pendientes)
    copia = destino / datetime.now().strftime('%Y-%m-%d_%H%M%S')
    copia.mkdir(parents=True)
    try:
        git('bundle', 'create', '-q', str(copia / 'repositorio.bundle'), '--all')
        paginas_web = comprimir(construir.construir(), copia / 'web-lista.zip')
        privados = comprimir(RAIZ / 'privado', copia / 'privado.zip', omitir=('vista-previa',)) if (RAIZ / 'privado').exists() else 0
        (copia / 'dns.txt').write_text(registros_dns(), encoding='utf-8')
        (copia / 'COMO RESTAURAR.txt').write_text(RESTAURAR, encoding='utf-8')
        m = {'creada': datetime.now().isoformat(timespec='seconds'), 'version': git('rev-parse', 'HEAD'), 'rama': git('rev-parse', '--abbrev-ref', 'HEAD'),
             'archivos_web': paginas_web, 'archivos_privados': privados, 'otro_disco': copia.drive.lower() != RAIZ.drive.lower(), 'verificada': None,
             'archivos': {f.name: sha(f) for f in sorted(copia.iterdir())}}
        (copia / 'manifiesto.json').write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding='utf-8')
        fallos = probar(copia)
        if fallos:
            raise SystemExit('La copia NO es válida:\n- ' + '\n- '.join(fallos))
        m['verificada'] = datetime.now().isoformat(timespec='seconds')
        (copia / 'manifiesto.json').write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding='utf-8')
    except BaseException:
        copia.rename(copia.with_name(copia.name + ' (incompleta)'))
        raise
    return copia, m


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = argparse.ArgumentParser(description='Copia de seguridad de la web, comprobada')
    a.add_argument('--destino', type=Path, default=POR_DEFECTO)
    a.add_argument('--probar', type=Path)
    a = a.parse_args()
    if a.probar:
        problemas = probar(a.probar.resolve())
        print('La copia es buena: se ha restaurado y es idéntica.' if not problemas else 'La copia NO sirve:\n- ' + '\n- '.join(problemas))
        sys.exit(bool(problemas))
    donde, m = crear(a.destino)
    print(f'Copia hecha y verificada en {donde} ({sum(f.stat().st_size for f in donde.iterdir()) / 1024 ** 2:.1f} MB)')
    if not m['otro_disco']:
        print('Está en el mismo disco que la web. Una vez al mes, guárdala también en un disco externo: --destino E:/Copias')
