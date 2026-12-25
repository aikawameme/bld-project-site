#!/usr/bin/env python3
"""BLD Project ボイスドラマ台本エディタ（Linux / tkinter、標準ライブラリのみ）。

使い方:
    python3 tools/script_editor.py [台本ファイル]

- 左: メタ情報（タイトル・話数・あらすじ・状態・ストーリー・グループ・タグ）
- 中央: 本文（セリフとト書き）。行の種類で色分け表示
- 右: 登場人物と分量、文字数、予測所要時間（入力しながら自動更新）
- 話者ボタンや挿入ボタンで書式を間違えずに書ける
- 「サイト再生成」でリポジトリ直下の build.py を実行する
"""

import re
import subprocess
import sys
import tomllib
from pathlib import Path

CHARS_PER_MINUTE = 330
META_KEYS = ["title", "episode", "summary", "status", "story", "groups", "tags"]
META_LABELS = {
    "title": "タイトル", "episode": "話数", "summary": "あらすじ",
    "status": "状態（公開／下書き）", "story": "ストーリー",
    "groups": "登場グループ（カンマ区切り）", "tags": "タグ（カンマ区切り）",
}
STORIES = ["メインストーリー", "サブストーリー"]
GROUPS = ["LIB", "LADS", "BJB", "ORECO", "MOSS", "AUDE", "HAL"]
COMMON_TAGS = ["バトル", "日常", "シリアス", "コメディ", "導入", "幕間", "回想"]

DIALOGUE_RE = re.compile(r"^([^\s「（\[:：]+)(?:（([^）]*)）)?「(.*)」?\s*$")
NARRATION_RE = re.compile(r"^ナレーション\s*[:：]\s*(.*)$")


def repo_root():
    here = Path(__file__).resolve()
    for cand in [here.parent.parent, Path.cwd()]:
        if (cand / "build.py").is_file() and (cand / "scripts").is_dir():
            return cand
    return here.parent.parent


def character_names(root):
    """data/characters/*.toml から話者候補（あだ名優先）を読む。"""
    names = []
    chars_dir = root / "data" / "characters"
    if chars_dir.is_dir():
        for path in sorted(chars_dir.glob("[0-9]*.toml")):
            try:
                data = tomllib.loads(path.read_text(encoding="utf-8"))
            except (OSError, tomllib.TOMLDecodeError):
                continue
            fields = data.get("fields", {})
            nick = str(fields.get("あだ名", "")).strip()
            m = re.search(r"[（(]([^）)]+)[）)]", nick)
            nick = m.group(1).strip() if m else re.split(r"[（(]", nick)[0].strip()
            names.append(nick or data.get("name_ja", path.stem))
    return names


def parse_script(text):
    """台本テキストを (メタ情報dict, 本文str) に分ける。build.py と同じ規則。"""
    meta = {k: "" for k in META_KEYS}
    lines = text.splitlines()
    body_start = 0
    for i, line in enumerate(lines):
        if line.strip() == "---":
            body_start = i + 1
            break
        m = re.match(r"^([a-z_]+)\s*:\s*(.*)$", line.strip())
        if m and m.group(1) in meta:
            meta[m.group(1)] = m.group(2).strip()
    else:
        body_start = 0
        meta = {k: "" for k in META_KEYS}
    body = "\n".join(lines[body_start:]).strip("\n")
    return meta, body


def compose_script(meta, body):
    head = "\n".join(f"{k}: {meta.get(k, '').strip()}" for k in META_KEYS)
    return f"{head}\n---\n\n{body.strip()}\n"


def body_stats(body):
    """セリフ・ナレーションの件数/文字数/役ごとの分量。"""
    cast = {}
    total_chars = 0
    total_lines = 0
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line.startswith("//") or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            continue
        m = NARRATION_RE.match(line)
        if m:
            name, text = "ナレーション", m.group(1)
        else:
            m = DIALOGUE_RE.match(line)
            if not m:
                continue
            name, text = m.group(1), m.group(3)
        chars = len(re.sub(r"\s", "", text))
        entry = cast.setdefault(name, {"lines": 0, "chars": 0})
        entry["lines"] += 1
        entry["chars"] += chars
        total_lines += 1
        total_chars += chars
    minutes = total_chars / CHARS_PER_MINUTE
    if minutes < 1:
        duration = f"約{max(10, round(minutes * 60 / 10) * 10)}秒"
    else:
        duration = f"約{round(minutes)}分"
    return {"cast": cast, "lines": total_lines, "chars": total_chars,
            "people": len(cast), "duration": duration}


