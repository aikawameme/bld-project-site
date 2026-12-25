#!/usr/bin/env python3
"""data/ のチーム・キャラクター設定、scripts/ の台本、content/ の文章、template.html から index.html を生成する。

使い方:
    python3 build.py          # index.html を再生成
    python3 build.py --check  # 検証だけ行い、ファイルは書き換えない

Python 3.11 以降（標準ライブラリのみ）で動きます。
"""

import argparse
import html
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEAMS_PATH = ROOT / "data" / "teams.toml"
CHARACTERS_DIR = ROOT / "data" / "characters"
SCRIPTS_DIR = ROOT / "scripts"
GUIDELINES_PATH = ROOT / "content" / "fan-guidelines.md"
TEMPLATE_PATH = ROOT / "template.html"
OUTPUT_PATH = ROOT / "index.html"

TEAM_REQUIRED = ["id", "name", "en", "code", "label_ja", "color", "image"]
CHAR_REQUIRED = ["team", "name", "name_ja", "fields"]


def esc(value):
    return html.escape(str(value), quote=True)


def load_data():
    """data/teams.toml と data/characters/*.toml（1人1ファイル）を読み込む。"""
    if not TEAMS_PATH.is_file():
        raise ValueError("data/teams.toml がありません")
    with TEAMS_PATH.open("rb") as f:
        teams = tomllib.load(f).get("teams")
    if not isinstance(teams, list) or not teams:
        raise ValueError("data/teams.toml に [[teams]] がありません")

    if not CHARACTERS_DIR.is_dir():
        raise ValueError("data/characters/ ディレクトリがありません")
    chars = []
    for path in sorted(CHARACTERS_DIR.glob("*.toml")):
        if path.name.startswith("_"):
            continue
        with path.open("rb") as f:
            char = tomllib.load(f)
        char["_file"] = f"data/characters/{path.name}"
        chars.append(char)
    if not chars:
        raise ValueError("data/characters/ にキャラクターファイルがありません")

    team_ids = set()
    for team in teams:
        for key in TEAM_REQUIRED:
            if not str(team.get(key, "")).strip():
                raise ValueError(f"チーム {team.get('id', '?')} に {key} がありません")
        if team["id"] in team_ids:
            raise ValueError(f"チーム id が重複しています: {team['id']}")
        team_ids.add(team["id"])
        for key in TEAM_REQUIRED:
            team[key] = str(team[key])

    seen_names = set()
    for char in chars:
        src = char.pop("_file", "data/characters/")
        for key in CHAR_REQUIRED:
            if key not in char or (key != "fields" and not str(char[key]).strip()):
                raise ValueError(f"{src} に {key} がありません")
        if char["team"] not in team_ids:
            raise ValueError(
                f"{src} の team '{char['team']}' に対応するチームがありません"
                f"（data/teams.toml の id を確認してください）"
            )
        if not isinstance(char["fields"], dict):
            raise ValueError(f"{src} の [fields] はテーブルで書いてください")
        if char["name"] in seen_names:
            raise ValueError(f"キャラクター名が重複しています: {char['name']}（{src}）")
        seen_names.add(char["name"])
        # 数値で書かれた年齢なども表示できるよう文字列にそろえ、前後の空白を除く
        char["fields"] = {str(k): str(v).strip() for k, v in char["fields"].items()}
        char["name"] = str(char["name"]).strip()
        char["name_ja"] = str(char["name_ja"]).strip()

    return teams, chars


def initials(name):
    words = re.findall(r"[A-Za-z]+", name)
    return "".join(w[0] for w in words[:2]).upper()


def render_filters(teams, chars):
    parts = [
        '<button type="button" class="filter active" data-filter="all" role="tab" aria-selected="true">'
        f"ALL<span>全キャラクター</span><b>{len(chars)}名</b></button>"
    ]
    for team in teams:
        count = sum(1 for c in chars if c["team"] == team["id"])
        parts.append(
            f'<button type="button" class="filter" data-filter="{esc(team["id"])}" role="tab" aria-selected="false" '
            f'style="--tc:{esc(team["color"])}">{esc(team["code"])}'
            f"<span>{esc(team['label_ja'])}</span><b>{count}名</b></button>"
        )
    return "".join(parts)


