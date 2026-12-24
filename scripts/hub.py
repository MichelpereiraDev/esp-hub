#!/usr/bin/env python3
"""Gerador do catálogo de projetos para ESP32.

Uso:
  python3 scripts/hub.py validate                       # confere todos os projects/*/project.json
  python3 scripts/hub.py plan                           # imprime a matriz de compilação (JSON) para o GitHub Actions
  python3 scripts/hub.py build --firmware-dir fw --out dist [--allow-missing]
                                                        # monta o site estático em dist/

Só usa a biblioteca padrão do Python 3.
"""
import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
SITE = ROOT / "site"

EWT_VERSION = "10.5.2"  # versão fixa do ESP Web Tools (unpkg)

# Placas conhecidas: id -> (FQBN base, chipFamily do ESP Web Tools, variantes padrão).
# Para suportar outro chip, acrescente uma linha aqui (e teste em hardware).
BOARDS = {
    "esp32s3": (
        "esp32:esp32:esp32s3",
        "ESP32-S3",
        [
            # Serial pela USB nativa do S3
            {"id": "cdc", "serialType": "cdc", "options": "CDCOnBoot=cdc", "label": "USB nativa"},
            # Serial pela ponte USB-UART (CH340/CP210x); serve também de reserva
            {"id": "uart", "serialType": "uart", "options": "", "label": "ponte UART", "fallback": True},
        ],
    ),
}

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
FWV_RE = re.compile(r'#define\s+FW_VERSION\s+"([^"]+)"')
esc = html.escape


class ProjectError(Exception):
    pass


def load_site():
    return json.loads((ROOT / "site.json").read_text(encoding="utf-8"))


def load_project(pdir: Path):
    cfg_path = pdir / "project.json"
    if not cfg_path.exists():
        raise ProjectError("falta project.json")
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ProjectError(f"project.json inválido: {e}")

    errs = []
    pid = cfg.get("id")
    if pid != pdir.name:
        errs.append(f'"id" ({pid!r}) deve ser igual ao nome da pasta ({pdir.name!r})')
    if not isinstance(pid, str) or not ID_RE.match(pid):
        errs.append('"id" deve usar só letras minúsculas, números e hífen')
    for k in ("name", "tagline"):
        if not isinstance(cfg.get(k), str) or not cfg[k].strip():
            errs.append(f'"{k}" é obrigatório')
    desc = cfg.get("description", [])
    if not isinstance(desc, list) or not all(isinstance(x, str) for x in desc):
        errs.append('"description" deve ser uma lista de parágrafos (texto)')

    board = cfg.get("board", "esp32s3")
    if board not in BOARDS:
        errs.append(f'"board" desconhecida: {board!r} (use: {", ".join(BOARDS)})')
    fqbn_base, chip, default_variants = BOARDS.get(board, ("", "", []))

    sketch = cfg.get("sketch")
    sketch_dir = (pdir / sketch) if isinstance(sketch, str) else None
    ino = None
    if sketch_dir is None:
        errs.append('"sketch" é obrigatório (pasta do sketch dentro do projeto)')
    elif not sketch_dir.is_dir():
        errs.append(f'pasta do sketch não existe: {sketch}')
    else:
        ino = sketch_dir / (sketch_dir.name + ".ino")
        if not ino.exists():
            errs.append(f"o sketch precisa ter {sketch_dir.name}/{sketch_dir.name}.ino")
            ino = None

    version = cfg.get("version")
    if not version and ino is not None:
        m = FWV_RE.search(ino.read_text(encoding="utf-8", errors="replace"))
        version = m.group(1) if m else None
    if not version:
        errs.append('sem versão: informe "version" ou use #define FW_VERSION "x.y.z" no sketch')

    variants = cfg.get("variants") or default_variants
    seen = set()
    for v in variants:
        vid = v.get("id", "")
        if not ID_RE.match(vid) or vid in seen:
            errs.append(f'variante com id inválido ou repetido: {vid!r}')
        seen.add(vid)

    libs = cfg.get("libraries", [])
    if not isinstance(libs, list) or not all(isinstance(x, str) and x.strip() for x in libs):
        errs.append('"libraries" deve ser uma lista de nomes do Gerenciador de Bibliotecas')
    for link in cfg.get("links", []):
        if not (isinstance(link, dict) and str(link.get("url", "")).startswith(("https://", "http://")) and link.get("label")):
            errs.append('cada item de "links" precisa de "label" e "url" (http/https)')
    for d in cfg.get("downloads", []):
        if not (isinstance(d, dict) and d.get("label")):
            errs.append('cada item de "downloads" precisa de "label"')
        elif d.get("url"):
            if not str(d["url"]).startswith(("https://", "http://")):
                errs.append(f'download "{d["label"]}": "url" deve começar com http(s)://')
        elif d.get("file"):
            if not (pdir / d["file"]).is_file():
                errs.append(f'download "{d["label"]}": arquivo não existe: {d["file"]}')
        else:
            errs.append(f'download "{d["label"]}": informe "url" ou "file"')
    if errs:
        raise ProjectError("; ".join(errs))

    opts = cfg.get("options", "")
    cfg.update(
        {
            "_dir": pdir,
            "_version": version,
            "_chip": chip,
            "_variants": variants,
            "_fqbn_base": fqbn_base,
            "_sketch_rel": (pdir / sketch).relative_to(ROOT).as_posix(),
            "_options": opts,
        }
    )
    return cfg


