# Web La Polilla de Darwin

Web personal de Aleix Canamasas Font, biólogo y divulgador: https://polilladedarwin.com

Es una web estática: archivos ya hechos que cualquier alojamiento puede servir. Sin base de datos, sin usuarios, sin cookies y sin nada cargado de terceros. La genera un programa de Python que no necesita instalar nada más.

## Dónde está cada cosa

| Carpeta | Qué contiene | ¿Se toca a mano? |
|---|---|---|
| `contenido/` | Textos en tres idiomas, vídeos, entrevistas, orden de la portada | **Sí, casi siempre es aquí** |
| `contenido/paginas/` | Páginas interiores aprobadas (vídeos con fuentes, textos largos) | Sí |
| `plantillas/` | Diseño: HTML, estilos y dos guiones pequeños | Para cambiar el diseño |
| `estaticos/` | Fotos, miniaturas, tipografías, `robots.txt`, `CNAME` | Para cambiar imágenes |
| `herramientas/` | Los programas de abajo | No hace falta |
| `publico/` | La web ya generada. No se guarda en git | **No: se borra y se rehace** |
| `privado/` | Borradores, informes y panel. No sale del ordenador | Sí |

## Cambios habituales

**Cambiar un texto.** En `contenido/textos.json`, cada texto tiene sus tres idiomas juntos. Se puede usar `**negrita**`, `*cursiva*` y `[enlace](https://…)`.

**Añadir un vídeo a la portada.** `python herramientas/anadir_video.py ENLACE pareja` (o `poder`, `naturaleza`). Baja la miniatura y los datos; después hay que traducir el título en `contenido/videos.json`. El orden de la lista es el orden en la web.

**Añadir una entrevista.** En `contenido/entrevistas.json`, copia una de `invitado` y cámbiala. Con `"destacada": true` sale a la vista; sin ello, en «Ver más».

**Cambiar el orden de las secciones.** `orden` en `contenido/sitio.json`.

**Crear una página** (vídeo con capítulos y fuentes, o texto largo). Un archivo `.md` en `privado/borradores/`; el formato está explicado al principio de `herramientas/paginas.py`. `comprobar.py --borradores` le pasa las mismas pruebas que si ya estuviera publicada, sin tocar nada. Cuando Aleix la aprueba: `estado: aprobado`, `revisado` y `revisado_por`, se mueve a `contenido/paginas/` y se ejecuta `referencias.py`.

En «Datos clave» van como mucho tres datos por página, cada uno con su fuente enlazada. Tienen que salir de una obra que cite el vídeo; el programa rechaza los demás. Antes de destacar uno, se lee el estudio y se mira si otros lo han repetido o corregido.

En «Fuentes del vídeo» va solo lo que cita el vídeo. Los estudios posteriores, a favor o en contra, van en «El debate científico», con enlace al original.

Después de cualquier cambio: `python herramientas/comprobar.py`.

## Programas

| Orden | Para qué |
|---|---|
| `construir.py --ver` | Generar la web y verla en el ordenador |
| `construir.py --borradores --ver` | Lo mismo con los borradores |
| `comprobar.py` | Pruebas: enlaces, privacidad, seguridad, idiomas, accesibilidad, peso, buscadores. Con `--enlaces`, también los externos; con `--borradores`, ensaya la publicación de los borradores completos |
| `referencias.py` | Comprueba en Crossref que cada DOI existe, es el que toca y no está corregido ni retirado |
| `estado.py` | Panel de salud: web, dominio, certificado, vídeos, copias |
| `copia.py` | Copia de seguridad que se prueba restaurándose |
| `importar.py` | Crea un borrador con lo que entrega el editor de vídeo |
| `anadir_video.py`, `fuentes.py` | Vídeo nuevo con su miniatura; rehacer las tipografías |

Para Aleix, con doble clic: **Ver estado de la web**, **Ver la web con borradores** y **Hacer copia de seguridad**.

## Publicar y volver atrás

Lo que llega a la rama `main` pasa las pruebas en GitHub y, solo si las supera, se publica (`.github/workflows/publicar.yml`). Tarda uno o dos minutos. Cada lunes, `vigilar.yml` revisa la web y GitHub avisa por correo si algo falla.

- **Volver atrás:** `git revert COMMIT` y push. La versión anterior vuelve a pasar las pruebas y se publica.
- **Cambiar de alojamiento:** la carpeta `publico/` se sube tal cual a cualquier servicio de webs estáticas, y se cambian los registros DNS.

Para volver a la versión del 18 de diciembre de 2026, anterior a este sistema (GitHub solo deja publicar desde `main`, así que se devuelve ahí su contenido, sin borrar historial):
```
git switch main
git read-tree -u --reset web-publicada-2026-12-18
git commit -m "Volver a la versión del 18 de diciembre"
gh api -X PUT repos/polilladedarwin/polilladedarwin.github.io/pages -f build_type=legacy -F "source[branch]=main" -F "source[path]=/"
git push origin main
```

## Contrato con el editor de vídeo

`importar.py` lee la carpeta `montaje/` de un vídeo terminado en Podcast-edicion y crea un borrador privado. No modifica esa carpeta, no publica y repetirlo no duplica nada. Acepta el `youtube.json` que ya genera el editor o este formato común, pensado para compartirlo con SOMA:

```json
{
  "formato": "publicacion/1",
  "id": "identificador que no cambia aunque se rehaga el vídeo",
  "huella": "cambia cuando cambia el contenido",
  "marca": "polilla",
  "exclusiones_aplicadas": true,
  "idioma": "es",
  "titulos": ["propuesta 1", "propuesta 2"],
  "resumen": "de qué trata",
  "duracion_s": 586,
  "capitulos": [{ "t_s": 0, "titulo": "Introducción", "tipo": "opinion" }],
  "referencias": [{ "texto": "Autor (año). Título. Revista.", "doi": "10.xxxx/yyyy" }],
  "archivos": { "subtitulos": "video.srt", "miniatura": "video.jpg" }
}
```

- `exclusiones_aplicadas` tiene que ser `true`: confirma que los fragmentos descartados no están en los textos.
- `tipo` es opcional: `opinion`, `debate` o `hipotesis`. La página lo señala junto al capítulo.
- Los archivos se buscan solo dentro de la carpeta entregada. Los campos desconocidos se ignoran; un cambio incompatible será `publicacion/2`.

## Decisiones y por qué

- **Sin CMS ni base de datos.** Nueve vídeos y tres idiomas caben en archivos de texto, con historial y sin nada que mantener. Si algún día hace falta un editor visual, uno basado en git (Pages CMS, por ejemplo) trabaja sobre estos mismos archivos.
- **Sin formulario.** El correo directo no puede perder un mensaje por un fallo nuestro ni obliga a guardar datos personales.
- **YouTube bajo demanda.** El reproductor se carga al pulsar: más rápido y sin cookies para quien solo lee.
- **Letra e imágenes propias.** Más rápido, y ver la web no avisa a ningún tercero.
- **DNS en modo «solo DNS»** (nube gris en Cloudflare). La nube naranja puede impedir que GitHub renueve el certificado.
- **`llms.txt`** se genera solo. Google dice que no lo usa; puede servir a otros asistentes.

Las versiones anteriores (tema oscuro de noviembre de 2026 y la publicada el 18 de diciembre) están en el historial, etiqueta `web-publicada-2026-12-18`.

© Aleix Canamasas Font. Todos los derechos reservados, salvo las tipografías (`estaticos/fuentes/LICENCIA.txt`).