def render_card(index, char, team):
    f = char["fields"]
    position = f.get("ポジション") or team["label_ja"]
    age = re.sub(r"[^0-9]", "", f.get("年齢", ""))
    height_num = re.sub(r"[^0-9.]", "", f.get("身長", ""))
    chips = "".join(
        f"<i>{esc(x)}</i>"
        for x in [
            f"{age}歳" if age else "",
            f"{height_num}cm" if height_num else "",
            f.get("職業", ""),
        ]
        if x
    )
    nickname = f.get("あだ名", "")
    search = " ".join(
        [
            char["name"],
            char["name_ja"],
            nickname,
            f.get("二つ名", ""),
            f.get("職業", ""),
            position,
            team["name"],
            team["code"],
        ]
    ).lower()
    jp = esc(char["name_ja"])
    if nickname:
        jp += f"<small>{esc(nickname)}</small>"
    motto = f.get("座右の銘", "")
    return f"""        <button class="card" type="button" data-open="{index}" data-search="{esc(search)}" data-age="{esc(age or 0)}" data-height="{esc(height_num or 0)}" data-name="{esc(char['name'])}" style="--tc:{esc(team['color'])}" aria-haspopup="dialog" aria-label="{esc(char['name_ja'])}のプロフィールを開く">
          <span class="card-art"><span class="card-no">No.{index + 1:02d}</span><span class="card-code">{esc(team['code'])}</span><span class="monogram" aria-hidden="true">{esc(initials(char['name']))}</span><span class="card-pos">{esc(position)}</span></span>
          <span class="card-main">
            <span class="card-title">{esc(f.get('二つ名', ''))}</span>
            <span class="card-jp">{jp}</span>
            <span class="card-name">{esc(char['name'])}</span>
            <span class="card-chips">{chips}</span>
            <span class="card-summary">{esc(f.get('概要', ''))}</span>
            <span class="card-motto">{esc('「' + motto + '」') if motto else ''}</span>
            <span class="card-more">PROFILE →</span>
          </span>
        </button>"""


def render_team_blocks(teams, chars):
    blocks = []
    for team in teams:
        members = [(i, c) for i, c in enumerate(chars) if c["team"] == team["id"]]
        cards = "\n".join(render_card(i, c, team) for i, c in members)
        roster = "".join(
            f"<span><b>{esc(c['fields'].get('二つ名', ''))}</b>{esc(c['name_ja'])}</span>"
            for _, c in members
        )
        blocks.append(
            f"""    <div class="team-block" data-team="{esc(team['id'])}" style="--tc:{esc(team['color'])}">
      <div class="team-head" data-code="{esc(team['code'])}">
        <div><p class="team-code">{esc(team['code'])} ／ {len(members)}名</p><h3>{esc(team['name'])}</h3><p class="team-en">{esc(team['en'])}</p></div>
        <p class="team-image">{esc(team['image'])}</p>
      </div>
      <p class="team-roster" aria-label="{esc(team['name'])}のメンバー">{roster}</p>
      <div class="grid">
{cards}</div>
    </div>"""
        )
    return "\n".join(blocks)


def speaker_colors(teams, chars):
    """話者名（英語名・日本語名・あだ名）からチームカラーを引ける辞書を作る。"""
    team_color = {t["id"]: t["color"] for t in teams}
    colors = {}
    for char in chars:
        color = team_color[char["team"]]
        names = [char["name"], char["name_ja"]]
        nickname = char["fields"].get("あだ名", "")
        if nickname:
            names.append(nickname)
            names.append(nickname.split("(")[0].strip())
            m = re.search(r"\(([^)]+)\)", nickname)
            if m:
                names.append(m.group(1).strip())
        for name in names:
            if name:
                colors[name] = color
    return colors


