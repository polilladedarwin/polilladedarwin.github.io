# Reglas para asistentes (Claude, Codex u otros)

Web personal de Aleix Canamasas Font. Cómo está hecha: `LEEME.md`.

1. **No hacer push a `main` ni cambiar ajustes de GitHub, DNS, correo o YouTube sin permiso expreso de Aleix.** Lo que llega a `main` se publica.
2. **El repositorio es público.** Informes, borradores, datos de cuentas y notas internas van en `privado/`, que git ignora. Nunca claves ni códigos, tampoco ahí.
3. No editar `publico/`: se genera. Los textos y datos están en `contenido/`; el diseño, en `plantillas/`.
4. Antes de dar algo por terminado: `python herramientas/comprobar.py`. No quitar una prueba para que pase. Cada fallo grave nuevo se convierte en una prueba.
5. No inventar méritos, cifras, opiniones ni referencias. Las fuentes científicas llevan DOI y pasan `herramientas/referencias.py`. Lo que no se pueda confirmar se marca `[pendiente: …]` y se pregunta.
6. Solo Aleix aprueba contenido (`estado: aprobado`). La IA puede preparar borradores, no publicarlos.
7. Sin dependencias nuevas ni servicios externos si Python y el navegador bastan. La web no carga nada de terceros.
8. Estilo aprobado: lámina de museo, papel claro, tinta verde, poco texto y YouTube por delante. Los cambios de identidad se enseñan antes con «Ver la web con borradores».
9. Escribir en castellano claro. Los textos visibles van en castellano, catalán e inglés.
