#!/usr/bin/env python3
"""Informe de cobertura del EPG de las listas derivadas.

Uso:
    python3 scripts/epg_coverage.py                 # todas las my_*.m3u8 del directorio
    python3 scripts/epg_coverage.py my_deportes.m3u8 --detalle
"""

from __future__ import annotations

import argparse
import datetime
import gzip
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
THIN = 5


def read_channels(m3u8: Path) -> list[tuple[str, str]]:
    out = []
    for line in m3u8.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("#EXTINF"):
            attrs = dict(ATTR_RE.findall(line))
            out.append(((attrs.get("tvg-id") or "").strip(), line.split(",", 1)[-1].strip()))
    return out


def read_epg(epg_gz: Path, wanted: set[str]) -> tuple[Counter, set[str], dict[str, datetime.datetime]]:
    total: Counter = Counter()
    onair: set[str] = set()
    last: dict[str, datetime.datetime] = {}
    now = datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
    with gzip.open(epg_gz, "rb") as fh:
        for _event, elem in ET.iterparse(fh, events=("end",)):
            if elem.tag.rsplit("}", 1)[-1] != "programme":
                continue
            cid = (elem.get("channel") or "").strip()
            if cid in wanted:
                total[cid] += 1
                try:
                    start = datetime.datetime.strptime(elem.get("start", "")[:14], "%Y%m%d%H%M%S")
                    stop = datetime.datetime.strptime(elem.get("stop", "")[:14], "%Y%m%d%H%M%S")
                except ValueError:
                    elem.clear()
                    continue
                if start <= now < stop:
                    onair.add(cid)
                if stop > last.get(cid, datetime.datetime.min):
                    last[cid] = stop
            elem.clear()
    return total, onair, last


def report(m3u8: Path, detail: bool) -> int:
    epg_gz = m3u8.with_name(m3u8.stem + "_epg.xml.gz")
    if not epg_gz.exists():
        print(f"{m3u8.name}: falta {epg_gz.name}")
        return 1
    channels = read_channels(m3u8)
    wanted = {cid for cid, _ in channels if cid}
    total, onair, last = read_epg(epg_gz, wanted)

    empty = [(c, n) for c, n in channels if total[c] == 0]
    thin = [(c, n, total[c]) for c, n in channels if 0 < total[c] < THIN]
    stale = sorted(((last[c], c, n) for c, n in channels if total[c] and c not in onair))
    live = len(channels) - len(empty) - len(stale)

    print(f"{m3u8.name}: {len(channels)} canales")
    print(f"  con programa en curso: {live} ({live * 100 // max(len(channels), 1)}%)")
    print(f"  sin EPG: {len(empty)} | EPG muy fino (<{THIN} programas): {len(thin)} | caducado: {len(stale)}")
    if detail:
        for title, rows in (("SIN EPG", [(c, n) for c, n in empty]), ("MUY FINO", thin)):
            if rows:
                print(f"  {title}:")
                for row in rows:
                    print(f"    {row[0][:28]:28} {row[1]}")
        if stale:
            print("  CADUCADO:")
            for when, cid, name in stale:
                print(f"    hasta {when:%d/%m %H:%M} | {cid[:24]:24} {name}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("lists", nargs="*", type=Path)
    ap.add_argument("--detalle", action="store_true", help="lista los canales afectados")
    args = ap.parse_args()
    targets = args.lists or sorted(Path().glob("my_*.m3u8"))
    if not targets:
        print("no hay listas my_*.m3u8")
        return 1
    failed = 0
    for m3u8 in targets:
        failed |= report(m3u8, args.detalle)
        print()
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
