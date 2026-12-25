#!/usr/bin/env python3
"""data/characters.toml と template.html から index.html を生成する。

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
DATA_PATH = ROOT / "data" / "characters.toml"
TEMPLATE_PATH = ROOT / "template.html"
OUTPUT_PATH = ROOT / "index.html"

TEAM_REQUIRED = ["id", "name", "en", "code", "label_ja", "color", "image"]
CHAR_REQUIRED = ["team", "name", "name_ja", "fields"]


def esc(value):
    return html.escape(str(value), quote=True)


def load_data():
    with DATA_PATH.open("rb") as f:
        data = tomllib.load(f)

    teams = data.get("teams")
    chars = data.get("characters")
    if not isinstance(teams, list) or not teams:
        raise ValueError("data/characters.toml に [[teams]] がありません")
    if not isinstance(chars, list) or not chars:
        raise ValueError("data/characters.toml に [[characters]] がありません")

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

    for char in chars:
        for key in CHAR_REQUIRED:
            if key not in char:
                raise ValueError(f"キャラクター {char.get('name', '?')} に {key} がありません")
        if char["team"] not in team_ids:
            raise ValueError(
                f"{char['name']} の team '{char['team']}' に対応するチームがありません"
            )
        if not isinstance(char["fields"], dict):
            raise ValueError(f"{char['name']} の fields はテーブルで書いてください")
        # 数値で書かれた年齢なども表示できるよう文字列にそろえる
        char["fields"] = {str(k): str(v) for k, v in char["fields"].items()}
        char["name"] = str(char["name"])
        char["name_ja"] = str(char["name_ja"])

    return teams, chars


def initials(name):
    words = re.findall(r"[A-Za-z]+", name)
    return "".join(w[0] for w in words[:2]).upper()


def render_filters(teams, total):
    parts = [
        f'<button type="button" class="filter active" data-filter="all">'
        f"ALL<span>全{total}名</span></button>"
    ]
    for team in teams:
        parts.append(
            f'<button type="button" class="filter" data-filter="{esc(team["id"])}" '
            f'style="--tc:{esc(team["color"])}">{esc(team["code"])}'
            f"<span>{esc(team['label_ja'])}</span></button>"
        )
    return "".join(parts)


def render_card(index, char, team):
    f = char["fields"]
    position = f.get("ポジション") or team["label_ja"]
    age = f.get("年齢", "").replace("歳", "")
    height = f.get("身長", "")
    if height and "cm" not in height:
        height += "cm"
    meta = " ／ ".join(x for x in [f"{age}歳" if age else "", height] if x)
    nickname = f.get("あだ名", "")
    search = " ".join(
        [
            char["name"],
            char["name_ja"],
            nickname,
            f.get("二つ名", ""),
            team["name"],
            team["code"],
        ]
    ).lower()
    jp = esc(char["name_ja"])
    if nickname:
        jp += f"<small>{esc(nickname)}</small>"
    motto = f.get("座右の銘", "")
    return f"""        <button class="card" type="button" data-open="{index}" data-search="{esc(search)}" style="--tc:{esc(team['color'])}" aria-haspopup="dialog">
          <span class="card-top"><span class="pos">{esc(position)}</span><span class="card-code">{esc(team['code'])}</span></span>
          <span class="monogram" aria-hidden="true">{esc(initials(char['name']))}</span>
          <span class="card-title">{esc(f.get('二つ名', ''))}</span>
          <span class="card-name">{esc(char['name'])}</span>
          <span class="card-jp">{jp}</span>
          <span class="card-meta">{esc(meta)}</span>
          <span class="card-motto">{esc('「' + motto + '」') if motto else ''}</span>
          <span class="card-more">PROFILE →</span>
        </button>"""


def render_team_blocks(teams, chars):
    blocks = []
    for team in teams:
        members = [(i, c) for i, c in enumerate(chars) if c["team"] == team["id"]]
        cards = "\n".join(render_card(i, c, team) for i, c in members)
        blocks.append(
            f"""    <div class="team-block" data-team="{esc(team['id'])}" style="--tc:{esc(team['color'])}">
      <div class="team-head">
        <div><p class="team-code">{esc(team['code'])}</p><h3>{esc(team['name'])}</h3><p class="team-en">{esc(team['en'])}</p></div>
        <p class="team-image">{esc(team['image'])}</p>
      </div>
      <div class="grid">
{cards}</div>
    </div>"""
        )
    return "\n".join(blocks)


def build():
    teams, chars = load_data()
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
        template.replace("<!-- FILTERS -->", render_filters(teams, len(chars)))
        .replace("<!-- TEAM_BLOCKS -->", render_team_blocks(teams, chars))
        .replace("__TOTAL_CHARS__", str(len(chars)))
        .replace("__DATA_JSON__", data_json)
    )
    for placeholder in ["<!-- FILTERS -->", "<!-- TEAM_BLOCKS -->", "__DATA_JSON__", "__TOTAL_CHARS__"]:
        if placeholder in output:
            raise ValueError(f"template.html の {placeholder} が置換できませんでした")
    return output, len(teams), len(chars)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="検証のみ行う")
    args = parser.parse_args()

    try:
        output, team_count, char_count = build()
    except (OSError, ValueError, tomllib.TOMLDecodeError) as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1

    if args.check:
        print(f"OK: {team_count}チーム / {char_count}キャラクター")
        return 0

    old = OUTPUT_PATH.read_text(encoding="utf-8") if OUTPUT_PATH.exists() else None
    if old == output:
        print(f"変更なし: {team_count}チーム / {char_count}キャラクター")
    else:
        OUTPUT_PATH.write_text(output, encoding="utf-8")
        print(f"index.html を生成しました: {team_count}チーム / {char_count}キャラクター")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
