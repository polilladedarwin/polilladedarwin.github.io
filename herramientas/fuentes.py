"""Rehace los archivos de letra de la web a partir de los originales de Google Fonts.

  pip install "fonttools[woff]"      (solo hace falta para esto)
  python herramientas/fuentes.py

Casi nunca hace falta: solo si se cambia de tipografía o falta algún carácter. Reduce cada fuente a los
caracteres de castellano, catalán, inglés y la mayoría de lenguas europeas occidentales, y a los grosores
que usa la web: de 272 KB a 95 KB. Las letras griegas (α, β, Ω…) van en un archivo aparte que el
navegador solo descarga en las páginas que las usan. Licencia abierta OFL: ver estaticos/fuentes/LICENCIA.txt.
"""
import io
import urllib.request

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from construir import ESTATICOS, RAIZ

ORIGEN = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
RANGOS = ((0x20, 0x7E), (0xA0, 0xFF), (0x152, 0x153), (0x160, 0x161), (0x17D, 0x17E), (0x2010, 0x2015), (0x2018, 0x201E), (0x2022, 0x2022), (0x2026, 0x2026),
          (0x2032, 0x2032), (0x2039, 0x203A), (0x2074, 0x2079), (0x2080, 0x2089), (0x20AC, 0x20AC), (0x2190, 0x2193), (0x2196, 0x2199), (0x2212, 0x2212))
GRIEGO = ((0x391, 0x3A1), (0x3A3, 0x3A9), (0x3B1, 0x3C9))
FUENTES = {
    'source-serif-4.woff2': ('sourceserif4/SourceSerif4%5Bopsz,wght%5D.ttf', {'wght': (400, 600), 'opsz': (20, 60)}, ()),
    'source-serif-4-cursiva.woff2': ('sourceserif4/SourceSerif4-Italic%5Bopsz,wght%5D.ttf', {'wght': 400, 'opsz': 30}, ()),
    'public-sans.woff2': ('publicsans/PublicSans%5Bwght%5D.ttf', {'wght': (400, 700)}, ('calt', 'tnum')),
    'source-serif-4-griego.woff2': ('sourceserif4/SourceSerif4%5Bopsz,wght%5D.ttf', {'wght': (400, 600), 'opsz': 20}, ()),
}

comunes = None
for nombre, (ruta, ejes, extra) in FUENTES.items():
    fuente = instancer.instantiateVariableFont(TTFont(io.BytesIO(urllib.request.urlopen(ORIGEN + ruta).read())), ejes)
    op = subset.Options(layout_features=['kern', 'liga', 'ccmp', 'locl', 'mark', 'mkmk', *extra], hinting=False, desubroutinize=True, notdef_outline=True, name_IDs=['*'])
    s = subset.Subsetter(op)
    griego = 'griego' in nombre
    s.populate(unicodes=[c for a, b in (GRIEGO if griego else RANGOS) for c in range(a, b + 1)])
    s.subset(fuente)
    fuente.flavor = 'woff2'
    destino = ESTATICOS / 'fuentes' / nombre
    fuente.save(destino)
    if not griego:
        letras = {chr(c) for c in fuente.getBestCmap() if c > 32 and c not in (0xA0, 0xAD)}
        comunes = letras if comunes is None else comunes & letras
    print(nombre, destino.stat().st_size // 1024, 'KB')
(RAIZ / 'herramientas/fuentes-caracteres.txt').write_text(''.join(sorted(comunes)) + '\n', encoding='utf-8', newline='\n')
