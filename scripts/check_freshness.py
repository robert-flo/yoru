#!/usr/bin/env python3
"""Comprueba que las listas y el gist se han regenerado en las ultimas horas.

Se mira el EPG de my_general y no su .m3u8 porque la lista de canales apenas
cambia: su ultimo commit podria ser de hace dias aunque todo funcione.

Salida 0 si todo esta fresco, 1 si algo se ha quedado atras (para que el
workflow salga en rojo y GitHub avise por correo).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"


def get(path: str, token: str) -> dict:
    req = urllib.request.Request(
        API + path,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "yoru-freshness",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def raw(url: str) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "yoru-freshness"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        print(f"AVISO: no se pudo leer {url} (HTTP {exc.code})")
        return None


def hace(cuando: str, ahora: dt.datetime) -> float:
    t = dt.datetime.fromisoformat(cuando.replace("Z", "+00:00"))
    return (ahora - t).total_seconds() / 3600


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="robert-flo/yoru")
    ap.add_argument("--branch", default="personal")
    ap.add_argument("--gist-id", default=os.environ.get("GIST_ID", ""))
    ap.add_argument("--max-age-hours", type=float, default=28.0)
    ap.add_argument("--upstream-repo", default="linuxmobile/yoru")
    ap.add_argument("--upstream-branch", default="main")
    args = ap.parse_args()

    repo_token = os.environ.get("GITHUB_TOKEN", "")
    gist_token = os.environ.get("GIST_TOKEN", "") or repo_token
    if not repo_token:
        print("ERROR: falta GITHUB_TOKEN", file=sys.stderr)
        return 2

    ahora = dt.datetime.now(dt.UTC)
    fallos: list[str] = []

    def comprobar(nombre: str, horas: float, detalle: str = "") -> None:
        ok = horas <= args.max_age_hours
        marca = "OK  " if ok else "FALLO"
        print(f"[{marca}] {nombre}: hace {horas:.1f} h (limite {args.max_age_hours:.0f} h) {detalle}")
        if not ok:
            fallos.append(nombre)

    # 1. Ultima ejecucion correcta del workflow que regenera todo
    runs = get(
        f"/repos/{args.repo}/actions/workflows/refresh-epg.yml/runs"
        f"?branch={args.branch}&status=success&per_page=1",
        repo_token,
    )
    if runs.get("workflow_runs"):
        run = runs["workflow_runs"][0]
        comprobar("workflow Refresh EPG", hace(run["created_at"], ahora), f"(run {run['id']})")
    else:
        print("[FALLO] workflow Refresh EPG: sin ejecuciones correctas")
        fallos.append("workflow Refresh EPG")

    # 2. Fichero de lista en el repo (fecha del ultimo commit que lo toco)
    commits = get(
        f"/repos/{args.repo}/commits?path=my_general_epg.xml.gz&sha={args.branch}&per_page=1",
        repo_token,
    )
    if commits:
        fecha = commits[0]["commit"]["committer"]["date"]
        comprobar("EPG de my_general en el repo", hace(fecha, ahora), f"({commits[0]['sha'][:7]})")
    else:
        print("[FALLO] EPG de my_general: sin commits")
        fallos.append("EPG de my_general")

    # 3. Gist con la lista privada
    if not args.gist_id:
        print("[FALLO] gist: falta GIST_ID")
        fallos.append("gist")
    else:
        try:
            gist = get(f"/gists/{args.gist_id}", gist_token)
            ficheros = sorted(gist.get("files", {}))
            comprobar("gist", hace(gist["updated_at"], ahora), f"({', '.join(ficheros)})")
        except urllib.error.HTTPError as exc:
            print(f"[FALLO] gist: HTTP {exc.code}")
            fallos.append("gist")

    # 4. La lista base no se ha quedado atras respecto a upstream
    up_url = f"https://raw.githubusercontent.com/{args.upstream_repo}/{args.upstream_branch}/curated.m3u8"
    our_url = f"https://raw.githubusercontent.com/{args.repo}/{args.branch}/curated.m3u8"
    nuestra, suya = raw(our_url), raw(up_url)
    if nuestra is None or suya is None:
        print("[AVISO] no se pudo comparar la base con upstream")
    elif nuestra == suya:
        print("[OK  ] base: identica a upstream")
    else:
        commits = get(
            f"/repos/{args.upstream_repo}/commits?path=curated.m3u8&per_page=1", repo_token
        )
        horas = hace(commits[0]["commit"]["committer"]["date"], ahora) if commits else 999.0
        if horas <= 24:
            print(f"[OK  ] base: upstream cambio hace {horas:.1f} h; el espejo la traera en la proxima pasada")
        else:
            print(f"[FALLO] base: difiere de upstream y este no la toca desde hace {horas:.0f} h")
            fallos.append("base desincronizada")

    print()
    if fallos:
        print(f"RESULTADO: {len(fallos)} comprobacion(es) atrasada(s): {', '.join(fallos)}")
        return 1
    print("RESULTADO: todo al dia")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
