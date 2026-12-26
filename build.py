#!/usr/bin/env python3
"""data/ のチーム・キャラクター設定、scripts/ の台本、content/ の文章、template.html から index.html を生成する。

使い方:
    python3 build.py          # index.html を再生成
    python3 build.py --check  # 検証だけ行い、ファイルは書き換えない

Python 3.11 以降（標準ライブラリのみ）で動きます。
"""

import argparse
import hashlib
import html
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
CHARACTERS_TEMPLATE_PATH = ROOT / "template_characters.html"
CHARACTER_TEMPLATE_PATH = ROOT / "template_character.html"
SCRIPT_TEMPLATE_PATH = ROOT / "template_script.html"
EPISODE_TEMPLATE_PATH = ROOT / "template_episode.html"
DIAGNOSIS_TEMPLATE_PATH = ROOT / "template_diagnosis.html"
CHARACTERS_PAGE_PATH = ROOT / "characters.html"
CHARACTER_PAGES_DIR = ROOT / "characters"

TEAM_REQUIRED = ["id", "name", "en", "code", "label_ja", "color", "image"]
CHAR_REQUIRED = ["team", "name", "name_ja", "fields"]


def esc(value):
    return html.escape(str(value), quote=True)



def field_list(value):
    """配列で書かれた項目をリストに、文字列を1件のリストにする。"""
    if isinstance(value, list):
        return value
    return [value] if value else []


def field_text(value):
    return "、".join(field_list(value))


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
        char["slug"] = path.stem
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
        # 職業などの複数項目は TOML の配列 ["A", "B"] でも書ける
        char["fields"] = {
            str(k): ([str(x).strip() for x in v if str(x).strip()]
                     if isinstance(v, list) else str(v).strip())
            for k, v in char["fields"].items()
        }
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
            *field_list(f.get("職業", "")),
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
            field_text(f.get("職業", "")),
            position,
            team["name"],
            team["code"],
        ]
    ).lower()
    jp = esc(char["name_ja"])
    if nickname:
        jp += f"<small>{esc(nickname)}</small>"
    motto = f.get("座右の銘", "")
    art_inner = f'<span class="monogram" aria-hidden="true">{esc(initials(char["name"]))}</span>'
    return f"""        <a class="card" href="characters/{esc(char['slug'])}.html" data-open="{index}" data-search="{esc(search)}" data-age="{esc(age or 0)}" data-height="{esc(height_num or 0)}" data-name="{esc(char['name'])}" style="--tc:{esc(team['color'])}" aria-label="{esc(char['name_ja'])}のページを開く">
          <span class="card-art"><span class="card-no">No.{index + 1:02d}</span><span class="card-code">{esc(team['code'])}</span>{art_inner}<span class="card-pos">{esc(position)}</span></span>
          <span class="card-main">
            <span class="card-title">{esc(f.get('二つ名', ''))}</span>
            <span class="card-jp">{jp}</span>
            <span class="card-name">{esc(char['name'])}</span>
            <span class="card-chips">{chips}</span>
            <span class="card-summary">{esc(f.get('概要', ''))}</span>
            <span class="card-motto">{esc('「' + motto + '」') if motto else ''}</span>
            <span class="card-more">PROFILE →</span>
          </span>
        </a>"""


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



def render_team_cards(teams, chars):
    """トップページ用: チームごとの入口カード（一覧ページのタブへ遷移）。"""
    cards = []
    for team in teams:
        members = [c for c in chars if c["team"] == team["id"]]
        names = " ／ ".join(c["name_ja"] for c in members)
        cards.append(
            f"""    <a class="team-card" href="characters.html#{esc(team['id'])}" style="--tc:{esc(team['color'])}">
      <p class="tc-code">{esc(team['code'])} ／ {len(members)}名</p>
      <h3>{esc(team['name'])}</h3>
      <p class="tc-en">{esc(team['en'])}</p>
      <p class="tc-members">{esc(names)}</p>
      <p class="tc-more">MEMBERS →</p>
    </a>"""
        )
    return "\n".join(cards)


PROFILE_ORDER = [
    "ポジション", "二つ名", "あだ名", "年齢", "身長", "職業", "好きなもの",
    "嫌いなもの", "趣味", "特技", "人種", "国籍", "使用言語", "最終学歴",
    "部活", "酒", "タバコ", "予測MBTI",
]
APPEARANCE_ORDER = [
    "髪型", "顔", "身体的特徴", "服装", "アクセサリー", "ピアス", "タトゥー",
    "使用アイテム",
]
LONG_FIELDS = {"座右の銘", "概要", "参戦理由", "バックボーン"}


