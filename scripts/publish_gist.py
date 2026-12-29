#!/usr/bin/env python3
"""Publica una lista derivada en un gist secreto de GitHub.

Uso:
  publish_gist.py --create --as my_extra my_extra.m3u8 my_extra_epg.xml.gz
  publish_gist.py --gist-id <id> --as my_extra my_extra.m3u8 my_extra_epg.xml.gz

El gist es "secreto": no aparece en el perfil ni en buscadores, pero cualquiera
con el enlace lo lee sin token. El .m3u8 se publica con su cabecera tvg-url
reescrita para apuntar al EPG del propio gist, y el EPG se sube descomprimido
(el API de gists solo acepta texto).
"""

import argparse
import gzip
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"
DESCRIPTION = "yoru - lista derivada (no listada)"


def api(method: str, path: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "yoru-gist-publisher",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def build_files(m3u_path: Path, epg_path: Path, raw_base: str, as_name: str = "") -> dict:
    stem = as_name or m3u_path.stem
    epg_name = f"{stem}_epg.xml"
    epg_url = f"{raw_base}/{epg_name}"
    lines = m3u_path.read_text(encoding="utf-8").splitlines()
    if lines:
        lines[0] = re.sub(
            r'(x-tvg-url|url-tvg|tvg-url)="[^"]*"',
            lambda m: f'{m.group(1)}="{epg_url}"',
            lines[0],
        )
    epg_text = gzip.decompress(epg_path.read_bytes()).decode("utf-8")
    return {
        f"{stem}.m3u8": {"content": "\n".join(lines) + "\n"},
        epg_name: {"content": epg_text},
    }


def raw_base_for(owner: str, gist_id: str) -> str:
    return f"https://gist.githubusercontent.com/{owner}/{gist_id}/raw"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--create", action="store_true")
    ap.add_argument("--gist-id", default="")
    ap.add_argument("--token-env", default="GIST_TOKEN")
    ap.add_argument("--as", dest="as_name", default="", help="nombre base en el gist (sin extension)")
    ap.add_argument("--remove", action="append", default=[], help="fichero del gist a borrar")
    ap.add_argument("files", nargs=2, help="playlist.m3u8 y epg.xml.gz")
    args = ap.parse_args()

    token = os.environ.get(args.token_env) or os.environ.get("GITHUB_TOKEN", "")
    if not token:
        print(f"ERROR: falta el token (variable {args.token_env} o GITHUB_TOKEN)", file=sys.stderr)
        return 2

    m3u_path, epg_path = (Path(p) for p in args.files)
    for path in (m3u_path, epg_path):
        if not path.exists():
            print(f"ERROR: no existe {path}", file=sys.stderr)
            return 2

    if args.create:
        created = api("POST", "/gists", token, {
            "description": DESCRIPTION,
            "public": False,
            "files": {f"{args.as_name or m3u_path.stem}.m3u8": {"content": "#EXTM3U\n"}},
        })
        gist_id = created["id"]
        owner = created["owner"]["login"]
        print(f"gist creado: {gist_id}")
    else:
        gist_id = args.gist_id
        if not gist_id:
            print("ERROR: hace falta --create o --gist-id", file=sys.stderr)
            return 2
        info = api("GET", f"/gists/{gist_id}", token)
        owner = info["owner"]["login"]

    raw_base = raw_base_for(owner, gist_id)
    files = build_files(m3u_path, epg_path, raw_base, args.as_name)
    for old in args.remove:
        if old not in files:
            files[old] = None
    updated = api("PATCH", f"/gists/{gist_id}", token, {"description": DESCRIPTION, "files": files})

    print(f"gist id: {gist_id}")
    for name in sorted(updated.get("files", {})):
        print(f"  {raw_base}/{name}")
    for old in args.remove:
        print(f"  borrado: {old}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")[:300]
        print(f"ERROR HTTP {exc.code}: {body}", file=sys.stderr)
        raise SystemExit(1)
