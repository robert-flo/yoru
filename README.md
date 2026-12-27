# Yoru IPTV (copia personal, shadow)

Copia personal tipo *shadow* (no es un fork de GitHub) de las listas IPTV de [`linuxmobile/yoru`](https://github.com/linuxmobile/yoru).

- **`upstream`**: espejo idéntico de lo que publica upstream (solo los 6 archivos de datos). Se actualiza solo.
- **`personal`**: mi copia independiente (la que uso). Nace idéntica a upstream (kickoff) y se regenera sola a diario con el mismo proceso de EPG que upstream. Aquí puedo aplicar mis propios filtros (quitar adultos/idiomas, etc.) sin depender de nadie.

> Si upstream desaparece o se vuelve privado, `personal` sigue funcionando porque vive en este repo.

## URLs para mi TV (rama `personal`)

> Reemplaza `<TU_USUARIO>/<TU_REPO>` por tu usuario y el nombre de este repo.

**Lista recomendada (curada):**
- Playlist (M3U): `https://raw.githubusercontent.com/<TU_USUARIO>/<TU_REPO>/personal/curated.m3u8`
- Guía EPG: `https://raw.githubusercontent.com/<TU_USUARIO>/<TU_REPO>/personal/curated_epg.xml.gz`

**Lista más grande:**
- Playlist (M3U): `https://raw.githubusercontent.com/<TU_USUARIO>/<TU_REPO>/personal/curated_no_epg.m3u8`
- Guía EPG: `https://raw.githubusercontent.com/<TU_USUARIO>/<TU_REPO>/personal/curated_no_epg_epg.xml.gz`

## Cómo usarla en una Smart TV (app IPTV Player)

1. Abre tu app IPTV en la TV.
2. **Add playlist / Añadir lista / Add M3U URL**.
3. Tipo **M3U URL** (no *Xtream Codes*).
4. Nombre (ej. `Yoru`) y pega la URL de la playlist (`.m3u8`).
5. Si pide EPG/guía, pega la URL del EPG (`.xml.gz`).
6. Guarda y recarga.

> Tip: si la app permite añadir la lista desde móvil/PC (QR/web), es más cómodo que escribir la URL con el control.

## Cómo usarla en VLC (PC)

`Medio > Abrir ubicación de red` y pega la URL del `.m3u8`. Mismo concepto que en la TV.

## Cómo se mantiene al día

- `.github/workflows/sync-upstream-mirror.yml` (cada 6 h + manual): descarga los 6 archivos desde upstream y actualiza la rama `upstream` (espejo limpio). Si upstream no responde, falla el run pero no toca `personal`.
- `.github/workflows/refresh-epg.yml` (diario 07:30 UTC + manual, sobre `personal`): ejecuta `scripts/apply-filters.sh` (tus filtros; por ahora no-op) y regenera el EPG con `.github/scripts/build_epg_from_m3u.py`, igual que upstream. Si no hay cambios, no hace commit.

## Filtros personales

Edita `scripts/apply-filters.sh` en la rama `personal` para quitar canales que no quieras (adultos, idiomas, etc.). El workflow de refresh lo ejecuta antes de regenerar el EPG.

## Archivos

- `curated.m3u8` / `curated_no_epg.m3u8`: playlists M3U.
- `curated_epg.xml(.gz)` / `curated_no_epg_epg.xml(.gz)`: guía EPG (XMLTV).

## Notas

- Los streams son de terceros: algunos pueden fallar o estar geobloqueados.
- La lista incluye contenido adulto y varios idiomas (puedes filtrarlo en `personal`).
- La disponibilidad/legalidad depende de tu país. Este repo solo replica/genera la lista.
- Fuente original: [linuxmobile/yoru](https://github.com/linuxmobile/yoru).