def profile_dd(key, value):
    items = field_list(value)
    if len(items) > 1:
        lis = "".join(f"<li>{esc(x)}</li>" for x in items)
        return f'<ul class="field-list">{lis}</ul>'
    return esc(profile_value(key, items[0] if items else ""))


def profile_value(key, value):
    if key == "年齢" and value:
        return value.replace("歳", "") + "歳"
    if key == "身長" and value and "cm" not in value:
        return value + "cm"
    return value


def render_masked(text):
    """Discord式スポイラーで描画する（バックボーン・参戦理由共通）。

    ||...|| で囲んだ部分だけを黒塗りにする。囲みが無い文章は
    スポイラーなしでそのまま表示する。
    """
    if not text:
        return ""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        paragraphs = [text.strip()]
    out = []
    for para in paragraphs:
        parts = re.split(r"\|\|(.+?)\|\|", para, flags=re.S)
        html = "".join(
            f'<span class="mask" aria-hidden="true">{esc(part)}</span>'
            if i % 2 == 1 else esc(part)
            for i, part in enumerate(parts)
        )
        out.append(f"<p>{html}</p>")
    return "".join(out)


def spoiler_box(text):
    """黒塗りを含む文章を「全て見る」ボタン付きの枠で描画する。

    黒塗り指定が無ければ、枠もボタンも付けずそのまま表示する。
    """
    if "||" not in text:
        return render_masked(text)
    return (
        '<div class="backbone" data-spoiler>'
        + render_masked(text)
        + '<p class="backbone-actions">'
        '<button type="button" class="reveal-btn" data-reveal>全て見る</button></p></div>'
    )


