# Web La Polilla de Darwin

Web personal de Aleix Canamasas Font, biólogo y divulgador (La Polilla de Darwin).
Este proyecto empezó como dos artifacts de Claude (21 nov 2026) y aquí se convierte en la web real.

## Qué hay en esta carpeta

| Archivo | Qué es |
|---|---|
| `index.html` | **Versión naturalista** (la última, la buena): papel claro, tinta verde, estilo lámina de museo. |
| `version-oscura/index.html` | Versión anterior, en tema oscuro con acento naranja. Solo como referencia. |
| `aleix.jpg` | Retrato de estudio (portada, "Lám. 0"). |
| `aleix-podcast.jpg` | Foto en plató de podcast (sección "Sobre mí"). |
| `favicon.svg` | Icono de la pestaña: el emblema de la polilla sobre papel. |

Artifacts originales (públicos):
- Naturalista: https://claude.ai/artifact/Y73h3P9ceMhJxfntQiso1A
- Oscura: https://claude.ai/artifact/FFS19Bj7CzbhYxNkXaJz54

## Cómo está hecha

- Un solo `index.html`, sin framework: HTML + CSS + JavaScript dentro del archivo.
- Tres idiomas (ES / CA / EN) con botones en la cabecera. Los textos están en el objeto `I18N` del script y en los atributos `data-i18n` del HTML.
- Lámina interactiva de la polilla *Biston betularia* dibujada en `<canvas>`, con botones 1848 · typica / 1895 · carbonaria.
- Fuentes de Google Fonts: Source Serif 4 y Public Sans.

## Secciones

Portada (botón a YouTube) · Franja "Ha conversado en" · Vídeos por temas (9, miniaturas en `videos/`) · Sobre mí · SOMA · Entrevistas (6 visibles, 8 plegadas) · El nombre (lámina de la polilla) · Apóyame (YouTube y Revolut) y Trabaja conmigo · Contacto · Pie.

Criterio: poco texto, frases cortas y YouTube por delante. No se muestran secciones "Próximamente".

## Pendiente / a revisar

- ~~**Fallo conocido:** `<meta name="description">` con restos de código.~~ Arreglado en `index.html` (14 dic 2026). Sigue en `version-oscura/` (solo referencia).
- Retirados el 16 dic 2026 hasta que existan: artículos, newsletter y Patreon, Ko-fi, PayPal, Bitcoin y Monero. Los textos están en el historial de git (commit anterior al rediseño).
- Publicada en https://polilladedarwin.com (GitHub Pages; dominio y DNS en Cloudflare). Cada push a `main` actualiza la web.
- Vista previa al compartir: título, descripción e imagen (`aleix.jpg`) puestos.

## Revisado (14 dic 2026)

- Todos los enlaces externos responden (28 vídeos de YouTube, 2 episodios de Spotify, Revolut, canales).
- Todos los enlaces internos (#secciones) existen.