def load_all(strict=True):
    projects, problems = [], []
    if not PROJECTS.is_dir():
        problems.append("pasta projects/ não existe")
        return projects, problems
    for pdir in sorted(p for p in PROJECTS.iterdir() if p.is_dir() and not p.name.startswith(".")):
        try:
            projects.append(load_project(pdir))
        except ProjectError as e:
            problems.append(f"projects/{pdir.name}: {e}")
    if not projects and not problems:
        problems.append("nenhum projeto em projects/")
    return projects, problems


def fqbn_for(cfg, variant):
    parts = [p for p in (cfg["_options"], variant.get("options", "")) if p]
    return cfg["_fqbn_base"] + (":" + ",".join(parts) if parts else "")


# ---------------------------------------------------------------- comandos
def cmd_validate(_):
    projects, problems = load_all()
    for p in problems:
        print("ERRO", p, file=sys.stderr)
    if problems:
        return 1
    for p in projects:
        print(f"ok  {p['id']}  v{p['_version']}  ({len(p['_variants'])} variante(s))")
    return 0


def cmd_plan(_):
    projects, problems = load_all()
    if problems:
        for p in problems:
            print("ERRO", p, file=sys.stderr)
        return 1
    include = []
    for cfg in projects:
        sketch_rel = cfg["_sketch_rel"]
        for v in cfg["_variants"]:
            include.append(
                {
                    "project": cfg["id"],
                    "variant": v["id"],
                    "fqbn": fqbn_for(cfg, v),
                    "sketch": sketch_rel,
                    "libs": "\n".join(cfg.get("libraries", [])),
                    "artifact": f"fw-{cfg['id']}-{v['id']}",
                }
            )
    print(json.dumps({"include": include}, separators=(",", ":")))
    return 0


def ul(items):
    return "<ul>" + "".join(f"<li>{esc(i)}</li>" for i in items) + "</ul>"


def page(title, depth, body, site, extra_head="", description=""):
    up = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description or site['tagline'])}">
<link rel="stylesheet" href="{up}assets/style.css">
{extra_head}</head>
<body>
<header class="top"><div class="wrap"><a class="brand" href="{up}index.html">{esc(site['title'])}</a>
<a class="gh" href="{esc(site['repo'])}">GitHub</a></div></header>
<main class="wrap">
{body}
</main>
<footer class="wrap foot">{esc(site['title'])} · Gravação feita com
<a href="https://esphome.github.io/esp-web-tools/">ESP Web Tools</a> pelo navegador, via Web Serial.</footer>
</body>
</html>
"""


def render_index(projects, site):
    cards, tags = [], set()
    for p in projects:
        ptags = p.get("tags", [])
        tags.update(ptags)
        text = " ".join([p["name"], p["tagline"], *ptags, p["_chip"]]).lower()
        chips = "".join(f'<span class="tag">{esc(t)}</span>' for t in ptags)
        cards.append(
            f'<a class="pcard" href="p/{esc(p["id"])}/index.html" data-tags="{esc("|".join(ptags))}" data-text="{esc(text)}">'
            f'<div class="ico">{esc(p.get("icon", "📟"))}</div>'
            f'<h2>{esc(p["name"])}</h2><p>{esc(p["tagline"])}</p>'
            f'<div class="meta"><span class="badge">{esc(p["_chip"])}</span><span class="badge">v{esc(p["_version"])}</span>{chips}</div></a>'
        )
    tagbar = "".join(f'<button class="chip" data-tag="{esc(t)}">{esc(t)}</button>' for t in sorted(tags))
    body = f"""<section class="hero"><h1>{esc(site['title'])}</h1><p class="lead">{esc(site['tagline'])}</p>
