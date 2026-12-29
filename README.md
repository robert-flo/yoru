# Yoru IPTV (copia personal, shadow)

Copia personal tipo *shadow* (no es un fork de GitHub) de las listas IPTV de [`linuxmobile/yoru`](https://github.com/linuxmobile/yoru).

- **`upstream`**: espejo idéntico de lo que publica upstream (solo los 6 archivos de datos). Se actualiza solo.
- **`personal`**: mi copia independiente (la que uso). Nace idéntica a upstream (kickoff) y se regenera sola a diario con el mismo proceso de EPG que upstream. Aquí puedo aplicar mis propios filtros (quitar adultos/idiomas, etc.) sin depender de nadie.

> Si upstream desaparece o se vuelve privado, `personal` sigue funcionando porque vive en este repo.

## URLs para mi TV (rama `personal`)

> Reemplaza `robert-flo/yoru` por tu usuario y el nombre de este repo.

**Lista recomendada (curada):**
- Playlist (M3U): `https://raw.githubusercontent.com/robert-flo/yoru/personal/curated.m3u8`
- Guía EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/curated_epg.xml.gz`

**Lista más grande:**
- Playlist (M3U): `https://raw.githubusercontent.com/robert-flo/yoru/personal/curated_no_epg.m3u8`
- Guía EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/curated_no_epg_epg.xml.gz`

**Mis listas derivadas** (salen de la curada; la base no se toca):

- **Sin adultos** (4.257 canales): `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_sin_adultos.m3u8`
  + EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_sin_adultos_epg.xml.gz`
- **Solo adultos** (27 canales): `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_solo_adultos.m3u8`
  + EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_solo_adultos_epg.xml.gz`
- **Deportes** (429 canales): `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_deportes.m3u8`
  + EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_deportes_epg.xml.gz`
- **Infantil y juvenil** (44 canales, solo en español): `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_infantil.m3u8`
  + EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_infantil_epg.xml.gz`
- **Español** (558 canales, solo canales en español): `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_espanol.m3u8`
  + EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_espanol_epg.xml.gz`
- **Favoritos** (empieza vacía): `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_favorites.m3u8`
  + EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_favorites_epg.xml.gz`
- **Favoritos deportes** (empieza vacía, solo canales de `my_deportes`): `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_favorites_sports.m3u8`
  + EPG: `https://raw.githubusercontent.com/robert-flo/yoru/personal/my_favorites_sports_epg.xml.gz`

### Cómo añadir canales a tus favoritos

Edita `scripts/favorites.txt` (o `scripts/favorites_sports.txt`) y escribe **un canal por línea**, en el orden en que quieras verlo:

```
TNA Wrestling
Clan
ESPN 2
```

No hace falta el nombre exacto ni el id: se busca por `tvg-id`, luego por nombre exacto y luego por coincidencia única. Si una línea coincide con varios canales entran todos (hasta 10); si coincide con más de 10 se omite y se avisa en el log. Las líneas con `#` son comentarios. Al guardar, la lista se regenera en la siguiente pasada diaria (07:30 UTC) o lanzando a mano el workflow *Refresh EPG*.

### Copia de la lista de adultos en un gist secreto

`my_solo_adultos` se publica además en un gist secreto (no listado), para poder
sacarla del repo público sin romper las apps. La URL del gist no se escribe aquí
a propósito: el id vive en los secretos del repo.

- Script: `scripts/publish_gist.py` (crea con `--create` o actualiza con `--gist-id`).
- En el gist los ficheros se llaman `my_extra.m3u8` y `my_extra_epg.xml`: nombre
  neutro a propósito (`--as my_extra`). Renombrar no borra la historia del gist,
  así que para cambiar de nombre hay que crear un gist nuevo y borrar el viejo.
- Workflow: paso *Publish adult list to secret gist*, que se salta solo si faltan
  los secretos `GIST_TOKEN` (PAT con scope `gist`) y `GIST_ID`.
- El `.m3u8` del gist lleva la cabecera `tvg-url` reescrita para apuntar al EPG
  del propio gist, y el EPG se sube descomprimido porque el API de gists solo
  acepta texto.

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
- `.github/workflows/refresh-epg.yml` (diario 07:30 UTC + manual, sobre `personal`): regenera el EPG con `.github/scripts/build_epg_from_m3u.py`, igual que upstream, y después ejecuta `scripts/apply-filters.sh`, que genera mis listas derivadas. Si no hay cambios, no hace commit.

## Listas derivadas (mías)

Las 4 listas base son **de solo lectura**: se reciben como vienen y no se filtran nunca. Mis listas se generan aparte, **siempre a partir de `curated.m3u8`**:

- Definición: `scripts/lists.json`, clave `lists` (añadir una lista = añadir un objeto, sin tocar código).
- Generador: `scripts/build_lists.py` (lee la base, escribe `my_<nombre>.m3u8` + `my_<nombre>_epg.xml.gz`; el EPG se recorta del EPG base, sin descargar nada).
- Prueba en local: `python3 scripts/build_lists.py --dry-run` (conteos y ejemplos, sin escribir) o `--only <nombre>`.
- Cobertura del EPG de cada lista: `python3 scripts/epg_coverage.py` (añade `--detalle` para ver los canales afectados).
- Los "banners" de la lista original (`##### ENGLISH #####`, `####### ADULT ... #######`) no son canales: se descartan por defecto (`keep_banners: true` para conservarlos).
- `keep_name_exceptions` sirve para que un patrón no se lleve por delante canales legítimos (p. ej. *Adult Swim*, *Stingray Pop Adult*, *LA SEXTA*).
- Las líneas `#EXTINF` que vienen malformadas en la base (logos con HTML/srcset incrustado) se reconstruyen limpias y, si el logo no es una URL válida, se descarta.

Filtros disponibles por lista: `include_groups`, `exclude_groups`, `include_countries`, `exclude_countries` (sufijo del `tvg-id`, p. ej. `in`, `br`), `include_name_regex`, `exclude_name_regex`, `keep_unknown_country`, `max_channels`, y `match` (`any`/`all`) para unir reglas de inclusión.

> Nota: el país solo se puede inferir en `curated.m3u8` (ids tipo `algo.us`); en `curated_no_epg.m3u8` los ids son `noepg-*` y no hay idioma ni país. Por eso las derivadas salen solo de la curada.

## Filtros personales

Se definen en `scripts/lists.json` y los aplica `scripts/build_lists.py`. Nunca se editan las listas base.

## Archivos

- `curated.m3u8` / `curated_no_epg.m3u8`: playlists base (solo lectura).
- `curated_epg.xml(.gz)` / `curated_no_epg_epg.xml(.gz)`: guía EPG base (solo lectura).
- `my_*.m3u8` / `my_*_epg.xml.gz`: mis listas derivadas y su EPG recortado.

## Notas

- Los streams son de terceros: algunos pueden fallar o estar geobloqueados.
- La lista incluye contenido adulto y varios idiomas (puedes filtrarlo en `personal`).
- La disponibilidad/legalidad depende de tu país. Este repo solo replica/genera la lista.
- Fuente original: [linuxmobile/yoru](https://github.com/linuxmobile/yoru).