def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root_dir = repo_root()
    speakers = character_names(root_dir)

    win = tk.Tk()
    win.title("BLD 台本エディタ")
    win.geometry("1280x800")
    win.minsize(900, 560)

    state = {"path": None, "dirty": False}

    # --- 上部バー ---
    bar = ttk.Frame(win, padding=(10, 8))
    bar.pack(fill="x")
    file_label = ttk.Label(bar, text="（新規）", font=("", 10, "bold"))
    file_label.pack(side="left")

    body_text = None  # 後で作る（クロージャ用）

    def set_dirty(value=True):
        state["dirty"] = value
        name = state["path"].name if state["path"] else "（新規）"
        file_label.config(text=name + (" *" if value else ""))

    def current_meta():
        return {k: meta_vars[k].get() for k in META_KEYS}

    def load_text(text, path):
        meta, body = parse_script(text)
        for k in META_KEYS:
            meta_vars[k].set(meta[k])
        body_text.delete("1.0", "end")
        body_text.insert("1.0", body)
        state["path"] = path
        set_dirty(False)
        refresh()

    def new_file():
        if state["dirty"] and not messagebox.askokcancel("確認", "未保存の変更があります。新規作成しますか？"):
            return
        template = root_dir / "scripts" / "_template.txt"
        text = template.read_text(encoding="utf-8") if template.is_file() else ""
        load_text(text, None)

    def open_file():
        if state["dirty"] and not messagebox.askokcancel("確認", "未保存の変更があります。開きますか？"):
            return
        path = filedialog.askopenfilename(
            title="台本を開く", initialdir=root_dir / "scripts",
            filetypes=[("台本テキスト", "*.txt"), ("すべて", "*")])
        if path:
            load_text(Path(path).read_text(encoding="utf-8"), Path(path))

    def save_file(save_as=False):
        path = state["path"]
        if save_as or path is None:
            chosen = filedialog.asksaveasfilename(
                title="台本を保存", initialdir=root_dir / "scripts",
                defaultextension=".txt", filetypes=[("台本テキスト", "*.txt")])
            if not chosen:
                return
            path = Path(chosen)
        path.write_text(compose_script(current_meta(), body_text.get("1.0", "end")),
                        encoding="utf-8")
        state["path"] = path
        set_dirty(False)

    def rebuild():
        save_file()
        if state["dirty"]:
            return
        result = subprocess.run([sys.executable, "build.py"], cwd=root_dir,
                                capture_output=True, text=True)
        messagebox.showinfo("サイト再生成",
                            (result.stdout + result.stderr).strip() or "完了しました")

    for label, cmd in [("新規", new_file), ("開く", open_file), ("保存", save_file),
                       ("名前を付けて保存", lambda: save_file(True)),
                       ("保存してサイト再生成", rebuild)]:
        ttk.Button(bar, text=label, command=cmd).pack(side="left", padx=4)

    # --- 本体 3カラム ---
    panes = ttk.PanedWindow(win, orient="horizontal")
    panes.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    left = ttk.Frame(panes, padding=8)
    center = ttk.Frame(panes, padding=8)
    right = ttk.Frame(panes, padding=8)
    panes.add(left, weight=1)
    panes.add(center, weight=3)
    panes.add(right, weight=1)

    # 左: メタ情報
    ttk.Label(left, text="メタ情報", font=("", 11, "bold")).pack(anchor="w", pady=(0, 6))
    meta_vars = {}
    for key in META_KEYS:
        ttk.Label(left, text=META_LABELS[key]).pack(anchor="w", pady=(8, 2))
        var = tk.StringVar()
        var.trace_add("write", lambda *_: (set_dirty(), refresh()))
        meta_vars[key] = var
        if key == "story":
            ttk.Combobox(left, textvariable=var, values=STORIES).pack(fill="x")
        elif key == "status":
            ttk.Combobox(left, textvariable=var, values=["公開", "下書き", "サンプル"]).pack(fill="x")
        else:
            ttk.Entry(left, textvariable=var).pack(fill="x")

    def append_meta_value(key, value):
        cur = [x.strip() for x in re.split(r"[,、]", meta_vars[key].get()) if x.strip()]
        if value not in cur:
            cur.append(value)
        meta_vars[key].set(", ".join(cur))

    ttk.Label(left, text="グループを追加").pack(anchor="w", pady=(14, 4))
    group_frame = ttk.Frame(left)
    group_frame.pack(fill="x")
    for i, g in enumerate(GROUPS):
        ttk.Button(group_frame, text=g, width=7,
                   command=lambda g=g: append_meta_value("groups", g)
                   ).grid(row=i // 4, column=i % 4, padx=2, pady=2)
    ttk.Label(left, text="タグを追加").pack(anchor="w", pady=(14, 4))
    tag_frame = ttk.Frame(left)
    tag_frame.pack(fill="x")
    for i, t in enumerate(COMMON_TAGS):
        ttk.Button(tag_frame, text=t, width=9,
                   command=lambda t=t: append_meta_value("tags", t)
                   ).grid(row=i // 3, column=i % 3, padx=2, pady=2)

    # 中央: 挿入ボタン + 本文
    insert_bar = ttk.Frame(center)
    insert_bar.pack(fill="x", pady=(0, 6))

    def insert_line(text, cursor_back=0):
        body_text.insert("insert", text)
        if cursor_back:
            body_text.mark_set("insert", f"insert-{cursor_back}c")
        body_text.focus_set()
        refresh()

    ttk.Label(insert_bar, text="話者:").pack(side="left")
    speaker_var = tk.StringVar(value=speakers[0] if speakers else "")
    ttk.Combobox(insert_bar, textvariable=speaker_var, values=speakers,
                 width=14).pack(side="left", padx=4)
    ttk.Button(insert_bar, text="セリフ",
               command=lambda: insert_line(f"\n{speaker_var.get()}「」", 1)).pack(side="left", padx=2)
    ttk.Button(insert_bar, text="演技指示付き",
               command=lambda: insert_line(f"\n{speaker_var.get()}（）「」", 3)).pack(side="left", padx=2)
    ttk.Button(insert_bar, text="ナレーション",
               command=lambda: insert_line("\nナレーション: ")).pack(side="left", padx=2)
    ttk.Button(insert_bar, text="ト書き",
               command=lambda: insert_line("\n[]", 1)).pack(side="left", padx=2)
    ttk.Button(insert_bar, text="シーン見出し",
               command=lambda: insert_line("\n# シーン「」", 1)).pack(side="left", padx=2)
    ttk.Button(insert_bar, text="区切り",
               command=lambda: insert_line("\n---\n")).pack(side="left", padx=2)

    text_frame = ttk.Frame(center)
    text_frame.pack(fill="both", expand=True)
    body_text = tk.Text(text_frame, wrap="word", undo=True, font=("", 12),
                        padx=12, pady=10, spacing1=4, spacing3=4)
    scroll = ttk.Scrollbar(text_frame, orient="vertical", command=body_text.yview)
    body_text.configure(yscrollcommand=scroll.set)
    body_text.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    body_text.tag_configure("scene", foreground="#b8860b", font=("", 13, "bold"))
    body_text.tag_configure("stage", foreground="#777777")
    body_text.tag_configure("narration", foreground="#2e6da4")
    body_text.tag_configure("comment", foreground="#aaaaaa")

    # 右: 分量
    ttk.Label(right, text="登場人物と分量", font=("", 11, "bold")).pack(anchor="w", pady=(0, 6))
    stats_label = ttk.Label(right, text="", wraplength=240, justify="left")
    stats_label.pack(anchor="w")
    cast_list = tk.Listbox(right, font=("", 11), height=24)
    cast_list.pack(fill="both", expand=True, pady=(8, 0))

    def refresh():
        body = body_text.get("1.0", "end")
        # 色分け
        for tag in ("scene", "stage", "narration", "comment"):
            body_text.tag_remove(tag, "1.0", "end")
        for i, line in enumerate(body.splitlines(), start=1):
            s = line.strip()
            tag = None
            if s.startswith("#"):
                tag = "scene"
            elif s.startswith("//"):
                tag = "comment"
            elif s.startswith("["):
                tag = "stage"
            elif NARRATION_RE.match(s):
                tag = "narration"
            if tag:
                body_text.tag_add(tag, f"{i}.0", f"{i}.end")
        stats = body_stats(body)
        stats_label.config(
            text=f"予測所要時間 {stats['duration']}（1分{CHARS_PER_MINUTE}字）\n"
                 f"登場 {stats['people']}人 ／ セリフ {stats['lines']}件・{stats['chars']:,}字")
        cast_list.delete(0, "end")
        for name, e in stats["cast"].items():
            cast_list.insert("end", f"{name}　{e['lines']}件 / {e['chars']:,}字")

    body_text.bind("<KeyRelease>", lambda _e: (set_dirty(), refresh()))
    win.bind("<Control-s>", lambda _e: save_file())
    win.bind("<Control-o>", lambda _e: open_file())

    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        load_text(Path(sys.argv[1]).read_text(encoding="utf-8"), Path(sys.argv[1]))
    else:
        new_file()
    body_text.focus_set()
    win.mainloop()


if __name__ == "__main__":
    main()