<div class="tools"><input id="q" type="search" placeholder="Buscar projeto..." aria-label="Buscar projeto">
<div class="chips">{tagbar}</div></div></section>
<section class="grid">{''.join(cards)}</section>
<p id="none" class="empty" style="display:none">Nenhum projeto encontrado.</p>
<section class="how"><h2>Como funciona</h2><ol>
<li>Escolha um projeto e abra a página dele no <b>Chrome</b> ou <b>Edge</b>, no computador.</li>
<li>Conecte o ESP32 por um cabo USB de dados e clique em <b>Instalar</b>.</li>
<li>O firmware é gravado direto do navegador. Não precisa instalar nada.</li></ol></section>
<script src="assets/app.js"></script>"""
    return page(site["title"], 0, body, site)


def render_project(cfg, site):
    pid = cfg["id"]
    desc = "".join(f"<p>{esc(x)}</p>" for x in cfg.get("description", []))
    chips = "".join(f'<span class="tag">{esc(t)}</span>' for t in cfg.get("tags", []))
    sections = ""
    if cfg.get("requirements"):
        sections += f'<section class="card"><h2>O que você precisa</h2>{ul(cfg["requirements"])}</section>'
    for sec in cfg.get("sections", []):
        sections += f'<section class="card"><h2>{esc(sec["title"])}</h2>{ul(sec["items"])}</section>'

    steps = [
        "Conecte o ESP32 ao computador com um cabo USB <b>de dados</b>.",
        "Clique em <b>Instalar</b>, escolha a porta do ESP32 na janela do navegador e confirme (a janela é em inglês).",
        "Espere a gravação terminar.",
    ]
    if cfg.get("wifi"):
        steps.append("Quando terminar, a janela oferece <b>Connect to Wi-Fi</b>: escolha a rede (2,4 GHz) e digite a senha. Ela é enviada só pelo cabo e fica salva no ESP32.")
        steps.append("<b>Visit Device</b> abre a página do dispositivo.")
    steps += [esc(x) for x in cfg.get("after_install", [])]
    steps_html = "<ol>" + "".join(f"<li>{s}</li>" for s in steps) + "</ol>"

    links = ""
    if cfg.get("links"):
        links = '<p class="links">' + " · ".join(
            f'<a href="{esc(l["url"])}">{esc(l["label"])}</a>' for l in cfg["links"]
        ) + "</p>"

    wifi_trouble = ""
    if cfg.get("wifi"):
        wifi_trouble = (
            "<details><summary>Gravou, mas não pediu o Wi-Fi</summary><ul>"
            "<li>Clique em Instalar de novo e escolha <b>Connect to Wi-Fi</b> (ou reconecte o cabo).</li>"
            "<li>O ESP32 só conecta em redes de <b>2,4 GHz</b>.</li></ul></details>"
            "<details><summary>Quero trocar de rede Wi-Fi</summary><p>Clique em Instalar e escolha <b>Connect to Wi-Fi</b> ou <b>Change Wi-Fi</b>, sem regravar. Para apagar tudo, marque <b>Erase device</b> antes de instalar.</p></details>"
        )
    body = f"""<p class="back"><a href="../../index.html">← Todos os projetos</a></p>
