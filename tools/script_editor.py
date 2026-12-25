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

import os
import shutil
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


def character_list(root):
    """[(チームコード, チームカラー, 話者名)] をチーム順に返す。"""
    teams = {}
    order = []
    teams_path = root / "data" / "teams.toml"
    if teams_path.is_file():
        try:
            for team in tomllib.loads(teams_path.read_text(encoding="utf-8")).get("teams", []):
                teams[team["id"]] = (team.get("code", ""), team.get("color", "#c9ced6"))
                order.append(team["id"])
        except (OSError, tomllib.TOMLDecodeError, KeyError):
            pass
    chars = []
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
            code, color = teams.get(data.get("team", ""), ("", "#c9ced6"))
            chars.append((data.get("team", ""), code, color,
                          nick or data.get("name_ja", path.stem)))
    chars.sort(key=lambda c: order.index(c[0]) if c[0] in order else len(order))
    return [(code, color, name) for _, code, color, name in chars]


def character_names(root):
    return [name for _, _, name in character_list(root)]


def tag_list_path(root):
    return root / "tools" / "tag-list.txt"


def load_tag_list(root):
    """タグ候補一覧。tools/tag-list.txt（1行1タグ）で管理する。"""
    path = tag_list_path(root)
    if path.is_file():
        tags = [x.strip() for x in path.read_text(encoding="utf-8").splitlines()
                if x.strip() and not x.strip().startswith("#")]
        if tags:
            return tags
    return list(COMMON_TAGS)


def save_tag_list(root, tags):
    tag_list_path(root).write_text(
        "# 台本エディタのタグ候補（1行1タグ）。エディタからも追加・削除できます。\n"
        + "\n".join(tags) + "\n", encoding="utf-8")


def episode_number(value):
    """'EPISODE 01' や '第1話' から数字だけ取り出す。無ければ0。"""
    m = re.search(r"\d+", value or "")
    return int(m.group()) if m else 0


def episode_text(number):
    return f"EPISODE {number:02d}" if number else ""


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



def git_publish(root, script_path, message, progress=lambda _msg: None):
    """台本と生成HTMLをコミットしてプッシュする。(成功?, ログ) を返す。

    ステージするのは対象台本と、再生成で変わるHTML（script.html と
    scripts/*.html の削除・変更を含む）だけ。他の作業中の変更は巻き込まない。
    """
    # 認証はGUIダイアログ（askpass）で受ける。polkitは特権操作用なので、
    # git/sshの認証にはSSH_ASKPASS / GIT_ASKPASS の仕組みを使う。
    # 既存の環境変数があれば尊重し、無ければ定番のaskpassを探す。
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    askpass = env.get("SSH_ASKPASS") or env.get("GIT_ASKPASS")
    if not askpass:
        for candidate in ("ksshaskpass", "lxqt-openssh-askpass",
                          "gnome-ssh-askpass", "ssh-askpass", "x11-ssh-askpass"):
            askpass = shutil.which(candidate)
            if askpass:
                break
    if askpass:
        env["SSH_ASKPASS"] = askpass
        env["GIT_ASKPASS"] = askpass
        env["SSH_ASKPASS_REQUIRE"] = "force"
        env["GIT_SSH_COMMAND"] = "ssh -o ConnectTimeout=10"
    else:
        env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o ConnectTimeout=10"

    def run(*args, timeout=30):
        return subprocess.run(["git", *args], cwd=root, capture_output=True,
                              text=True, timeout=timeout, env=env,
                              stdin=subprocess.DEVNULL)

    if run("rev-parse", "--is-inside-work-tree").returncode != 0:
        return False, "gitリポジトリではありません。"
    progress("GitHubへの接続と認証を確認しています…")
    check = run("ls-remote", "origin", "HEAD", timeout=20)
    if check.returncode != 0:
        remote = run("remote", "get-url", "origin").stdout.strip()
        return False, (
            "GitHubに接続・認証できませんでした。\n"
            f"リモート: {remote}\n"
            + check.stderr.strip()
            + "\n\n対処: GUI認証ダイアログ用のaskpassを入れてください"
              "（Arch: sudo pacman -S ksshaskpass または lxqt-openssh-askpass）。"
              "またはターミナルで一度 `git push` して認証を通してください。"
              "コミットはまだ作っていません。")
    progress("サイトを再生成しています…")
    build = subprocess.run([sys.executable, "build.py"], cwd=root,
                           capture_output=True, text=True, timeout=60)
    log = (build.stdout + build.stderr).strip()
    if build.returncode != 0:
        return False, log
    rel = script_path.resolve().relative_to(root.resolve())
    add = run("add", "-A", "--", str(rel), "script.html", "scripts")
    if add.returncode != 0:
        return False, log + "\n" + add.stderr.strip()
    if run("diff", "--cached", "--quiet").returncode == 0:
        return True, log + "\n変更がないので、コミットはしませんでした。"
    progress("コミットしています…")
    commit = run("commit", "-m", message)
    log += "\n" + (commit.stdout + commit.stderr).strip()
    if commit.returncode != 0:
        return False, log
    progress("プッシュしています…（ネットワーク待ち）")
    push = run("push", timeout=60)
    log += "\n" + (push.stdout + push.stderr).strip()
    if push.returncode != 0:
        return False, log + "\nプッシュに失敗しました。先に git pull が必要な可能性があります。"
    return True, log + "\nプッシュしました。少し待つとサイトに反映されます。"