def parse_script(path):
    """台本テキストをメタ情報とブロックのリストに変換する。

    書式は scripts/README.md を参照。
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    meta = {}
    blocks = []
    in_meta = True
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if in_meta:
            if line == "---":
                in_meta = False
                continue
            if not line or line.startswith("//"):
                continue
            m = re.match(r"^([A-Za-z_]+)\s*:\s*(.*)$", line)
            if m:
                meta[m.group(1)] = m.group(2).strip()
                continue
            in_meta = False  # メタ情報なしで本文が始まった
        if not line or line.startswith("//"):
            continue
        if line == "---":
            blocks.append({"type": "break"})
            continue
        if line.startswith("#"):
            blocks.append({"type": "scene", "text": line.lstrip("#").strip()})
            continue
        m = re.match(r"^@([^:：]+)[:：]\s*(.*)$", line)
        if m:
            blocks.append(
                {"type": "direction", "label": m.group(1).strip(), "text": m.group(2).strip()}
            )
            continue
        if line.startswith("[") and line.endswith("]"):
            blocks.append({"type": "stage", "text": line[1:-1].strip()})
            continue
        m = re.match(r"^ナレーション[:：]\s*(.*)$", line)
        if m:
            blocks.append({"type": "narration", "text": m.group(1).strip()})
            continue
        m = re.match(r"^([^「（]+)(?:（([^）]*)）)?「(.*)」$", line)
        if m:
            blocks.append(
                {
                    "type": "dialogue",
                    "speaker": m.group(1).strip(),
                    "acting": (m.group(2) or "").strip(),
                    "text": m.group(3).strip(),
                }
            )
            continue
        # それ以外の行は、直前のブロックの続きとして扱う
        if blocks and blocks[-1]["type"] in ("dialogue", "narration", "stage"):
            blocks[-1]["text"] += "\n" + line.rstrip("」")
            continue
        blocks.append({"type": "narration", "text": line})

    if not meta.get("title"):
        meta["title"] = path.stem
    meta.setdefault("episode", "")
    meta.setdefault("summary", "")
    meta.setdefault("status", "公開")
    if not blocks:
        raise ValueError(f"{path.name}: 本文がありません")
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", path.stem).strip("-") or "episode"
    return {"slug": slug, "meta": meta, "blocks": blocks, "file": path.name}


def load_scripts():
    if not SCRIPTS_DIR.is_dir():
        return [], 0
    episodes, drafts = [], 0
    for path in sorted(SCRIPTS_DIR.glob("*.txt")):
        if path.name.startswith("_"):
            continue
        episode = parse_script(path)
        if episode["meta"]["status"] in ("下書き", "draft"):
            drafts += 1
            continue
        episodes.append(episode)
    return episodes, drafts


def render_script_block(block, colors):
    kind = block["type"]
    if kind == "scene":
        return f'<h4 class="script-scene">{esc(block["text"])}</h4>'
    if kind == "break":
        return '<hr class="script-break">'
    if kind == "direction":
        return (
            '<p class="script-direction"><span>'
            + esc(block["label"])
            + "</span>"
            + esc(block["text"])
            + "</p>"
        )
    if kind == "stage":
        return '<p class="script-stage">' + esc(block["text"]).replace("\n", "<br>") + "</p>"
    if kind == "narration":
        return (
            '<p class="script-narration">'
            + esc(block["text"]).replace("\n", "<br>")
            + "</p>"
        )
    # dialogue
    color = colors.get(block["speaker"], "#c9ced6")
    acting = (
        f'<small class="script-acting">（{esc(block["acting"])}）</small>'
        if block["acting"]
        else ""
    )
    return (
        f'<div class="script-line" style="--tc:{esc(color)}">'
        f'<p class="script-speaker">{esc(block["speaker"])}{acting}</p>'
        f'<p class="script-text">「{esc(block["text"]).replace(chr(10), "<br>")}」</p>'
        "</div>"
    )


def render_scripts(episodes, colors):
    if not episodes:
        return '<p class="script-empty">台本はまだ公開されていません。</p>'
    tabs, panels = [], []
    for i, ep in enumerate(episodes):
        meta = ep["meta"]
        active = " active" if i == 0 else ""
        badge = (
            f'<span class="script-badge">{esc(meta["status"])}</span>'
            if meta["status"] not in ("公開", "")
            else ""
        )
        tabs.append(
            f'<button type="button" class="script-tab{active}" data-script-tab="{esc(ep["slug"])}" '
            f'aria-selected="{"true" if i == 0 else "false"}">'
            f'<small>{esc(meta["episode"])}</small>{esc(meta["title"])}{badge}</button>'
        )
        body = "\n".join(render_script_block(b, colors) for b in ep["blocks"])
        summary = (
            f'<p class="script-summary">{esc(meta["summary"])}</p>' if meta["summary"] else ""
        )
        hidden = "" if i == 0 else " hidden"
        panels.append(
            f'<article class="script-panel" data-script-panel="{esc(ep["slug"])}"{hidden}>'
            f'<header><p class="script-episode">{esc(meta["episode"])}</p>'
            f"<h3>{esc(meta['title'])}</h3>{summary}</header>{body}</article>"
        )
    return (
        '<div class="script-tabs" role="tablist" aria-label="台本の話数">'
        + "".join(tabs)
        + "</div>"
        + '<div class="script-reader" id="script-reader">'
        + "".join(panels)
        + "</div>"
    )


def md_inline(text):
    """Markdownの太字・リンク・コードだけをHTMLに変換する（他はエスケープ）。"""
    out = esc(text)
    out = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        r'<a href="\2" rel="noopener">\1</a>',
        out,
    )
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out


def render_markdown(text):
    """content/*.md の簡易MarkdownをHTMLにする。

    対応: # / ## / ### 見出し、- 箇条書き、> 引用、--- 区切り線、段落、
    **太字**、[文字](URL)、`コード`、<!-- コメント -->（非表示）。
    """
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    blocks, paragraph, items, quote = [], [], [], []

    def flush():
        if paragraph:
            blocks.append("<p>" + "<br>".join(md_inline(x) for x in paragraph) + "</p>")
            paragraph.clear()
        if items:
            blocks.append(
                "<ul>" + "".join(f"<li>{md_inline(x)}</li>" for x in items) + "</ul>"
            )
            items.clear()
        if quote:
            blocks.append(
                "<blockquote>"
                + "<br>".join(md_inline(x) for x in quote)
                + "</blockquote>"
            )
            quote.clear()

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m:
            flush()
            level = len(m.group(1)) + 2  # # は h3、## は h4、### は h5
            blocks.append(f"<h{level}>{md_inline(m.group(2))}</h{level}>")
            continue
        if line == "---":
            flush()
            blocks.append("<hr>")
            continue
        if line.startswith("- "):
            if paragraph or quote:
                flush()
            items.append(line[2:].strip())
            continue
        if line.startswith(">"):
            if paragraph or items:
                flush()
            quote.append(line.lstrip(">").strip())
            continue
        if items or quote:
            flush()
        paragraph.append(line)
    flush()
    return "\n".join(blocks)


def load_guidelines():
    if not GUIDELINES_PATH.is_file():
        raise ValueError("content/fan-guidelines.md がありません")
    text = GUIDELINES_PATH.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError("content/fan-guidelines.md が空です")
    return render_markdown(text)


def build():
    teams, chars = load_data()
    episodes, drafts = load_scripts()
    guidelines_html = load_guidelines()
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    data_json = json.dumps(
        {
            "teams": {t["id"]: t for t in teams},
            "chars": [
                {
                    "team": c["team"],
                    "name": c["name"],
                    "jp": c["name_ja"],
                    "fields": c["fields"],
                }
                for c in chars
            ],
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    output = (
        template.replace("<!-- FILTERS -->", render_filters(teams, chars))
        .replace("<!-- TEAM_BLOCKS -->", render_team_blocks(teams, chars))
        .replace("<!-- SCRIPT -->", render_scripts(episodes, speaker_colors(teams, chars)))
        .replace("<!-- GUIDELINES -->", guidelines_html)
        .replace("__TOTAL_CHARS__", str(len(chars)))
        .replace("__DATA_JSON__", data_json)
    )
    for placeholder in [
        "<!-- FILTERS -->",
        "<!-- TEAM_BLOCKS -->",
        "<!-- SCRIPT -->",
        "<!-- GUIDELINES -->",
        "__DATA_JSON__",
        "__TOTAL_CHARS__",
    ]:
        if placeholder in output:
            raise ValueError(f"template.html の {placeholder} が置換できませんでした")
    return output, len(teams), len(chars), len(episodes), drafts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="検証のみ行う")
    args = parser.parse_args()

    try:
        output, team_count, char_count, episode_count, draft_count = build()
    except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1

    summary = f"{team_count}チーム / {char_count}キャラクター / 台本{episode_count}話"
    if draft_count:
        summary += f"（下書き{draft_count}話を除外）"
    if args.check:
        print(f"OK: {summary}")
        return 0

    old = OUTPUT_PATH.read_text(encoding="utf-8") if OUTPUT_PATH.exists() else None
    if old == output:
        print(f"変更なし: {summary}")
    else:
        OUTPUT_PATH.write_text(output, encoding="utf-8")
        print(f"index.html を生成しました: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
