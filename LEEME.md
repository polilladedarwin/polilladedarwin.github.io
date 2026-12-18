# Web La Polilla de Darwin

Web personal de Aleix Canamasas Font, biólogo y divulgador (La Polilla de Darwin).
Este proyecto empezó como dos artifacts de Claude (21 nov 2026) y aquí se convierte en la web real.

## Qué hay en esta carpeta

| Archivo | Qué es |
|---|---|
| `index.html` | Página principal en castellano y plantilla de las otras dos (`ca/`, `en/`). Estilo lámina de museo: papel claro, tinta verde. |
| `version-oscura/index.html` | Versión anterior, en tema oscuro con acento naranja. Solo como referencia. |
| `aleix.jpg` | Retrato de estudio (portada, "Lám. 0"). |
| `aleix-podcast.jpg` | Foto en plató de podcast (sección "Sobre mí"). |
| `favicon.svg` | Icono de la pestaña: el emblema de la polilla sobre papel. |

Artifacts originales (públicos):
- Naturalista: https://claude.ai/artifact/Y73h3P9ceMhJxfntQiso1A
- Oscura: https://claude.ai/artifact/FFS19Bj7CzbhYxNkXaJz54

## Cómo está hecha

- Sin framework: HTML + CSS + JavaScript en un solo archivo por idioma.
- **Plantilla:** `index.html` (castellano). **Textos de los tres idiomas:** `herramientas/traducciones.json` (atributos `data-i18n` del HTML).
- **Generar la web:** `python herramientas/construir.py`. Escribe `index.html`, `ca/index.html`, `en/index.html` y `sitemap.xml`, con título, descripción, hreflang y datos estructurados (JSON-LD) de cada idioma. Ejecutarlo siempre después de cambiar textos o vídeos (los datos de SEO y la lista de vídeos están en el propio script). No editar a mano `ca/` ni `en/`.
- Lámina interactiva de la polilla *Biston betularia* dibujada en `<canvas>`.
- Fuentes de Google Fonts: Source Serif 4 y Public Sans.

## SEO y buscadores de IA

| Archivo | Para qué |
|---|---|
| `robots.txt` | Permite todos los buscadores y asistentes de IA (GPTBot, ClaudeBot, PerplexityBot, Google-Extended…). Indica el sitemap. |
| `sitemap.xml` | Las tres páginas con sus versiones de idioma. Lo genera `construir.py`. |
| `llms.txt` | Resumen en texto para modelos de IA: quién es Aleix, temas, vídeos y canales. Actualizarlo a mano si cambian los vídeos. |
| `og.jpg` | Imagen al compartir en redes (1200×630). Plantilla: `herramientas/tarjeta.html`. |
| `apple-touch-icon.png` | Icono al guardar la web en el móvil. |
| `404.html` | Página de error con enlace al inicio y a YouTube. |

`version-oscura/` y `herramientas/` están excluidas de los buscadores.

## Secciones

Portada (botón a YouTube) · Franja "Ha conversado en" · Vídeos por temas (9, miniaturas en `videos/`) · Sobre mí · SOMA · Entrevistas (6 visibles, 8 plegadas) · El nombre (lámina de la polilla) · Apóyame (YouTube y Revolut) y Trabaja conmigo · Contacto · Pie.

Criterio: poco texto, frases cortas y YouTube por delante. No se muestran secciones "Próximamente".

## Pendiente / a revisar

- ~~**Fallo conocido:** `<meta name="description">` con restos de código.~~ Arreglado en `index.html` (14 dic 2026). Sigue en `version-oscura/` (solo referencia).
- Retirados el 16 dic 2026 hasta que existan: artículos, newsletter y Patreon, Ko-fi, PayPal, Bitcoin y Monero. Los textos están en el historial de git (commit anterior al rediseño).
- Publicada en https://polilladedarwin.com (GitHub Pages; dominio y DNS en Cloudflare). Cada push a `main` actualiza la web.
- SEO preparado el 18 dic 2026 (ver arriba). Pendiente de Aleix: dar de alta la web en Google Search Console y Bing Webmaster Tools.

## Revisado (14 dic 2026)

- Todos los enlaces externos responden (28 vídeos de YouTube, 2 episodios de Spotify, Revolut, canales).
- Todos los enlaces internos (#secciones) existen.