def render_character_page(index, char, team, teams, chars):
    """キャラクター1人分の独立ページ本文を生成する。"""
    f = char["fields"]
    position = f.get("ポジション") or team["label_ja"]
    rows = []
    shown = set()
    for key in PROFILE_ORDER:
        value = f.get(key, "")
        if key == "ポジション" and not value:
            value = position
        if value:
            rows.append(
                f"<div><dt>{esc(key)}</dt><dd>{profile_dd(key, value)}</dd></div>"
            )
            shown.add(key)
    for key, value in f.items():
        if key not in shown and key not in APPEARANCE_ORDER and key not in LONG_FIELDS and value:
            rows.append(f"<div><dt>{esc(key)}</dt><dd>{profile_dd(key, value)}</dd></div>")
    profile = '<dl class="profile-grid">' + "".join(rows) + "</dl>"

    def appearance_item(key):
        value = f[key]
        if isinstance(value, list):
            lis = ""
            for item in value:
                name, sep, detail = item.partition(": ")
                if sep:
                    lis += f"<li><b>{esc(name)}</b>{esc(detail)}</li>"
                else:
                    lis += f"<li>{esc(item)}</li>"
            return f'<li><b>{esc(key)}</b><ul class="item-list">{lis}</ul></li>'
        return f"<li><b>{esc(key)}</b>{esc(value.lstrip('* '))}</li>"

    appearance = "".join(
        appearance_item(key) for key in APPEARANCE_ORDER if f.get(key)
    )
    backbone_text = f.get("バックボーン", "")
    backbone = spoiler_box(backbone_text)
    backbone_note = "（ネタバレ注意）" if "||" in backbone_text else ""

    teammates = "".join(
        f'<a href="{esc(c["slug"])}.html"'
        + (' aria-current="page"' if c is char else "")
        + f">{esc(c['fields'].get('二つ名', ''))} {esc(c['name_ja'])}</a>"
        for c in chars
        if c["team"] == team["id"]
    )
    prev_char = chars[(index - 1) % len(chars)]
    next_char = chars[(index + 1) % len(chars)]
    motto = (
        f'<p class="motto">「{esc(f["座右の銘"])}」</p>' if f.get("座右の銘") else ""
    )
    nickname = (
        f'<p class="nickname">あだ名：{esc(f["あだ名"])}</p>' if f.get("あだ名") else ""
    )
    if f.get("参戦理由"):
        reason_body = (
            spoiler_box(f["参戦理由"])
            if "||" in f["参戦理由"]
            else f"<p>{esc(f['参戦理由'])}</p>"
        )
        reason = f"<h2>REASON<small>参戦理由（ネタバレ注意）</small></h2>{reason_body}"
    else:
        reason = ""
    appearance_html = (
        f'<h2>APPEARANCE<small>外見・服装</small></h2><ul class="appearance">{appearance}</ul>'
        if appearance
        else ""
    )
    art_inner = f'<span class="monogram" aria-hidden="true">{esc(initials(char["name"]))}</span>'
    return f"""  <div class="char-hero" style="--tc:{esc(team['color'])}">
    <div class="char-art"><span class="card-no">No.{index + 1:02d}</span><span class="card-code">{esc(team['code'])}</span>{art_inner}<span class="card-pos">{esc(position)}</span></div>
    <div class="char-info">
      <span class="card-title">{esc(f.get('二つ名', ''))}</span>
      <h1>{esc(char['name_ja'])}</h1>
      <p class="en-name">{esc(char['name'])}</p>
      {nickname}
      <p class="team-line"><a href="../characters.html#{esc(team['id'])}">{esc(team['name'])}（{esc(team['code'])}）</a> ／ {esc(position)}</p>
      {motto}
    </div>
  </div>
  <div class="char-body" style="--tc:{esc(team['color'])}">
    <h2>PROFILE<small>プロフィール</small></h2>
    {profile}
    <h2>ABOUT<small>概要</small></h2>
    <p>{esc(f.get('概要', ''))}</p>
    {appearance_html}
    {reason}
    <h2>BACKBONE<small>バックボーン{backbone_note}</small></h2>
    {backbone}
    <dialog class="warn-dialog" data-warn aria-labelledby="warn-title">
      <p class="warn-mark" aria-hidden="true">⚠</p>
      <h3 id="warn-title">ネタバレ警告</h3>
      <p>ここから先は、{esc(char['name_ja'])}の過去と秘密に触れる内容です。<br>本編の展開を先に知ってしまう可能性があります。</p>
      <p class="warn-q">それでも開きますか？</p>
      <div class="warn-actions">
        <button type="button" class="warn-cancel" data-warn-cancel>やめておく</button>
        <button type="button" class="warn-open" data-warn-open>覚悟して開く</button>
      </div>
    </dialog>
    <h2>TEAM<small>{esc(team['name'])}のメンバー</small></h2>
    <p class="teammates">{teammates}</p>
    <nav class="char-nav" aria-label="キャラクター移動">
      <a class="prev" href="{esc(prev_char['slug'])}.html"><small>← PREV</small>{esc(prev_char['name_ja'])}</a>
      <a class="back" href="../characters.html#{esc(team['id'])}">一覧へ戻る</a>
      <a class="next" href="{esc(next_char['slug'])}.html"><small>NEXT →</small>{esc(next_char['name_ja'])}</a>
    </nav>
  </div>"""


def speaker_names(char):
    """台本で使える話者名の表記ゆれ（英語名・日本語名・あだ名）。"""
    names = [char["name"], char["name_ja"]]
    nickname = char["fields"].get("あだ名", "")
    if isinstance(nickname, str) and nickname:
        names.append(nickname)
        names.append(nickname.split("(")[0].strip())
        m = re.search(r"\(([^)]+)\)", nickname)
        if m:
            names.append(m.group(1).strip())
    return [n for n in names if n]


def speaker_colors(teams, chars):
    """話者名からチームカラーを引ける辞書を作る。"""
    team_color = {t["id"]: t["color"] for t in teams}
    colors = {}
    for char in chars:
        for name in speaker_names(char):
            colors[name] = team_color[char["team"]]
    return colors


