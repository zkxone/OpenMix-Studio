import sys
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QObject, QRunnable, QThreadPool, QTimer
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QListWidget,
    QFileDialog,
    QSlider,
    QPlainTextEdit,
)
from .core import analyze, order_tracks, candidates, compatibility, camelot
from .timeline import export, FORMATS
from .player import Player
from .transition import plan, render, shortlist


class Bus(QObject):
    done = Signal(str, str, object)


class Job(QRunnable):
    def __init__(self, bus, kind, path, pair=None):
        self.pair = pair
        super().__init__()
        self.bus, self.kind, self.path = bus, kind, path

    def run(self):
        try:
            from .dsp import decode

            result = (
                render(*self.pair)
                if self.pair
                else (analyze if self.kind == "scan" else decode)(self.path)
            )
        except Exception as e:
            result = e
        self.bus.done.emit(self.kind, self.path, result)


class Wave(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.zoom = 1
        self.left = 0
        self.setMinimumHeight(175)

    def mousePressEvent(self, event):
        if self.win.current:
            self.win.seek(
                self.left
                + event.position().x()
                / self.width()
                * self.win.current.seconds
                / self.zoom
            )

    def wheelEvent(self, event):
        self.scale(2 if event.angleDelta().y() > 0 else 0.5)

    def scale(self, k):
        self.zoom = max(1, min(64, self.zoom * k))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#111619"))
        t = self.win.current
        if not t:
            p.setPen(QColor("#8ba5a4"))
            p.drawText(
                self.rect(),
                Qt.AlignCenter,
                self.win.tr2("拖入音频文件或文件夹", "Drop audio files or folders"),
            )
            return
        span = t.seconds / self.zoom
        pos = self.win.pos
        self.left = max(0, min(pos - span * 0.45, t.seconds - span))

        def x(s):
            return int((s - self.left) * w / span)

        for times, color in [(t.beats, "#263337"), (t.phrases, "#40635e")]:
            p.setPen(QColor(color))
            for s in times:
                if 0 <= x(s) < w:
                    p.drawLine(x(s), 20, x(s), h)
        p.setPen(QColor("#849394"))
        for i in range(8):
            p.drawText(i * w // 8 + 4, 15, f"{self.left+span*i/8:.2f}s")
        p.setPen(QColor("#67b9aa"))
        mid = h // 2 + 10
        for i in range(w):
            a = int((self.left + i * span / w) * len(t.wave) / t.seconds)
            b = int((self.left + (i + 1) * span / w) * len(t.wave) / t.seconds)
            v = int(min(1, max(t.wave[a : max(a + 1, b)], default=0)) * (mid - 24))
            p.drawLine(i, mid - v, i, mid + v)
        p.setPen(QColor("#e4b979"))
        for j, s in enumerate(t.cues):
            p.drawLine(x(s), 20, x(s), h)
            p.drawText(x(s) + 3, 35, str(j + 1))
        p.setPen(QColor("#ffffff"))
        p.drawLine(x(pos), 0, x(pos), h)


class Studio(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OpenMix Studio 0.3.0")
        self.resize(1120, 730)
        self.setAcceptDrops(True)
        self.en = False
        self.tracks = []
        self.current = None
        self.pending = set()
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.bus = Bus(self)
        self.bus.done.connect(self.finish)
        self.player = Player()
        self.preview = Player()
        self.serial = 0
        self.pair = None
        self.pos = 0.0
        self.labels = []
        self.setStyleSheet(
            """
        QWidget {background:#1b2024;color:#d5dfde;font:10pt "Microsoft YaHei UI";}
        QPushButton {background:#2a3338;border:1px solid #394449;padding:6px 13px;border-radius:3px}
        QPushButton:hover{border-color:#73c1b0}
        QPushButton:disabled{color:#697575}
        #primary{background:#77beae;color:#101d1e;font-weight:bold}
        #brand{color:#80ccbb;font:bold 15pt "Segoe UI";padding-right:18px}
        QTableWidget,QListWidget,QPlainTextEdit{background:#151a1e;border:1px solid #30393d;alternate-background-color:#1a2025;selection-background-color:#284b48}
        QHeaderView::section{background:#252e32;border:0;padding:7px;color:#a6bab8}
        QSlider::groove:horizontal{height:4px;background:#354346}
        QSlider::handle:horizontal{background:#77beae;width:10px;margin:-5px 0}
        """
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 12)
        root.setSpacing(10)

        def row():
            layout = QHBoxLayout()
            root.addLayout(layout)
            return layout

        def btn(layout, zh, en, fn):
            b = QPushButton()
            self.labels.append((b, zh, en))
            layout.addWidget(b)
            b.clicked.connect(lambda: fn())
            return b

        bar = row()
        brand = QLabel("◩  OpenMix   /   STUDIO")
        brand.setObjectName("brand")
        bar.addWidget(brand)
        btn(bar, "＋ 导入", "＋ Import", self.pick).setObjectName("primary")
        btn(bar, "智能排序", "Auto order", self.sort)
        btn(bar, "移除", "Remove", self.remove)
        bar.addStretch()
        for ext in ("CSV", "JSON"):
            btn(bar, ext, ext, lambda e=ext: self.save(e))
        btn(bar, "English", "中文", self.language)
        self.wave = Wave(self)
        root.addWidget(self.wave)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100000)
        self.slider.valueChanged.connect(
            lambda n: (
                self.seek(n * self.current.seconds / 100000) if self.current else None
            )
        )
        root.addWidget(self.slider)
        controls = row()
        self.playbtn = btn(controls, "播放 / 暂停", "Play / Pause", self.play)
        self.playbtn.setEnabled(False)
        btn(controls, "回零", "Reset", lambda: self.seek(0))
        self.clock = QLabel()
        controls.addWidget(self.clock)
        controls.addStretch()
        btn(controls, "± 标记", "± Cue", self.cue)
        btn(controls, "下一标记", "Next cue", self.nextcue)
        btn(controls, "−", "−", lambda: self.wave.scale(0.5))
        btn(controls, "＋", "＋", lambda: self.wave.scale(2))
        self.caption = QLabel()
        root.addWidget(self.caption)
        body = QHBoxLayout()
        root.addLayout(body, 1)
        self.table = QTableWidget(0, 8)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.currentCellChanged.connect(self.select)
        body.addWidget(self.table, 4)
        self.nextlist = QListWidget()
        self.nextlist.itemDoubleClicked.connect(self.jump)
        body.addWidget(self.nextlist, 1)
        line = row()
        self.details = QLabel()
        line.addWidget(self.details, 1)
        self.listen = btn(line, "试听转场", "Preview mix", self.audition)
        self.listen.setEnabled(False)
        btn(line, "停止", "Stop", self.stop_mix)
        self.nextlist.currentRowChanged.connect(self.describe)
        self.status = QLabel()
        root.addWidget(self.status)
        self.errors = QPlainTextEdit()
        self.errors.setReadOnly(True)
        self.errors.setMaximumHeight(60)
        self.errors.hide()
        root.addWidget(self.errors)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(50)
        self.translate()

    def tr2(self, zh, en):
        return en if self.en else zh

    def language(self):
        self.en = not self.en
        self.translate()
        self.describe(self.nextlist.currentRow())

    def translate(self):
        for b, z, e in self.labels:
            b.setText(self.tr2(z, e))
            b.setMinimumWidth(
                max(b.fontMetrics().horizontalAdvance(v) for v in (z, e)) + 34
            )
        self.table.setHorizontalHeaderLabels(
            [
                self.tr2("曲目", "Track"),
                "BPM",
                self.tr2("调性", "Key"),
                "Camelot",
                "LUFS",
                "Peak dBFS",
                "s",
                self.tr2("转场", "Score"),
            ]
        )
        self.caption.setText(
            self.tr2(
                "曲库    /    深色网格为节拍，亮线每 32 拍估算乐句，金色为标记                              右侧为转场候选 · 双击选曲",
                "Library    /    Beats · Estimated 32-beat phrases · Gold cues                         Right panel · Double-click a candidate to select",
            )
        )
        self.wave.update()
        self.info()

    def info(self):
        self.status.setText(
            f"{len(self.tracks)} "
            + self.tr2("首曲目", "tracks")
            + f"     /     {len(self.pending)} "
            + self.tr2("待分析", "pending")
            + "     ·     "
            + self.tr2("本地处理", "Local processing")
        )

    def error(self, msg):
        self.errors.show()
        self.errors.appendPlainText(str(msg))

    def pick(self):
        self.add(
            QFileDialog.getOpenFileNames(
                self, "Open", "", "Audio (" + " ".join("*" + s for s in FORMATS) + ")"
            )[0]
        )

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add(u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile())
        e.acceptProposedAction()

    def add(self, paths):
        known = {t.path for t in self.tracks}
        for name in paths:
            path = Path(name)
            for f in sorted(path.iterdir()) if path.is_dir() else [path]:
                if f.suffix.lower() not in FORMATS or not f.is_file():
                    continue
                s = str(f.resolve())
                if s not in self.pending and s not in known:
                    self.pending.add(s)
                    self.pool.start(Job(self.bus, "scan", s))
        self.info()

    def finish(self, kind, path, result):
        if kind == "mix":
            if path != str(self.serial):
                return
            self.listen.setEnabled(True)
            if isinstance(result, Exception):
                self.error(result)
                return
            self.preview.audio, self.preview.rate = result
            try:
                self.preview.play()
            except Exception as e:
                self.error(e)
            return
        if kind == "scan":
            self.pending.discard(path)
            if not isinstance(result, Exception):
                self.tracks.append(result)
                self.refresh()
            self.info()
        elif not self.current or self.current.path != path:
            return
        elif not isinstance(result, Exception):
            self.player.audio, self.player.rate = result
            self.player.frame = int(self.pos * self.player.rate)
            self.playbtn.setEnabled(True)
        if isinstance(result, Exception):
            self.error(f"{path}   {result}")

    def refresh(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.tracks))
        for i, t in enumerate(self.tracks):
            for j, value in enumerate(
                [
                    Path(t.path).name,
                    t.bpm or None,
                    t.key,
                    camelot(t.key),
                    t.lufs,
                    t.peak_dbfs,
                    round(t.seconds, 2),
                    compatibility(self.tracks[i - 1], t) if i else None,
                ]
            ):
                item = QTableWidgetItem(str(value) if value is not None else "—")
                item.setToolTip(t.path)
                self.table.setItem(i, j, item)
        idx = self.tracks.index(self.current) if self.current in self.tracks else 0
        if self.tracks:
            self.table.setCurrentCell(idx, 0)
        self.table.blockSignals(False)
        self.select(idx)
        self.info()

    def select(self, i, *args):
        t = self.tracks[i] if 0 <= i < len(self.tracks) else None
        if self.current is not t:
            self.player.clear()
            self.playbtn.setEnabled(False)
            self.current = t
            self.wave.zoom = 1
            self.pos = 0
            if t:
                self.pool.start(Job(self.bus, "load", t.path), 1)
        previous = self.pair[1] if self.pair and self.pair[0] is t else None
        self.nextlist.blockSignals(True)
        self.nextlist.clear()
        self.options = []
        if t:
            self.options = shortlist(t, candidates(t, self.tracks))
            for option in self.options:
                self.nextlist.addItem(
                    f"{compatibility(t,option):5.1f}    {Path(option.path).stem}"
                )
        idx = self.options.index(previous) if previous in self.options else 0
        self.nextlist.setCurrentRow(idx)
        self.nextlist.blockSignals(False)
        if previous not in self.options:
            self.describe(self.nextlist.currentRow())
        self.tick()

    def stop_mix(self):
        self.serial += 1
        self.preview.clear()
        self.listen.setEnabled(bool(self.pair))

    def describe(self, i):
        self.stop_mix()
        self.pair = None
        self.listen.setEnabled(False)
        self.details.clear()
        if i < 0 or not self.current:
            return
        a, b = self.current, self.options[i]
        p = plan(a, b)
        if not p:
            self.details.setText(
                self.tr2(
                    "拍点或有效片段不足，或变速超过 ±8%",
                    "No usable grid or section, or speed outside ±8%",
                )
            )
            return
        self.pair = (a, b, p)
        self.listen.setEnabled(True)
        self.details.setText(
            f"A {p.out_s:.2f}s   →   B {p.in_s:.2f}s     |    {a.bpm:g} BPM    B {(p.speed-1)*100:+.2f}%    {p.shift:+d} st    |    {p.bars} "
            + self.tr2("小节", "bars")
        )

    def audition(self):
        if self.pair:
            self.player.pause()
            self.stop_mix()
            self.listen.setEnabled(False)
            self.pool.start(Job(self.bus, "mix", str(self.serial), self.pair), 2)

    def jump(self, item):
        self.table.setCurrentCell(
            self.tracks.index(self.options[self.nextlist.row(item)]), 0
        )

    def sort(self):
        self.tracks = order_tracks(self.tracks)
        self.refresh()

    def remove(self):
        if self.current:
            self.tracks.remove(self.current)
            self.refresh()

    def seek(self, s):
        if self.current:
            self.pos = max(0, min(self.current.seconds, s))
            self.player.frame = int(self.pos * self.player.rate)
            self.tick()

    def play(self):
        self.stop_mix()
        try:
            if self.player.stream and self.player.stream.active:
                self.player.pause()
            else:
                self.player.play()
        except Exception as e:
            self.error(e)

    def tick(self):
        if self.player.audio is not None:
            self.pos = self.player.frame / self.player.rate
        duration = self.current.seconds if self.current else 0
        if not self.slider.isSliderDown():
            self.slider.blockSignals(True)
            self.slider.setValue(int(100000 * self.pos / duration) if duration else 0)
            self.slider.blockSignals(False)
        self.clock.setText(
            f"{self.pos:07.2f}  /  {duration:07.2f} s     ×{self.wave.zoom:g}"
        )
        self.wave.update()

    def cue(self):
        t = self.current
        if t:
            rest = tuple(s for s in t.cues if abs(s - self.pos) > 0.08)
            t.cues = (
                tuple(sorted(rest + (round(self.pos, 4),))) if rest == t.cues else rest
            )

    def nextcue(self):
        if self.current and self.current.cues:
            c = self.current.cues
            self.seek(next((s for s in c if s > self.pos + 0.01), c[0]))

    def save(self, ext):
        if not self.tracks:
            self.error(self.tr2("请先导入音频", "Import audio first"))
            return
        name = QFileDialog.getSaveFileName(
            self, "Export", "timeline." + ext.lower(), ext + " (*." + ext.lower() + ")"
        )[0]
        if name:
            try:
                export(self.tracks, name)
                self.status.setText(name)
            except Exception as e:
                self.error(e)

    def closeEvent(self, e):
        self.stop_mix()
        self.timer.stop()
        self.pool.clear()
        self.player.clear()
        e.accept()


def run():
    smoke = "--smoke" in sys.argv

    app = QApplication(sys.argv)
    win = Studio()
    if smoke:
        win.setAttribute(Qt.WA_DontShowOnScreen)
    win.show()
    if smoke:
        src, dst = sys.argv[2:4]
        win.add([src])

        def check():
            if win.errors.isVisible():
                Path(dst + ".err").write_text(win.errors.toPlainText(), encoding="utf8")
                app.exit(1)
            elif win.player.audio is not None:
                win.language()
                win.seek(0.75)
                win.cue()
                win.wave.scale(2)
                win.layout().activate()
                win.grab().save(dst + ".png")
                export(win.tracks, dst)
                win.close()

        win.timer.timeout.connect(check)
        QTimer.singleShot(120000, lambda: app.exit(2))
    code = app.exec()
    win.pool.waitForDone()
    sys.exit(code)
