#!/usr/bin/env python3
"""BLD Project ボイスドラマ台本エディタ（Linux / Qt6・PySide6）。

tkinterはfcitx5等のIMEで日本語入力できない環境があるため、Qtを使います。
Arch Linux: sudo pacman -S pyside6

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
    meta = dict(meta)
    if meta.get("story", "").strip() == "サブストーリー":
        meta["episode"] = ""  # サブストーリーに話数は付けない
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



def git_publish(root, script_path, message):
    """台本と生成HTMLをコミットしてプッシュする。(成功?, ログ) を返す。

    ステージするのは対象台本と、再生成で変わるHTML（script.html と
    scripts/*.html の削除・変更を含む）だけ。他の作業中の変更は巻き込まない。
    """
    def run(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)

    if run("rev-parse", "--is-inside-work-tree").returncode != 0:
        return False, "gitリポジトリではありません。"
    build = subprocess.run([sys.executable, "build.py"], cwd=root,
                           capture_output=True, text=True)
    log = (build.stdout + build.stderr).strip()
    if build.returncode != 0:
        return False, log
    rel = script_path.resolve().relative_to(root.resolve())
    add = run("add", "-A", "--", str(rel), "script.html", "scripts")
    if add.returncode != 0:
        return False, log + "\n" + add.stderr.strip()
    if run("diff", "--cached", "--quiet").returncode == 0:
        return True, log + "\n変更がないので、コミットはしませんでした。"
    commit = run("commit", "-m", message)
    log += "\n" + (commit.stdout + commit.stderr).strip()
    if commit.returncode != 0:
        return False, log
    push = run("push")
    log += "\n" + (push.stdout + push.stderr).strip()
    if push.returncode != 0:
        return False, log + "\nプッシュに失敗しました。先に git pull が必要な可能性があります。"
    return True, log + "\nプッシュしました。少し待つとサイトに反映されます。"


def main():
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor, QFont, QShortcut, QKeySequence, QSyntaxHighlighter, QTextCharFormat
        from PySide6.QtWidgets import (
            QApplication, QComboBox, QFileDialog, QGridLayout, QHBoxLayout,
            QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
            QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QWidget,
        )
    except ImportError:
        print("PySide6 が必要です。Arch Linux: sudo pacman -S pyside6", file=sys.stderr)
        return 1

    root_dir = repo_root()
    speakers = character_names(root_dir)

    class Highlighter(QSyntaxHighlighter):
        def highlightBlock(self, text):
            s = text.strip()
            fmt = QTextCharFormat()
            if s.startswith("#"):
                fmt.setForeground(QColor("#b8860b")); fmt.setFontWeight(QFont.Bold)
            elif s.startswith("//"):
                fmt.setForeground(QColor("#aaaaaa"))
            elif s.startswith("["):
                fmt.setForeground(QColor("#777777"))
            elif NARRATION_RE.match(s):
                fmt.setForeground(QColor("#2e6da4"))
            else:
                return
            self.setFormat(0, len(text), fmt)

    class Editor(QMainWindow):
        def __init__(self):
            super().__init__()
            self.setWindowTitle("BLD 台本エディタ")
            self.resize(1280, 800)
            self.path = None
            self.dirty = False

            central = QWidget()
            self.setCentralWidget(central)
            outer = QVBoxLayout(central)

            bar = QHBoxLayout()
            self.file_label = QLabel("（新規）")
            self.file_label.setStyleSheet("font-weight:bold")
            bar.addWidget(self.file_label)
            for label, cmd in [("新規", self.new_file), ("開く", self.open_file),
                               ("保存", lambda: self.save_file()),
                               ("名前を付けて保存", lambda: self.save_file(True)),
                               ("保存してサイト再生成", self.rebuild),
                               ("コミット＆プッシュ", self.publish)]:
                btn = QPushButton(label); btn.clicked.connect(cmd); bar.addWidget(btn)
            bar.addStretch(1)
            outer.addLayout(bar)

            splitter = QSplitter(Qt.Horizontal)
            outer.addWidget(splitter, 1)

            # 左: メタ情報
            left = QWidget(); lv = QVBoxLayout(left)
            lv.addWidget(QLabel("<b>メタ情報</b>"))
            self.meta_widgets = {}
            self.episode_row = QWidget(); ev = QVBoxLayout(self.episode_row)
            ev.setContentsMargins(0, 0, 0, 0)
            for key in META_KEYS:
                label = QLabel(META_LABELS[key])
                if key == "story":
                    w = QComboBox(); w.setEditable(True); w.addItems(STORIES)
                    w.currentTextChanged.connect(self.on_story_changed)
                elif key == "status":
                    w = QComboBox(); w.setEditable(True)
                    w.addItems(["公開", "下書き", "サンプル"])
                else:
                    w = QLineEdit()
                if hasattr(w, "textChanged"):
                    w.textChanged.connect(self.on_changed)
                else:
                    w.currentTextChanged.connect(self.on_changed)
                self.meta_widgets[key] = w
                if key == "episode":
                    ev.addWidget(label); ev.addWidget(w); lv.addWidget(self.episode_row)
                else:
                    lv.addWidget(label); lv.addWidget(w)
            lv.addWidget(QLabel("グループを追加"))
            grid = QGridLayout()
            for i, g in enumerate(GROUPS):
                b = QPushButton(g)
                b.clicked.connect(lambda _=False, g=g: self.append_meta("groups", g))
                grid.addWidget(b, i // 4, i % 4)
            lv.addLayout(grid)
            lv.addWidget(QLabel("タグを追加"))
            grid = QGridLayout()
            for i, t in enumerate(COMMON_TAGS):
                b = QPushButton(t)
                b.clicked.connect(lambda _=False, t=t: self.append_meta("tags", t))
                grid.addWidget(b, i // 3, i % 3)
            lv.addLayout(grid)
            lv.addStretch(1)
            splitter.addWidget(left)

            # 中央: 本文
            center = QWidget(); cv = QVBoxLayout(center)
            insert_bar = QHBoxLayout()
            insert_bar.addWidget(QLabel("話者:"))
            self.speaker = QComboBox(); self.speaker.setEditable(True)
            self.speaker.addItems(speakers)
            insert_bar.addWidget(self.speaker)
            for label, fn in [
                ("セリフ", lambda: self.insert(f"\n{self.speaker.currentText()}「」", 1)),
                ("演技指示付き", lambda: self.insert(f"\n{self.speaker.currentText()}（）「」", 3)),
                ("ナレーション", lambda: self.insert("\nナレーション: ")),
                ("ト書き", lambda: self.insert("\n[]", 1)),
                ("シーン見出し", lambda: self.insert("\n# シーン「」", 1)),
                ("区切り", lambda: self.insert("\n---\n")),
            ]:
                b = QPushButton(label); b.clicked.connect(fn); insert_bar.addWidget(b)
            insert_bar.addStretch(1)
            cv.addLayout(insert_bar)
            self.body = QPlainTextEdit()
            self.body.setFont(QFont("", 12))
            self.highlighter = Highlighter(self.body.document())
            self.body.textChanged.connect(self.on_changed)
            cv.addWidget(self.body, 1)
            splitter.addWidget(center)

            # 右: 分量
            right = QWidget(); rv = QVBoxLayout(right)
            rv.addWidget(QLabel("<b>登場人物と分量</b>"))
            self.stats_label = QLabel("")
            self.stats_label.setWordWrap(True)
            rv.addWidget(self.stats_label)
            self.cast_list = QListWidget()
            rv.addWidget(self.cast_list, 1)
            splitter.addWidget(right)
            splitter.setSizes([300, 680, 300])

            QShortcut(QKeySequence("Ctrl+S"), self, lambda: self.save_file())
            QShortcut(QKeySequence("Ctrl+O"), self, self.open_file)

        # --- 状態 ---
        def meta_value(self, key):
            w = self.meta_widgets[key]
            return w.currentText() if isinstance(w, QComboBox) else w.text()

        def set_meta(self, key, value):
            w = self.meta_widgets[key]
            w.blockSignals(True)
            if isinstance(w, QComboBox):
                w.setCurrentText(value)
            else:
                w.setText(value)
            w.blockSignals(False)

        def current_meta(self):
            return {k: self.meta_value(k) for k in META_KEYS}

        def set_dirty(self, value=True):
            self.dirty = value
            name = self.path.name if self.path else "（新規）"
            self.file_label.setText(name + (" *" if value else ""))

        def on_changed(self, *_):
            self.set_dirty()
            self.refresh()

        def on_story_changed(self, text):
            # サブストーリーに話数は要らないので欄ごと隠す
            self.episode_row.setVisible(text.strip() != "サブストーリー")
            self.on_changed()

        def append_meta(self, key, value):
            cur = [x.strip() for x in re.split(r"[,、]", self.meta_value(key)) if x.strip()]
            if value not in cur:
                cur.append(value)
            self.set_meta(key, ", ".join(cur))
            self.on_changed()

        def insert(self, text, cursor_back=0):
            cursor = self.body.textCursor()
            cursor.insertText(text)
            if cursor_back:
                cursor.movePosition(cursor.Left, cursor.MoveAnchor, cursor_back)
                self.body.setTextCursor(cursor)
            self.body.setFocus()

        def refresh(self):
            stats = body_stats(self.body.toPlainText())
            self.stats_label.setText(
                f"予測所要時間 {stats['duration']}（1分{CHARS_PER_MINUTE}字）\n"
                f"登場 {stats['people']}人 ／ セリフ {stats['lines']}件・{stats['chars']:,}字")
            self.cast_list.clear()
            for name, e in stats["cast"].items():
                self.cast_list.addItem(f"{name}　{e['lines']}件 / {e['chars']:,}字")

        # --- ファイル ---
        def load_text(self, text, path):
            meta, body = parse_script(text)
            for k in META_KEYS:
                self.set_meta(k, meta[k])
            self.episode_row.setVisible(meta["story"].strip() != "サブストーリー")
            self.body.blockSignals(True)
            self.body.setPlainText(body)
            self.body.blockSignals(False)
            self.path = path
            self.set_dirty(False)
            self.refresh()

        def confirm_discard(self):
            return not self.dirty or QMessageBox.question(
                self, "確認", "未保存の変更があります。続けますか？") == QMessageBox.Yes

        def new_file(self):
            if not self.confirm_discard():
                return
            template = root_dir / "scripts" / "_template.txt"
            self.load_text(template.read_text(encoding="utf-8") if template.is_file() else "", None)

        def open_file(self):
            if not self.confirm_discard():
                return
            chosen, _ = QFileDialog.getOpenFileName(
                self, "台本を開く", str(root_dir / "scripts"), "台本テキスト (*.txt);;すべて (*)")
            if chosen:
                self.load_text(Path(chosen).read_text(encoding="utf-8"), Path(chosen))

        def save_file(self, save_as=False):
            path = self.path
            if save_as or path is None:
                chosen, _ = QFileDialog.getSaveFileName(
                    self, "台本を保存", str(root_dir / "scripts"), "台本テキスト (*.txt)")
                if not chosen:
                    return
                path = Path(chosen)
            path.write_text(compose_script(self.current_meta(), self.body.toPlainText()),
                            encoding="utf-8")
            self.path = path
            self.set_dirty(False)

        def rebuild(self):
            self.save_file()
            if self.dirty:
                return
            result = subprocess.run([sys.executable, "build.py"], cwd=root_dir,
                                    capture_output=True, text=True)
            QMessageBox.information(self, "サイト再生成",
                                    (result.stdout + result.stderr).strip() or "完了しました")

        def publish(self):
            self.save_file()
            if self.dirty or self.path is None:
                return
            meta = self.current_meta()
            label = " ".join(x for x in [meta["episode"].strip(), meta["title"].strip()] if x)
            message = f"台本: {label}" if label else f"台本: {self.path.name}"
            ok, log = git_publish(root_dir, self.path, message)
            if ok:
                QMessageBox.information(self, "コミット＆プッシュ", log)
            else:
                QMessageBox.warning(self, "コミット＆プッシュ", log)

    app = QApplication(sys.argv)
    editor = Editor()
    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        editor.load_text(Path(sys.argv[1]).read_text(encoding="utf-8"), Path(sys.argv[1]))
    else:
        editor.new_file()
    editor.show()
    editor.body.setFocus()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