def speaker_profiles(chars):
    """話者名からキャラクターページ（slugと正式名）を引ける辞書を作る。"""
    profiles = {}
    for char in chars:
        for name in speaker_names(char):
            profiles[name] = (char["slug"], char["name_ja"])
    return profiles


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
            # BGM・SEなどの演出指示は使わない。場所・時間だけト書きとして残す
            if m.group(1).strip() in ("場所", "時間"):
                blocks.append(
                    {"type": "stage", "text": f"{m.group(1).strip()}：{m.group(2).strip()}"}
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
    meta.setdefault("story", "")
    meta.setdefault("groups", "")
    meta.setdefault("tags", "")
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
    if kind == "stage":
        return '<p class="script-stage">' + esc(block["text"]).replace("\n", "<br>") + "</p>"
    if kind == "narration":
        return (
            '<p class="script-narration" data-speaker="ナレーション">'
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
        f'<div class="script-line" data-speaker="{esc(block["speaker"])}" '
        f'style="--tc:{esc(color)}">'
        f'<p class="script-speaker">{esc(block["speaker"])}{acting}</p>'
        f'<p class="script-text">「{esc(block["text"]).replace(chr(10), "<br>")}」</p>'
        "</div>"
    )


def episode_label(meta):
    """「EPISODE 01 タイトル」。話数が無ければタイトルだけ（サブストーリー用）。"""
    return " ".join(x for x in [meta.get("episode", "").strip(), meta["title"]] if x)


def episode_badge(meta):
    if meta["status"] not in ("公開", ""):
        return f'<span class="script-badge">{esc(meta["status"])}</span>'
    return ""


CHARS_PER_MINUTE = 330  # 予測所要時間の目安（1分あたりのセリフ文字数）


def episode_stats(ep):
    """演者向けの目安: セリフ文字数・予測所要時間・登場人数・役ごとの分量。"""
    cast = {}
    total_chars = 0
    total_lines = 0
    for block in ep["blocks"]:
        if block["type"] == "dialogue":
            speaker = block["speaker"]
        elif block["type"] == "narration":
            speaker = "ナレーション"
        else:
            continue
        chars = len(re.sub(r"\s", "", block["text"]))
        total_chars += chars
        total_lines += 1
        entry = cast.setdefault(speaker, {"lines": 0, "chars": 0})
        entry["lines"] += 1
        entry["chars"] += chars
    minutes = total_chars / CHARS_PER_MINUTE
    if minutes < 1:
        duration = f"約{max(10, round(minutes * 60 / 10) * 10)}秒"
    else:
        duration = f"約{round(minutes)}分"
    return {
        "chars": total_chars,
        "lines": total_lines,
        "cast": cast,
        "people": len(cast),
        "duration": duration,
    }


def stats_line(stats):
    return (
        f"予測所要時間 {stats['duration']} ／ 登場 {stats['people']}人 ／ "
        f"セリフ {stats['lines']}件・{stats['chars']:,}字"
    )


def split_meta_list(value):
    return [x.strip() for x in re.split(r"[,、/／]", value or "") if x.strip()]


def episode_tags(ep):
    """(種別, 値) のタグ一覧: ストーリー種別・登場グループ・自由タグ。"""
    meta = ep["meta"]
    tags = []
    if meta.get("story"):
        tags.append(("story", meta["story"]))
    tags += [("group", g) for g in split_meta_list(meta.get("groups", ""))]
    tags += [("tag", t) for t in split_meta_list(meta.get("tags", ""))]
    return tags


def tag_chips(ep, link_prefix=""):
    chips = []
    for kind, value in episode_tags(ep):
        label = f"#{value}" if kind == "tag" else value
        if link_prefix:
            param = "story" if kind == "story" else "tag"
            chips.append(
                f'<a class="ep-tag tag-{kind}" href="{link_prefix}script.html?{param}={esc(value)}">'
                f"{esc(label)}</a>"
            )
        else:
            chips.append(f'<span class="ep-tag tag-{kind}">{esc(label)}</span>')
    if not chips:
        return ""
    return '<span class="ep-tags">' + "".join(chips) + "</span>"


STORY_DESCRIPTIONS = {
    "メインストーリー": "本編の物語。ト書きとナレーションが多く、読み物に近い構成です。",
    "サブストーリー": "日常や幕間の物語。セリフ中心で、演じるのに向いた構成です。",
}


def render_story_tabs(episodes):
    """メイン／サブのタブ（説明付き）。使われているストーリー種別だけ出す。"""
    values = list(STORY_DESCRIPTIONS)
    for ep in episodes:
        story = ep["meta"].get("story", "")
        if story and story not in values:
            values.append(story)
    tabs = ['<button type="button" class="story-tab" data-story-tab="" aria-pressed="false">'
            "全て</button>"]
    descs = ['<p class="story-desc" data-story-desc="" hidden>'
             "メインストーリーとサブストーリーをまとめて表示します。</p>"]
    for i, value in enumerate(values):
        active = " active" if i == 0 else ""
        pressed = "true" if i == 0 else "false"
        tabs.append(
            f'<button type="button" class="story-tab{active}" data-story-tab="{esc(value)}" '
            f'aria-pressed="{pressed}">{esc(value)}</button>'
        )
        desc = STORY_DESCRIPTIONS.get(value, "")
        hidden = "" if i == 0 else " hidden"
        if desc:
            descs.append(
                f'<p class="story-desc" data-story-desc="{esc(value)}"{hidden}>{esc(desc)}</p>'
            )
    return (
        '<div class="story-tabs" role="tablist">' + "".join(tabs) + "</div>"
        + "".join(descs)
    )


def render_tag_filters(episodes):
    """話数選択画面のタグ絞り込みボタン（実際に使われているタグだけ）。"""
    labels = {"group": "登場グループ", "tag": "タグ"}
    rows = []
    for kind in ("group", "tag"):
        values = []
        for ep in episodes:
            for k, v in episode_tags(ep):
                if k == kind and v not in values:
                    values.append(v)
        if not values:
            continue
        buttons = "".join(
            f'<button type="button" class="tag-filter tag-{kind}" '
            f'data-tag-filter="{esc(v)}" aria-pressed="false">{esc(v)}</button>'
            for v in values
        )
        rows.append(
            f'<div class="tag-filter-row"><span class="label">{labels[kind]}</span>{buttons}</div>'
        )
    return "\n".join(rows)


def render_episode_cards(episodes):
    """話数選択画面のカード一覧。"""
    if not episodes:
        return '<p class="script-empty">台本はまだ公開されていません。</p>'
    cards = []
    for ep in episodes:
        meta = ep["meta"]
        summary = (
            f'<span class="ep-summary">{esc(meta["summary"])}</span>'
            if meta["summary"] else ""
        )
        stats = episode_stats(ep)
        tag_values = "|".join(v for _, v in episode_tags(ep))
        search_text = " ".join(
            [meta["episode"], meta["title"], meta["summary"],
             " ".join(v for _, v in episode_tags(ep)),
             " ".join(stats["cast"].keys())]
        )
        cards.append(
            f'<a class="episode-card" href="scripts/{esc(ep["slug"])}.html" '
            f'data-people="{stats["people"]}" data-story="{esc(meta.get("story", ""))}" '
            f'data-tags="{esc(tag_values)}" '
            f'data-search="{esc(search_text)}">'
            + (f'<span class="ep-no">{esc(meta["episode"])}</span>' if meta["episode"] else "")
            + f'<span class="ep-main"><span class="ep-title">{esc(meta["title"])}'
            f'{episode_badge(meta)}</span>{summary}'
            f'<span class="ep-stats">{esc(stats_line(stats))}</span>'
            f'{tag_chips(ep)}</span>'
            f'<span class="ep-more">READ →</span></a>'
        )
    return "\n".join(cards)


def render_episode(ep, colors, profiles):
    meta = ep["meta"]
    stats = episode_stats(ep)
    body = "\n".join(render_script_block(b, colors) for b in ep["blocks"])
    summary = (
        f'<p class="script-summary">{esc(meta["summary"])}</p>' if meta["summary"] else ""
    )
    max_chars = max((e["chars"] for e in stats["cast"].values()), default=1)
    cast_items = []
    for name, entry in stats["cast"].items():
        color = colors.get(name, "#c9ced6")
        bar = round(entry["chars"] / max_chars * 100)
        profile = profiles.get(name)
        if profile:
            slug, full_name = profile
            name_html = (
                f'<a class="cast-name" href="../characters/{esc(slug)}.html">'
                f"{esc(name)}</a>"
            )
            full_html = (
                f'<a class="cast-full" href="../characters/{esc(slug)}.html">'
                f"<span>{esc(full_name)}</span><small>プロフィール →</small></a>"
            )
        else:
            name_html = f'<span class="cast-name">{esc(name)}</span>'
            full_html = ""
        cast_items.append(
            f'<li data-cast="{esc(name)}" style="--tc:{esc(color)}">{name_html}'
            f'<span class="cast-amount"><b>{entry["lines"]}</b>件'
            f'<small>{entry["chars"]:,}字</small></span>'
            f"{full_html}"
            f'<button type="button" class="cast-mine" data-my-role="{esc(name)}" '
            f'aria-pressed="false">自分の役にする</button>'
            f'<span class="cast-bar"><i style="width:{bar}%"></i></span></li>'
        )
    cast_rows = "".join(cast_items)
    cast_html = (
        '<div class="cast-box"><h4>登場人物と分量</h4>'
        f'<p class="cast-note">{esc(stats_line(stats))}'
        f'（所要時間は1分{CHARS_PER_MINUTE}字の目安）'
        f'<br>「自分の役にする」を押すと、その役のセリフがハイライトされます。</p>'
        f'<ul class="cast-list">{cast_rows}</ul></div>'
    )
    return (
        f'<article class="script-panel">'
        + (f'<header><p class="script-episode">{esc(meta["episode"])}</p>'
           if meta["episode"] else "<header>")
        + f"<h3>{esc(meta['title'])}</h3>{summary}{tag_chips(ep, '../')}{cast_html}</header>{body}</article>"
    )


def render_episode_nav(index, episodes):
    parts = []
    if index > 0:
        prev_ep = episodes[index - 1]
        parts.append(
            f'<a class="prev" href="{esc(prev_ep["slug"])}.html">'
            f'<small>← PREV</small>{esc(episode_label(prev_ep["meta"]))}</a>'
        )
    else:
        parts.append("<span></span>")
    parts.append('<a class="back" href="../script.html">話数一覧へ戻る</a>')
    if index < len(episodes) - 1:
        next_ep = episodes[index + 1]
        parts.append(
            f'<a class="next" href="{esc(next_ep["slug"])}.html">'
            f'<small>NEXT →</small>{esc(episode_label(next_ep["meta"]))}</a>'
        )
    else:
        parts.append("<span></span>")
    return "\n".join(parts)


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


def asset_version():
    """CSS/JS/テンプレートが変わったら変わる短いハッシュ（キャッシュ対策）。"""
    h = hashlib.sha256()
    for path in sorted((ROOT / "assets").glob("*")) + sorted(ROOT.glob("template*.html")):
        if path.is_file():
            h.update(path.read_bytes())
    return h.hexdigest()[:8]


def fill(template, replacements, name):
    replacements = {**replacements, "__ASSET_VER__": asset_version()}
    output = template
    for placeholder, value in replacements.items():
        output = output.replace(placeholder, value)
    for placeholder in replacements:
        if placeholder in output:
            raise ValueError(f"{name} の {placeholder} が置換できませんでした")
    return output


def render_diagnosis_data(teams, chars):
    """診断ページ用のキャラクターデータ（JSON文字列）を生成する。"""
    import json

    scores_path = ROOT / "data" / "diagnosis.toml"
    scores = {}
    if scores_path.exists():
        with open(scores_path, "rb") as f:
            scores = tomllib.load(f).get("scores", {})
    team_by_id = {t["id"]: t for t in teams}
    characters = []
    for char in chars:
        slug = char["slug"]
        if slug not in scores:
            continue
        team = team_by_id[char["team"]]
        characters.append(
            {
                "slug": slug,
                "name_ja": char["name_ja"],
                "team": team["name"],
                "color": team["color"],
                "epithet": char["fields"].get("二つ名", ""),
                "mbti": char["fields"].get("予測MBTI", "不明"),
                "scores": [float(v) for v in scores[slug]],
            }
        )
    return json.dumps({"characters": characters}, ensure_ascii=False)


def build():
    """生成する全ページを {相対パス: HTML} で返す。"""
    teams, chars = load_data()
    episodes, drafts = load_scripts()
    guidelines_html = load_guidelines()
    team_by_id = {t["id"]: t for t in teams}
    outputs = {}

    outputs["index.html"] = fill(
        TEMPLATE_PATH.read_text(encoding="utf-8"),
        {
            "<!-- TEAM_CARDS -->": render_team_cards(teams, chars),
            "<!-- GUIDELINES -->": guidelines_html,
            "__DIAGNOSIS_DATA__": render_diagnosis_data(teams, chars),
            "__TOTAL_CHARS__": str(len(chars)),
        },
        "template.html",
    )

    outputs["characters.html"] = fill(
        CHARACTERS_TEMPLATE_PATH.read_text(encoding="utf-8"),
        {
            "__TITLE__": "キャラクター | BLD Project 公式サイト",
            "__DESCRIPTION__": "BLD Projectの全キャラクター一覧。水銀の双王と6チーム、全"
            + str(len(chars))
            + "名。",
            "__CSS_HREF__": "assets/site.css",
            "__ROOT__": "",
            "<!-- FILTERS -->": render_filters(teams, chars),
            "<!-- TEAM_BLOCKS -->": render_team_blocks(teams, chars),
            "__TOTAL_CHARS__": str(len(chars)),
        },
        "template_characters.html",
    )

    character_template = CHARACTER_TEMPLATE_PATH.read_text(encoding="utf-8")
    for i, char in enumerate(chars):
        team = team_by_id[char["team"]]
        outputs[f"characters/{char['slug']}.html"] = fill(
            character_template,
            {
                "__TITLE__": f"{char['name_ja']}（{char['name']}）| BLD Project 公式サイト",
                "__DESCRIPTION__": (
                    f"{team['name']}の{char['fields'].get('二つ名', '')}、"
                    f"{char['name_ja']}のプロフィール。"
                ),
                "__CSS_HREF__": "../assets/site.css",
                "__ROOT__": "../",
                "__NAME_JP__": esc(char["name_ja"]),
                "<!-- CHARACTER -->": render_character_page(
                    i, char, team, teams, chars
                ),
            },
            "template_character.html",
        )

    colors = speaker_colors(teams, chars)
    outputs["script.html"] = fill(
        SCRIPT_TEMPLATE_PATH.read_text(encoding="utf-8"),
        {
            "__TITLE__": "ボイスドラマ台本 | BLD Project 公式サイト",
            "__DESCRIPTION__": "BLD Project本編のボイスドラマ台本。話数を選んで読めます。",
            "__CSS_HREF__": "assets/site.css",
            "__ROOT__": "",
            "<!-- STORY_TABS -->": render_story_tabs(episodes),
            "<!-- TAG_FILTERS -->": render_tag_filters(episodes),
            "<!-- EPISODES -->": render_episode_cards(episodes),
        },
        "template_script.html",
    )
    episode_template = EPISODE_TEMPLATE_PATH.read_text(encoding="utf-8")
    for i, ep in enumerate(episodes):
        meta = ep["meta"]
        outputs[f"scripts/{ep['slug']}.html"] = fill(
            episode_template,
            {
                "__TITLE__": f"{episode_label(meta)} | BLD Project 公式サイト",
                "__DESCRIPTION__": meta["summary"]
                or f"BLD Projectボイスドラマ台本「{meta['title']}」。",
                "__CSS_HREF__": "../assets/site.css",
                "__ROOT__": "../",
                "__EPISODE_LABEL__": esc(episode_label(meta)),
                "<!-- EPISODE -->": render_episode(ep, colors, speaker_profiles(chars)),
                "<!-- EPISODE_NAV -->": render_episode_nav(i, episodes),
            },
            "template_episode.html",
        )

    outputs["diagnosis.html"] = fill(
        DIAGNOSIS_TEMPLATE_PATH.read_text(encoding="utf-8"),
        {
            "__TITLE__": "キャラクター診断 | BLD Project 公式サイト",
            "__DESCRIPTION__": "12の質問で、あなたと似ているキャラクター、反対のキャラクター、お似合いのキャラクターが分かる診断ページ。",
            "__CSS_HREF__": "assets/site.css",
            "__ROOT__": "",
            "__DIAGNOSIS_DATA__": render_diagnosis_data(teams, chars),
        },
        "template_diagnosis.html",
    )

    return outputs, len(teams), len(chars), len(episodes), drafts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="検証のみ行う")
    args = parser.parse_args()

    try:
        outputs, team_count, char_count, episode_count, draft_count = build()
    except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1

    summary = (
        f"{team_count}チーム / {char_count}キャラクター / 台本{episode_count}話"
        f" / {len(outputs)}ページ"
    )
    if draft_count:
        summary += f"（下書き{draft_count}話を除外）"
    if args.check:
        print(f"OK: {summary}")
        return 0

    changed = []
    for rel_path, content in sorted(outputs.items()):
        path = ROOT / rel_path
        old = path.read_text(encoding="utf-8") if path.exists() else None
        if old != content:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            changed.append(rel_path)
    # データから消えたキャラクターの生成ページを掃除する
    for pages_dir, prefix in [(CHARACTER_PAGES_DIR, "characters"), (SCRIPTS_DIR, "scripts")]:
        if pages_dir.is_dir():
            for path in pages_dir.glob("*.html"):
                if f"{prefix}/{path.name}" not in outputs:
                    path.unlink()
                    changed.append(f"{prefix}/{path.name}（削除）")
    if changed:
        print(f"生成しました（{len(changed)}ファイル）: {summary}")
    else:
        print(f"変更なし: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