<section class="phead"><div class="ico big">{esc(cfg.get('icon', '📟'))}</div>
<div><h1>{esc(cfg['name'])}</h1><div class="meta"><span class="badge">{esc(cfg['_chip'])}</span><span class="badge">v{esc(cfg['_version'])}</span>{chips}</div></div></section>
<p class="lead">{esc(cfg['tagline'])}</p>
{desc}
<section class="card install">
<esp-web-install-button manifest="manifest.json">
<button slot="activate" class="big">🔌 Instalar no {esc(cfg['_chip'])}</button>
<span slot="unsupported" class="note">Este navegador não consegue gravar pela USB. Abra no <b>Chrome</b> ou <b>Edge</b>, no computador (não funciona em celular, Firefox ou Safari).</span>
<span slot="not-allowed" class="note">A página precisa ser aberta por <b>https://</b> (ou <b>http://localhost</b>) para acessar a porta USB.</span>
</esp-web-install-button>
<div class="ver">Versão {esc(cfg['_version'])}</div></section>
{render_downloads(cfg)}
{sections}
<section class="card"><h2>Passo a passo</h2>{steps_html}{links}</section>
<section class="card"><h2>Problemas comuns</h2>
<details><summary>A porta do ESP32 não aparece na lista</summary><ul>
<li>Troque o cabo: muitos cabos só carregam e não passam dados.</li>
<li>Placas com duas entradas USB: use qualquer uma. A página escolhe o firmware certo para cada porta.</li>
<li>Segure o botão <b>BOOT</b>, aperte e solte <b>RST</b> (ou conecte o cabo com BOOT apertado) e tente de novo.</li>
<li><b>Windows</b>: se a placa usa CH340 ou CP210x, instale o driver do fabricante.</li>
<li><b>Linux</b>: <code>sudo usermod -aG dialout $USER</code> e faça logout/login.</li></ul></details>
{wifi_trouble}</section>"""
    head = f'<script type="module" src="https://unpkg.com/esp-web-tools@{EWT_VERSION}/dist/web/install-button.js?module"></script>\n'
    return page(f"{cfg['name']} · {site['title']}", 2, body, site, head, cfg["tagline"])


def render_downloads(cfg):
    items = cfg.get("downloads", [])
    if not items:
        return ""
    icons = {"android": "🤖", "linux": "🐧", "windows": "🪟", "macos": "🍎", "ios": "📱"}
    rows = []
    for d in items:
        local = not d.get("url")
        href = d["url"] if not local else "downloads/" + Path(d["file"]).name
        note = f'<span class="dnote">{esc(d["note"])}</span>' if d.get("note") else ""
        rows.append(
            f'<a class="dl" href="{esc(href)}"{" download" if local else ""}>'
            f'<span class="dico">{icons.get(d.get("platform", ""), "📦")}</span>'
            f'<span><b>{esc(d["label"])}</b>{note}</span></a>'
        )
    title = cfg.get("downloads_title", "Baixar o app")
    return f'<section class="card"><h2>{esc(title)}</h2><div class="dls">{"".join(rows)}</div></section>'


def make_manifest(cfg):
    chip = cfg["_chip"]
    pid = cfg["id"]
    builds, fallback = [], None
    for v in cfg["_variants"]:
        path = f"firmware/{pid}-{v['id']}.bin"
        b = {"chipFamily": chip, "parts": [{"path": path, "offset": 0}]}
        if v.get("serialType"):
            b["serialType"] = v["serialType"]
        builds.append(b)
        if v.get("fallback"):
            fallback = path
    if fallback and any(v.get("serialType") for v in cfg["_variants"]):
        builds.append({"chipFamily": chip, "parts": [{"path": fallback, "offset": 0}]})
    return {"name": cfg["name"], "version": cfg["_version"], "new_install_prompt_erase": True, "builds": builds}


def cmd_build(args):
    projects, problems = load_all()
    if problems:
        for p in problems:
            print("ERRO", p, file=sys.stderr)
        return 1
    site = load_site()
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    for f in (SITE / "style.css", SITE / "app.js"):
        shutil.copy(f, out / "assets" / f.name)
    (out / ".nojekyll").write_text("")

    fwdir = Path(args.firmware_dir)
    catalog = []
    for cfg in projects:
        pid = cfg["id"]
        pout = out / "p" / pid
        (pout / "firmware").mkdir(parents=True)
        for v in cfg["_variants"]:
            name = f"{pid}-{v['id']}.bin"
            src = fwdir / name
            if src.exists():
                shutil.copy(src, pout / "firmware" / name)
            elif args.allow_missing:
                (pout / "firmware" / name).write_bytes(b"\0" * 1024)
                print(f"AVISO: {name} ausente, usando arquivo vazio de teste", file=sys.stderr)
            else:
                print(f"ERRO: falta o binário {src}", file=sys.stderr)
                return 1
        for d in cfg.get("downloads", []):
            if not d.get("url"):
                (pout / "downloads").mkdir(exist_ok=True)
                shutil.copy(cfg["_dir"] / d["file"], pout / "downloads" / Path(d["file"]).name)
        (pout / "manifest.json").write_text(json.dumps(make_manifest(cfg), indent=2, ensure_ascii=False), encoding="utf-8")
        (pout / "index.html").write_text(render_project(cfg, site), encoding="utf-8")
        catalog.append(
            {
                "id": pid, "name": cfg["name"], "tagline": cfg["tagline"], "chip": cfg["_chip"],
                "version": cfg["_version"], "tags": cfg.get("tags", []), "page": f"p/{pid}/index.html",
                "manifest": f"p/{pid}/manifest.json",
            }
        )
    (out / "index.html").write_text(render_index(projects, site), encoding="utf-8")
    (out / "catalog.json").write_text(json.dumps({"projects": catalog}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"site gerado em {out} ({len(projects)} projeto(s))")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate").set_defaults(fn=cmd_validate)
    sub.add_parser("plan").set_defaults(fn=cmd_plan)
    b = sub.add_parser("build")
    b.add_argument("--firmware-dir", default="firmware")
    b.add_argument("--out", default="dist")
    b.add_argument("--allow-missing", action="store_true", help="usa binários vazios (só para testar o visual)")
    b.set_defaults(fn=cmd_build)
    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == "__main__":
    main()
