#!/usr/bin/env python3
"""Genera listas derivadas y su EPG a partir de las listas base.

Las listas base (curated*.m3u8 y sus EPG) son de solo lectura: este script
nunca las modifica. Las listas derivadas se declaran en scripts/lists.json y
se escriben como ficheros nuevos, con su propia cabecera x-tvg-url.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
COUNTRY_RE = re.compile(r"\.([A-Za-z]{2,3})(?:\d+|@[A-Za-z0-9]+)?$")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
BANNER_RE = re.compile(r"^\s*(?:[#*=~_-]\s*){2,}")
QUALITY_RE = re.compile(r"\b(?:hd|fhd|sd|uhd|4k)\b", re.IGNORECASE)
LOGO_BAD_RE = re.compile(r'[<>"]| 1x,| 2x')
KEEP_ATTRS = {"group-title", "catchup", "catchup-source", "catchup-days", "radio", "tvg-shift"}
ATTR_ORDER = ("tvg-id", "tvg-name", "tvg-logo", "group-title")

BASE_LISTS: dict[str, tuple[str, str]] = {
    "curated": ("curated.m3u8", "curated_epg.xml.gz"),
    "no_epg": ("curated_no_epg.m3u8", "curated_no_epg_epg.xml.gz"),
}
RESERVED = {"curated", "curated_no_epg", "curated_epg", "curated_no_epg_epg"}


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def read_playlist(path: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    pending: dict[str, Any] | None = None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#EXTM3U"):
            continue
        if line.startswith("#EXTINF"):
            attrs = dict(ATTR_RE.findall(line))
            name = split_extinf(line)[1] or attrs.get("tvg-name", "")
            pending = {"attrs": attrs, "name": name, "extinf": raw}
            continue
        if line.startswith("#"):
            continue
        if pending is not None:
            pending["url"] = line
            entries.append(pending)
            pending = None
    for entry in entries:
        sanitize_entry(entry)
    return entries


def logo_ok(value: str | None) -> bool:
    return bool(value) and not LOGO_BAD_RE.search(value)


def split_extinf(line: str) -> tuple[str, str]:
    """Separa atributos y nombre por la primera coma fuera de comillas."""
    quoted = False
    for idx, char in enumerate(line):
        if char == '"':
            quoted = not quoted
        elif char == "," and not quoted:
            return line[:idx], line[idx + 1:].strip()
    return line, ""


def sanitize_entry(entry: dict[str, Any]) -> None:
    """Reconstruye la linea EXTINF si trae basura de scraping (HTML o srcset)."""
    line = entry["extinf"]
    attrs = entry["attrs"]
    logo = attrs.get("tvg-logo")
    dirty = "<" in line or ">" in line or (logo is not None and not logo_ok(logo))
    if not dirty:
        return
    if logo is not None and not logo_ok(logo):
        attrs.pop("tvg-logo", None)
    parts = [f'{k}="{attrs[k]}"' for k in ATTR_ORDER if k in attrs]
    parts += [f'{k}="{v}"' for k, v in attrs.items() if k not in ATTR_ORDER and (k.startswith("tvg-") or k in KEEP_ATTRS)]
    entry["extinf"] = f'#EXTINF:-1 {" ".join(parts)},{entry["name"]}'


def channel_id(entry: dict[str, Any]) -> str:
    return (entry["attrs"].get("tvg-id") or "").strip()


MAX_AMBIGUOUS = 10


def read_picks(path: Path) -> list[str]:
    """Lineas utiles de un fichero de favoritos (una por canal, # comenta)."""
    if not path.exists():
        return []
    picks = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            picks.append(line)
    return picks


def resolve_pick(pick: str, entries: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str]:
    """Resuelve una linea a canales: id exacto, nombre exacto o coincidencia unica."""
    low = pick.lower()
    by_id = [e for e in entries if channel_id(e).lower() == low]
    if by_id:
        return by_id, ""
    key = name_key(pick)
    if not key:
        return [], "linea vacia"
    exact = [e for e in entries if name_key(e["name"]) == key]
    if exact:
        return exact, ""
    partial = [e for e in entries if key in name_key(e["name"])]
    if len(partial) == 1:
        return partial, ""
    if 1 < len(partial) <= MAX_AMBIGUOUS:
        return partial, f"{len(partial)} coincidencias"
    if len(partial) > MAX_AMBIGUOUS:
        return [], f"{len(partial)} coincidencias, se omite (se mas especifico)"
    return [], "no encontrado"


def name_key(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    plain = QUALITY_RE.sub(" ", plain)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())


def country(entry: dict[str, Any]) -> str | None:
    match = COUNTRY_RE.search(channel_id(entry))
    return match.group(1).lower() if match else None


def _any_match(values: list[str], entry: dict[str, Any]) -> bool:
    for pattern in values:
        if re.search(pattern, entry["name"], re.IGNORECASE):
            return True
    return False


def filter_entries(entries: list[dict[str, Any]], spec: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    groups_in = [g.lower() for g in spec.get("include_groups", [])]
    groups_out = [g.lower() for g in spec.get("exclude_groups", [])]
    countries_in = [c.lower() for c in spec.get("include_countries", [])]
    countries_out = [c.lower() for c in spec.get("exclude_countries", [])]
    ids_in = {i.lower() for i in spec.get("include_ids", [])}
    picks: list[str] = []
    pick_order: dict[str, int] = {}
    if spec.get("channels_file"):
        picks = read_picks(Path(spec["channels_file"]))
        for pick in picks:
            found, warning = resolve_pick(pick, entries)
            if warning:
                log(f"  favorito {pick!r}: {warning}")
            for entry in found:
                cid = channel_id(entry).lower()
                ids_in.add(cid)
                pick_order.setdefault(cid, len(pick_order))
        log(f"  favoritos: {len(picks)} lineas -> {len(pick_order)} canales")
    names_in = spec.get("include_name_regex", [])
    names_out = spec.get("exclude_name_regex", [])
    exceptions = spec.get("keep_name_exceptions", [])
    keep_unknown = bool(spec.get("keep_unknown_country", True))
    keep_banners = bool(spec.get("keep_banners", False))
    mode = spec.get("match", "any")
    limit = int(spec.get("max_channels", 0) or 0)

    kept: list[dict[str, Any]] = []
    stats = {"base": len(entries), "dropped_include": 0, "dropped_banner": 0, "dropped_group": 0, "dropped_country": 0, "dropped_name": 0, "dropped_limit": 0}

    picks_mode = bool(spec.get("channels_file"))
    for entry in entries:
        if picks_mode and channel_id(entry).lower() not in ids_in:
            stats["dropped_include"] += 1
            continue
        exempt = bool(exceptions) and _any_match(exceptions, entry)
        include_hits: list[bool] = []
        if groups_in:
            include_hits.append((entry["attrs"].get("group-title") or "").lower() in groups_in)
        if countries_in:
            include_hits.append(country(entry) in countries_in)
        if ids_in:
            include_hits.append(channel_id(entry).lower() in ids_in)
        if names_in:
            include_hits.append(False if exempt else _any_match(names_in, entry))
        if include_hits and not (any(include_hits) if mode == "any" else all(include_hits)):
            stats["dropped_include"] += 1
            continue
        if not keep_banners and BANNER_RE.match(entry["name"]):
            stats["dropped_banner"] += 1
            continue
        if groups_out and (entry["attrs"].get("group-title") or "").lower() in groups_out:
            stats["dropped_group"] += 1
            continue
        if countries_out:
            cc = country(entry)
            if cc in countries_out or (cc is None and not keep_unknown):
                stats["dropped_country"] += 1
                continue
        if names_out and not exempt and _any_match(names_out, entry):
            stats["dropped_name"] += 1
            continue
        kept.append(entry)

    if limit and len(kept) > limit:
        stats["dropped_limit"] = len(kept) - limit
        kept = kept[:limit]

    if pick_order:
        kept.sort(key=lambda e: pick_order.get(channel_id(e).lower(), len(pick_order)))

    if spec.get("dedupe_by_name"):
        seen: set[str] = set()
        unique: list[dict[str, Any]] = []
        for entry in kept:
            key = name_key(entry["name"])
            if key and key in seen:
                stats["dropped_dup"] = stats.get("dropped_dup", 0) + 1
                continue
            seen.add(key)
            unique.append(entry)
        kept = unique

    stats["kept"] = len(kept)
    return kept, stats


def retag_group(extinf: str, group_title: str) -> str:
    if 'group-title="' in extinf:
        return re.sub(r'group-title="[^"]*"', f'group-title="{group_title}"', extinf, count=1)
    return extinf.replace("#EXTINF:-1", f'#EXTINF:-1 group-title="{group_title}"', 1)


def write_playlist(path: Path, entries: list[dict[str, Any]], epg_url: str, group_title: str = "") -> None:
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(f'#EXTM3U x-tvg-url="{epg_url}" url-tvg="{epg_url}" tvg-url="{epg_url}"\n')
        for entry in entries:
            extinf = retag_group(entry["extinf"], group_title) if group_title else entry["extinf"]
            fh.write(extinf.rstrip("\r\n") + "\n")
            fh.write(entry["url"] + "\n")
    tmp.replace(path)


def write_epg(path: Path, entries: list[dict[str, Any]], base_epg: Path, keep_plain: bool) -> dict[str, int]:
    wanted = {channel_id(e) for e in entries} - {""}
    tmp = path.with_name(path.name + ".tmp")
    programmes = 0
    with tmp.open("wb") as out:
        out.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="yoru derived list">\n')
        for entry in entries:
            cid = channel_id(entry)
            if not cid:
                continue
            channel = ET.Element("channel", {"id": cid})
            ET.SubElement(channel, "display-name").text = entry["name"] or cid
            logo = entry["attrs"].get("tvg-logo")
            if logo and logo_ok(logo):
                ET.SubElement(channel, "icon", {"src": logo})
            out.write(ET.tostring(channel, encoding="utf-8", short_empty_elements=False))
        with gzip.open(base_epg, "rb") as fh:
            for _event, elem in ET.iterparse(fh, events=("end",)):
                tag = elem.tag.rsplit("}", 1)[-1]
                if tag == "programme":
                    if (elem.get("channel") or "").strip() in wanted:
                        out.write(ET.tostring(elem, encoding="utf-8", short_empty_elements=False))
                        programmes += 1
                    elem.clear()
                elif tag == "channel":
                    elem.clear()
        out.write(b"</tv>\n")
    tmp.replace(path)

    gz_path = path.with_name(path.name + ".gz")
    gz_tmp = gz_path.with_name(gz_path.name + ".tmp")
    with path.open("rb") as src, gz_tmp.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as dst:
            while chunk := src.read(1024 * 1024):
                dst.write(chunk)
    gz_tmp.replace(gz_path)

    if not keep_plain:
        path.unlink()

    return {"channels": len(wanted), "programmes": programmes}


def verify(m3u8: Path, epg_gz: Path) -> None:
    ids = {cid for cid in (channel_id({"attrs": dict(ATTR_RE.findall(line)), "name": ""}) for line in m3u8.read_text(encoding="utf-8").splitlines() if line.startswith("#EXTINF")) if cid}
    channel_ids: set[str] = set()
    programmes = 0
    orphan = 0
    seen_programme = False
    with gzip.open(epg_gz, "rb") as fh:
        for _event, elem in ET.iterparse(fh, events=("end",)):
            tag = elem.tag.rsplit("}", 1)[-1]
            if tag == "channel":
                if seen_programme:
                    raise RuntimeError(f"{epg_gz.name}: channel after programme")
                channel_ids.add((elem.get("id") or "").strip())
                elem.clear()
            elif tag == "programme":
                seen_programme = True
                if (elem.get("channel") or "").strip() not in ids:
                    orphan += 1
                programmes += 1
                elem.clear()
    missing = ids - channel_ids
    if missing:
        raise RuntimeError(f"{m3u8.name}: {len(missing)} ids sin canal en {epg_gz.name}")
    if orphan:
        raise RuntimeError(f"{epg_gz.name}: {orphan} programas de canales que no estan en la lista")
    log(f"  verificado {m3u8.name}: {len(ids)} canales, {programmes} programas")


PLACEHOLDER_RE = re.compile(r"^@@([A-Z][A-Z0-9_]*)@@$")
REGEX_KEYS = ("include_name_regex", "exclude_name_regex", "keep_name_exceptions")
PRIVATE_PATTERNS_DEFAULT = "private/patterns.json"


def expand_placeholders(config: dict[str, Any]) -> dict[str, Any]:
    """Sustituye "@@CLAVE@@" por la lista correspondiente del fichero privado.

    Las palabras clave de filtrado no viven en lists.json (que es publico):
    estan en private/patterns.json, ignorado por git, o en el secreto
    PRIVATE_PATTERNS que el workflow escribe ahi antes de compilar.
    """
    lists = config.get("lists", [])
    usa = any(
        isinstance(item, str) and PLACEHOLDER_RE.match(item)
        for spec in lists
        for key in REGEX_KEYS
        for item in spec.get(key, [])
    )
    if not usa:
        return config

    path = Path(os.environ.get("PRIVATE_PATTERNS", PRIVATE_PATTERNS_DEFAULT))
    if not path.exists():
        raise SystemExit(
            f"ERROR: lists.json usa patrones privados pero no existe {path}. "
            "Crea el fichero o define la variable PRIVATE_PATTERNS."
        )
    datos = json.loads(path.read_text(encoding="utf-8"))

    for spec in lists:
        for key in REGEX_KEYS:
            if key not in spec:
                continue
            expandido: list[Any] = []
            for item in spec[key]:
                m = PLACEHOLDER_RE.match(item) if isinstance(item, str) else None
                if not m:
                    expandido.append(item)
                    continue
                clave = m.group(1)
                if clave not in datos:
                    raise SystemExit(
                        f"ERROR: falta la clave '{clave}' en {path} (lista {spec.get('name')})"
                    )
                expandido.extend(datos[clave])
            spec[key] = expandido
    return config


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="scripts/lists.json")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    config = expand_placeholders(json.loads(Path(args.config).read_text(encoding="utf-8")))
    public_base = config.get("public_base", "https://raw.githubusercontent.com/robert-flo/yoru/personal").rstrip("/")
    lists = config.get("lists", [])
    if not lists:
        log("lists.json sin listas: nada que generar")
        return 0

    out_dir = Path(args.out_dir).resolve()
    cache: dict[str, list[dict[str, Any]]] = {}
    gate_cache: dict[str, set[str]] = {}
    failed = 0

    for spec in lists:
        name = spec.get("name", "")
        base = spec.get("base", "curated")
        if name in RESERVED or not NAME_RE.match(name):
            log(f"ERROR: nombre de lista invalido o reservado: {name!r}")
            failed += 1
            continue
        if base not in BASE_LISTS:
            log(f"ERROR: base desconocida en {name}: {base!r} (usa {sorted(BASE_LISTS)})")
            failed += 1
            continue
        if args.only and name not in args.only:
            continue

        m3u_name, epg_name = BASE_LISTS[base]
        base_m3u = out_dir / m3u_name
        base_epg = out_dir / epg_name
        if not base_m3u.exists() or not base_epg.exists():
            log(f"ERROR: falta {base_m3u.name} o {base_epg.name} para {name}")
            failed += 1
            continue

        if base not in cache:
            cache[base] = read_playlist(base_m3u)

        def allowed_ids(list_name: str) -> set[str]:
            if list_name in gate_cache:
                return gate_cache[list_name]
            target = next((s for s in lists if s.get("name") == list_name), None)
            if target is None:
                log(f"  aviso: only_if_in apunta a una lista inexistente: {list_name}")
                gate_cache[list_name] = set()
                return set()
            target_base = target.get("base", "curated")
            if target_base not in cache:
                cache[target_base] = read_playlist(out_dir / BASE_LISTS[target_base][0])
            selected, _ = filter_entries(cache[target_base], target)
            gate_cache[list_name] = {channel_id(e).lower() for e in selected}
            return gate_cache[list_name]
        kept, stats = filter_entries(cache[base], spec)
        log(
            f"{name} (base {base}): {stats['kept']}/{stats['base']} canales "
            f"[incl:{stats['dropped_include']} banner:{stats['dropped_banner']} grupo:{stats['dropped_group']} "
            f"pais:{stats['dropped_country']} nombre:{stats['dropped_name']} limite:{stats['dropped_limit']}]"
        )
        if args.dry_run:
            for entry in kept[:10]:
                log(f"    ej: {entry['name']} | {entry['attrs'].get('group-title','')} | {country(entry) or '??'}")
            continue
        if not kept and not spec.get("allow_empty"):
            log(f"ERROR: {name} quedaria vacia; revisa los filtros")
            failed += 1
            continue
        if not kept:
            log(f"  {name}: lista vacia por ahora (allow_empty)")

        gate = spec.get("only_if_in")
        if gate:
            allowed = allowed_ids(gate)
            before = len(kept)
            kept = [e for e in kept if channel_id(e).lower() in allowed]
            if before != len(kept):
                log(f"  solo-si-en {gate}: {before - len(kept)} descartados (no estan en esa lista)")

        epg_url = f"{public_base}/{name}_epg.xml.gz"
        m3u_path = out_dir / f"{name}.m3u8"
        epg_path = out_dir / f"{name}_epg.xml"
        write_playlist(m3u_path, kept, epg_url, str(spec.get("group_title", "")))
        info = write_epg(epg_path, kept, base_epg, bool(spec.get("keep_plain_xml", False)))
        log(f"  -> {m3u_path.name} ({len(kept)} canales), {name}_epg.xml.gz ({info['channels']} canales, {info['programmes']} programas)")
        if args.verify:
            verify(m3u_path, out_dir / f"{name}_epg.xml.gz")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