def main():
    try:
        from PySide6.QtCore import Qt, QThread, Signal
        from PySide6.QtGui import QColor, QFont, QShortcut, QKeySequence, QSyntaxHighlighter, QTextCharFormat
        from PySide6.QtWidgets import (
            QApplication, QComboBox, QFileDialog, QGridLayout, QHBoxLayout,
            QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
            QButtonGroup, QInputDialog, QPlainTextEdit, QProgressDialog,
            QPushButton, QSpinBox, QSplitter,
            QVBoxLayout, QWidget,
        )
    except ImportError:
        print("PySide6 が必要です。Arch Linux: sudo pacman -S pyside6", file=sys.stderr)
        return 1

    root_dir = repo_root()
    characters = character_list(root_dir)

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
            bottom_bar = QHBoxLayout()
            self.stats_label = QLabel("")
            bottom_bar.addWidget(self.stats_label)
            bottom_bar.addStretch(1)
            self.cast_label = QLabel("")
            self.cast_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            bottom_bar.addWidget(self.cast_label)
            outer.addLayout(bottom_bar)

            # 左: メタ情報
            left = QWidget(); lv = QVBoxLayout(left)
            lv.addWidget(QLabel("<b>メタ情報</b>"))
            self.meta_widgets = {}
            self.episode_row = QWidget(); ev = QVBoxLayout(self.episode_row)
            ev.setContentsMargins(0, 0, 0, 0)
            for key in META_KEYS:
                label = QLabel(META_LABELS[key])
                if key == "episode":
                    w = QSpinBox(); w.setRange(0, 999)
                    w.setSpecialValueText("（なし）")
                    w.valueChanged.connect(self.on_changed)
                elif key == "story":
                    w = QComboBox(); w.setEditable(True); w.addItems(STORIES)
                    w.currentTextChanged.connect(self.on_story_changed)
                elif key == "status":
                    w = QComboBox(); w.setEditable(True)
                    w.addItems(["公開", "下書き", "サンプル"])
                else:
                    w = QLineEdit()
                if hasattr(w, "textChanged"):
                    w.textChanged.connect(self.on_changed)
                elif isinstance(w, QComboBox):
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
            lv.addWidget(QLabel("タグを追加（右クリックで候補から削除）"))
            self.tag_grid = QGridLayout()
            lv.addLayout(self.tag_grid)
            add_tag = QPushButton("＋ タグ候補を追加")
            add_tag.clicked.connect(self.add_tag_candidate)
            lv.addWidget(add_tag)
            self.tags = load_tag_list(root_dir)
            self.rebuild_tag_buttons()
            lv.addStretch(1)
            splitter.addWidget(left)

            # 中央: 本文（上部にセリフ/指示付きトグルと挿入ボタン）
            center = QWidget(); cv = QVBoxLayout(center)
            self.speaker_name = characters[0][2] if characters else ""
            insert_bar = QHBoxLayout()
            self.mode_group = QButtonGroup(self)
            self.mode_group.setExclusive(True)
            for i, label in enumerate(["セリフ", "指示付き"]):
                b = QPushButton(label); b.setCheckable(True)
                if i == 0:
                    b.setChecked(True)
                self.mode_group.addButton(b, i)
                insert_bar.addWidget(b)
            self.speaker = QLineEdit()
            self.speaker.setPlaceholderText("モブ・ゲスト名")
            self.speaker.setMaximumWidth(150)
            insert_bar.addWidget(self.speaker)
            for label, fn in [
                ("挿入", lambda: self.insert_dialogue(self.speaker.text().strip())),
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

            # 右: 登場人物の選択と分量
            right = QWidget(); rv = QVBoxLayout(right)
            rv.addWidget(QLabel("<b>登場人物</b>（押すとセリフ挿入）"))
            char_grid = QGridLayout()
            char_grid.setSpacing(4)
            row = 0
            current_code = None
            col = 0
            for code, color, name in characters:
                if code != current_code:
                    if current_code is not None:
                        row += 1
                    current_code = code
                    col = 0
                    team_label = QLabel(code)
                    team_label.setStyleSheet(f"color:{color};font-weight:bold")
                    char_grid.addWidget(team_label, row, 0, 1, 2)
                    row += 1
                b = QPushButton(name)
                b.setStyleSheet(f"border-left:4px solid {color};padding:4px 6px")
                b.clicked.connect(lambda _=False, n=name: self.insert_dialogue(n))
                char_grid.addWidget(b, row, col)
                col += 1
                if col >= 2:
                    col = 0
                    row += 1
            rv.addLayout(char_grid)
            rv.addStretch(1)
            splitter.addWidget(right)
            splitter.setSizes([280, 700, 300])

            QShortcut(QKeySequence("Ctrl+S"), self, lambda: self.save_file())
            QShortcut(QKeySequence("Ctrl+O"), self, self.open_file)

        # --- 状態 ---
        def meta_value(self, key):
            w = self.meta_widgets[key]
            if key == "episode":
                return episode_text(w.value())
            return w.currentText() if isinstance(w, QComboBox) else w.text()

        def set_meta(self, key, value):
            w = self.meta_widgets[key]
            w.blockSignals(True)
            if key == "episode":
                w.setValue(episode_number(value))
            elif isinstance(w, QComboBox):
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

        def insert_dialogue(self, name):
            if not name:
                return
            self.speaker_name = name
            if self.mode_group.checkedId() == 1:  # 指示付き
                self.insert(f"\n{name}（）「」", 3)
            else:
                self.insert(f"\n{name}「」", 1)

        def rebuild_tag_buttons(self):
            while self.tag_grid.count():
                item = self.tag_grid.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            for i, t in enumerate(self.tags):
                b = QPushButton(t)
                b.setToolTip("クリックで台本に追加 / 右クリックで候補から削除")
                b.clicked.connect(lambda _=False, t=t: self.append_meta("tags", t))
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(
                    lambda _pos, t=t: self.remove_tag_candidate(t))
                self.tag_grid.addWidget(b, i // 3, i % 3)

        def add_tag_candidate(self):
            text, ok = QInputDialog.getText(self, "タグ候補を追加", "タグ名")
            text = text.strip()
            if ok and text and text not in self.tags:
                self.tags.append(text)
                save_tag_list(root_dir, self.tags)
                self.rebuild_tag_buttons()

        def remove_tag_candidate(self, tag):
            if QMessageBox.question(
                    self, "確認", f"タグ候補「{tag}」を削除しますか？") == QMessageBox.Yes:
                self.tags = [t for t in self.tags if t != tag]
                save_tag_list(root_dir, self.tags)
                self.rebuild_tag_buttons()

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
                f"予測所要時間 {stats['duration']}（1分{CHARS_PER_MINUTE}字）　"
                f"登場 {stats['people']}人　セリフ {stats['lines']}件・{stats['chars']:,}字")
            self.cast_label.setText("　".join(
                f"{name} {e['lines']}件/{e['chars']:,}字"
                for name, e in stats["cast"].items()))
            self.cast_label.setToolTip("\n".join(
                f"{name}　{e['lines']}件 / {e['chars']:,}字"
                for name, e in stats["cast"].items()))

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
            self.load_text("", None)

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

        def run_async(self, title, work):
            """work(progress) を別スレッドで実行し、進捗ダイアログを出す。"""
            if getattr(self, "_worker", None) is not None and self._worker.isRunning():
                QMessageBox.information(self, title, "前の処理がまだ実行中です。")
                return
            dialog = QProgressDialog("開始しています…", None, 0, 0, self)
            dialog.setWindowTitle(title)
            dialog.setWindowModality(Qt.WindowModal)
            dialog.setMinimumDuration(0)
            dialog.show()

            class Worker(QThread):
                progress = Signal(str)
                done = Signal(bool, str)

                def run(self):
                    try:
                        ok, log = work(self.progress.emit)
                    except subprocess.TimeoutExpired:
                        ok, log = False, "タイムアウトしました。ネットワークや認証を確認してください。"
                    except Exception as e:  # noqa: BLE001 - ダイアログで見せる
                        ok, log = False, f"エラー: {e}"
                    self.done.emit(ok, log)

            worker = Worker(self)
            self._worker = worker
            worker.progress.connect(dialog.setLabelText)

            def finish(ok, log):
                dialog.close()
                if ok:
                    QMessageBox.information(self, title, log)
                else:
                    QMessageBox.warning(self, title, log)

            worker.done.connect(finish)
            worker.start()

        def rebuild(self):
            self.save_file()
            if self.dirty:
                return

            def work(progress):
                progress("サイトを再生成しています…")
                result = subprocess.run([sys.executable, "build.py"], cwd=root_dir,
                                        capture_output=True, text=True, timeout=60)
                log = (result.stdout + result.stderr).strip() or "完了しました"
                return result.returncode == 0, log

            self.run_async("サイト再生成", work)

        def publish(self):
            self.save_file()
            if self.dirty or self.path is None:
                return
            meta = self.current_meta()
            label = " ".join(x for x in [meta["episode"].strip(), meta["title"].strip()] if x)
            message = f"台本: {label}" if label else f"台本: {self.path.name}"
            path = self.path
            self.run_async("コミット＆プッシュ",
                           lambda progress: git_publish(root_dir, path, message, progress))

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
