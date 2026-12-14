import math
import sqlite3
import struct
import sys
import zlib
from enum import Enum, auto
from PySide6.QtCore import Qt, QEvent, QPoint, QPointF, QRect, QRectF, Signal
from PySide6.QtGui import QImage, QPainter, QPen, QColor, QKeySequence, QPolygonF, QShortcut, QTransform
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QSpinBox, QColorDialog, QFileDialog, QMessageBox, QScrollArea, QLabel
)


class Tool(Enum):
    PEN = auto()
    ERASER = auto()
    FILL = auto()


# ---- .clip 読み込み(仕様: clip.md)--------------------------------------
TILE = 256
COLOR_BYTES, MASK_BYTES = TILE * TILE * 5, TILE * TILE  # タイルの展開後サイズ
MAX_PIXELS = 1 << 28  # 16384 x 16384
_MODE = QPainter.CompositionMode
BLEND_MODES = {  # LayerComposite -> Qt の合成モード
    0: _MODE.CompositionMode_SourceOver,
    1: _MODE.CompositionMode_Darken,
    2: _MODE.CompositionMode_Multiply,
    3: _MODE.CompositionMode_ColorBurn,
    7: _MODE.CompositionMode_Lighten,
    8: _MODE.CompositionMode_Screen,
    9: _MODE.CompositionMode_ColorDodge,
    11: _MODE.CompositionMode_Plus,
    12: _MODE.CompositionMode_Plus,  # 加算(発光)は加算で近似
    14: _MODE.CompositionMode_Overlay,
    15: _MODE.CompositionMode_SoftLight,
    16: _MODE.CompositionMode_HardLight,
    21: _MODE.CompositionMode_Difference,
    22: _MODE.CompositionMode_Exclusion,
}
CMT_SIZES = {
    "Byte": 1, "SByte": 1, "UInt16": 2, "Int16": 2, "UInt32": 4, "Int32": 4, "Single": 4,
    "Double": 8, "Float2": 8, "Float3": 12, "Double2": 16, "Double3": 24, "Quat": 16,
    "Matrix44": 64, "String": 4,
}


class ClipError(Exception):
    pass


def _be32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def _be64(b, o):
    return struct.unpack_from(">Q", b, o)[0]


class ClipReader:
    """.clip の現在フレームを1枚の QImage に合成する。対応できない要素は warnings に残す。"""

    def __init__(self, path: str):
        with open(path, "rb") as f:
            self.data = d = f.read()
        if len(d) < 64 or d[:8] != b"CSFCHUNK" or _be64(d, 8) != len(d) or d[24:32] != b"CHNKHead":
            raise ClipError("CLIP STUDIO形式のファイルではないか、壊れています")
        pos = _be64(d, 0x30)  # CHNKHead が持つ SQLite チャンクの位置
        if d[pos:pos + 8] != b"CHNKSQLi":
            raise ClipError("データベースが見つかりません")
        self.db = sqlite3.connect(":memory:")
        self.db.deserialize(d[pos + 16:pos + 16 + _be64(d, pos + 8)])
        self.db.row_factory = sqlite3.Row
        self.external = {self._text(r[0]): r[1] for r in
                         self.db.execute("select ExternalID, Offset from ExternalChunk")}
        self.layers = {r["MainId"]: dict(r) for r in self.db.execute("select * from Layer")}
        canvas = self.db.execute("select * from Canvas").fetchone()
        self.width, self.height = int(canvas["CanvasWidth"]), int(canvas["CanvasHeight"])
        self.root = canvas["CanvasRootFolder"]
        self._check_size(self.width, self.height)
        self.warnings: list[str] = []
        self._visited: set[int] = set()

    @staticmethod
    def _text(value):
        return value.decode() if isinstance(value, bytes) else value

    @staticmethod
    def _check_size(w, h):
        if w <= 0 or h <= 0 or w * h > MAX_PIXELS:
            raise ClipError(f"画像サイズが扱えません: {w}x{h}")

    # ---- 外部データ(CHNKExta)----
    def _external_data(self, eid: str) -> memoryview:
        d, off = self.data, self.external[eid]
        if d[off:off + 8] != b"CHNKExta":
            raise ClipError("外部データの位置が不正です")
        body = memoryview(d)[off + 16:off + 16 + _be64(d, off + 8)]
        id_len = _be64(body, 0)
        return body[16 + id_len:16 + id_len + _be64(body, 8 + id_len)]

    def _tiles(self, eid: str):
        """(番号, 展開後サイズ, 展開データ) を返す。空タイルは返さない。"""
        inner, i = self._external_data(eid), 0
        while i + 66 <= len(inner) and _be32(inner, i + 4) == 19:
            length = _be32(inner, i)
            index, size, w, h, flag = struct.unpack_from(">5I", inner, i + 46)
            if length < 104 or size not in (COLOR_BYTES, MASK_BYTES) or (w, h) != (TILE, TILE):
                raise ClipError("未対応のタイル形式です")
            if flag:
                end = i + 70 + _be32(inner, i + 66)
                raw = zlib.decompressobj().decompress(inner[i + 74:end], size)
                if len(raw) != size:
                    raise ClipError("タイルの展開に失敗しました")
                yield index, size, raw
            i += length

    def _offscreen(self, mipmap_id):
        """100% の (幅, 高さ, 列数, 初期値, データID)。保存されていなければ None。"""
        if not mipmap_id:
            return None
        row = self.db.execute(
            "select o.Attribute, o.BlockData from Mipmap m"
            " join MipmapInfo i on i.MainId = m.BaseMipmapInfo"
            " join Offscreen o on o.MainId = i.Offscreen"
            " where m.MainId = ? and i.ThisScale = 100", (mipmap_id,)).fetchone()
        if row is None or self._text(row[1]) not in self.external:
            return None
        attr = row[0]
        w, h, cols, rows = struct.unpack_from(">4I", attr, 38)
        self._check_size(w, h)
        if (cols, rows) != ((w + TILE - 1) // TILE, (h + TILE - 1) // TILE):
            raise ClipError("タイル数が画像サイズと合いません")
        init = attr.find("InitColor".encode("utf-16-be")) + 18
        return w, h, cols, _be32(attr, init + 4), self._text(row[1])

    def _color_image(self, mipmap_id) -> QImage | None:
        info = self._offscreen(mipmap_id)
        if info is None:
            return None
        w, h, cols, _, eid = info
        image = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        for index, size, raw in self._tiles(eid):
            if size != COLOR_BYTES:
                raise ClipError("色タイルではありません")
            bgra = bytearray(raw[MASK_BYTES:])  # B, G, R, X
            bgra[3::4] = raw[:MASK_BYTES]       # X をアルファに置き換える
            y, x = divmod(index, cols)
            painter.drawImage(x * TILE, y * TILE,
                              QImage(bgra, TILE, TILE, TILE * 4, QImage.Format.Format_ARGB32))
        painter.end()
        return image

    @staticmethod
    def _origin(layer: dict, *columns: str) -> QPoint:
        """オフスクリーンのキャンバス上の原点 = 各オフセット列の和。"""
        return QPoint(sum(layer.get(f"{c}X") or 0 for c in columns),
                      sum(layer.get(f"{c}Y") or 0 for c in columns))

    def _apply_mask(self, image: QImage, layer: dict):
        mipmap_id = layer.get("LayerLayerMaskMipmap")
        info = self._offscreen(mipmap_id)
        if info is None:
            return
        w, h, cols, init, eid = info
        stride = cols * TILE
        rows = (h + TILE - 1) // TILE
        mask = bytearray([255 if init == 1 else 0]) * (stride * rows * TILE)
        for index, size, raw in self._tiles(eid):
            y, x = divmod(index, cols)
            if size != MASK_BYTES or y >= rows:
                raise ClipError("マスクの形式が不正です")
            for line in range(TILE):
                start = (y * TILE + line) * stride + x * TILE
                mask[start:start + TILE] = raw[line * TILE:(line + 1) * TILE]
        # キャンバス全体のマスクを作る。オフスクリーンの外側は初期値のまま
        full = QImage(image.size(), QImage.Format.Format_Alpha8)
        full.fill(255 if init == 1 else 0)
        painter = QPainter(full)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.drawImage(self._origin(layer, "LayerOffset", "LayerMaskOffset", "LayerMaskOffscrOffset"),
                          QImage(mask, w, h, stride, QImage.Format.Format_Alpha8))
        painter.end()
        painter = QPainter(image)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, full)
        painter.end()

    # ---- タイムライン ----
    def _current_timeline(self):
        """AnimationCutBank.CurrentIndex 番目のタイムライン(複数ある場合)。"""
        rows = {r["MainId"]: r for r in self.db.execute("select * from TimeLine")}
        if len(rows) == 1:
            return next(iter(rows.values()))
        bank = self.db.execute("select FirstTimeLine, CurrentIndex from AnimationCutBank").fetchone()
        timeline = rows[bank["FirstTimeLine"]]
        for _ in range(bank["CurrentIndex"]):
            timeline = rows[timeline["NextTimeLine"]]
        return timeline

    def _current_cel(self, layer: dict) -> str | None:
        """アニメーションフォルダで現在フレームに表示するセル名。"""
        timeline = self._current_timeline()
        uuid = bytes.fromhex(layer["LayerUuid"].replace("-", ""))
        track_id, seen, track = timeline["FirstTrack"], set(), None
        while track_id and track_id not in seen:  # 選択中のタイムラインのトラックだけを辿る
            seen.add(track_id)
            row = self.db.execute("select * from Track where MainId = ?", (track_id,)).fetchone()
            if row["TrackKind"] == 2000 and row["LayerUuidWithTrack"] == uuid:
                track = row
                break
            track_id = row["TrackNextIndex"]
        if track is None:
            return None
        inner = self._external_data(self._text(track["TrackActionMixer"]))
        a = zlib.decompressobj().decompress(inner[4:], 1 << 26)

        def u32(o):
            return struct.unpack_from("<I", a, o)[0]

        strings, p = [], 20
        for _ in range(u32(16)):
            strings.append(a[p + 1:p + 1 + a[p]].decode())
            p += 1 + a[p]

        nodes = []  # (名前, 型, 値, 属性, 深さ)

        def read_node(p, depth):
            name, kind = strings[u32(p)], strings[u32(p + 4)]
            p += 8
            value = None
            if kind.endswith("[]"):
                count, size = u32(p), CMT_SIZES[kind[:-2]]
                value = a[p + 4:p + 4 + count * size]
                p += 4 + count * size
            elif kind != "null":
                size = CMT_SIZES[kind]
                value = a[p:p + size]
                p += size
            count = u32(p)
            attrs = [(strings[u32(p + 4 + 8 * i)], strings[u32(p + 8 + 8 * i)]) for i in range(count)]
            p += 4 + 8 * count
            children = u32(p)
            p += 4
            nodes.append((name, kind, value, attrs, depth))
            for _ in range(children):
                p = read_node(p, depth + 1)
            return p

        read_node(p, 0)
        rate = next((struct.unpack("<d", v)[0] for n, k, v, _, _ in nodes
                     if n == "Rate" and k == "Double"), 60.0)
        tick = timeline["CurrentFrame"] / timeline["FrameRate"] * rate
        for i, (name, _, _, attrs, depth) in enumerate(nodes):
            if name == "FCurve" and ("Type", "ImageCelName") in attrs:
                keys = {}
                for child in nodes[i + 1:]:
                    if child[4] <= depth:
                        break
                    keys[child[0]] = child[2]
                frames = [f for (f,) in struct.iter_unpack("<f", keys["Frame"])]
                tags = [strings[t] for (t,) in struct.iter_unpack("<I", keys["Tag"])]
                return next((t for f, t in reversed(list(zip(frames, tags))) if f <= tick + 1e-6), None)
        return None

    # ---- 合成 ----
    @staticmethod
    def _placement(info: bytes, image: QImage) -> QTransform | None:
        """ResizableImageInfo の4隅(左上, 右上, 左下, 右下)へ元画像を写す変換。"""
        v = struct.unpack_from(">8d", info, 120)
        w, h = image.width(), image.height()
        source = QPolygonF([QPointF(0, 0), QPointF(w, 0), QPointF(w, h), QPointF(0, h)])
        target = QPolygonF([QPointF(v[i], v[i + 1]) for i in (0, 2, 6, 4)])
        transform = QTransform()
        return transform if QTransform.quadToQuad(source, target, transform) else None

    def _blank(self) -> QImage:
        image = QImage(self.width, self.height, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        return image

    def _siblings(self, first):
        """兄弟レイヤーを背面から順に返す。"""
        while first:
            if first in self._visited:
                raise ClipError("レイヤー構造が循環しています")
            self._visited.add(first)
            yield self.layers[first]
            first = self.layers[first]["LayerNextIndex"]

    @staticmethod
    def _visible(layer: dict) -> bool:
        return bool(layer["LayerVisibility"] & 1)

    def _render(self, layer: dict) -> QImage | None:
        """1レイヤー(フォルダを含む)をキャンバスサイズの画像にする。不透明度は呼び出し側で掛ける。"""
        name, kind = layer["LayerName"], layer["LayerType"]
        mode = layer.get("LayerComposite") or 0
        if mode == 12:
            self.warnings.append(f"「{name}」: 加算(発光)は加算で近似")
        elif mode not in BLEND_MODES:
            self.warnings.append(f"「{name}」: この合成モードは未対応(通常で表示)")

        image = self._blank()
        painter = QPainter(image)
        try:
            if kind == 1584:  # 用紙
                rgb = [(layer.get(f"DrawColorMain{c}", 0xFFFFFFFF) or 0) >> 24 for c in ("Red", "Green", "Blue")]
                painter.fillRect(image.rect(), QColor(*rgb))
            elif layer["LayerFolder"]:
                children = self._siblings(layer["LayerFirstChildIndex"])
                if layer.get("AnimationFolder") == 1:  # 現在のセル1枚だけ
                    cel = self._current_cel(layer)
                    matches = [c for c in children if c["LayerName"] == cel]
                    if not matches:
                        self.warnings.append(f"「{name}」: 現在フレームのセルがありません")
                    children = matches[:1]
                self._draw_all(painter, children)
            elif kind in (0, 1, 2, 3):  # ビット1(値2)はレイヤーマスク付き
                pixels = self._color_image(layer.get("LayerRenderMipmap"))
                origin = self._origin(layer, "LayerOffset", "LayerRenderOffscrOffset")
                if pixels is None and layer.get("ResizableOriginalMipmap"):  # 取り込み画像
                    info = layer["ResizableImageInfo"]
                    pixels = self._color_image(layer["ResizableOriginalMipmap"])
                    if pixels is not None:
                        transform = self._placement(info, pixels)
                        if transform is None:
                            self.warnings.append(f"「{name}」: 画像の配置を解釈できません(非表示)")
                            return None
                        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                        painter.setTransform(transform)
                        origin = QPoint(0, 0)  # 配置は4隅の座標で決まる
                        if layer.get("LayerMasking") == 1:
                            self.warnings.append(f"「{name}」: マスク付きの取り込み画像は位置がずれる場合があります")
                if pixels is None:
                    reason = "テキストは描画できません" if layer.get("TextLayerString") else "画素データがありません"
                    self.warnings.append(f"「{name}」: {reason}")
                    return None
                painter.drawImage(origin, pixels)
            else:
                self.warnings.append(f"「{name}」: この種類のレイヤー({kind})は未対応(非表示)")
                return None
        finally:
            painter.end()

        if layer.get("LayerMasking") == 1:
            self._apply_mask(image, layer)
        return image

    @staticmethod
    def _blend(painter: QPainter, image: QImage, layer: dict):
        """レイヤーの合成モードと不透明度で重ねる。"""
        opacity = layer.get("LayerOpacity")
        painter.save()
        painter.setOpacity((256 if opacity is None else opacity) / 256)
        painter.setCompositionMode(BLEND_MODES.get(layer.get("LayerComposite") or 0, BLEND_MODES[0]))
        painter.drawImage(0, 0, image)
        painter.restore()

    def _draw_all(self, painter: QPainter, layers):
        """兄弟レイヤーを背面から重ねる。クリッピングレイヤーは直下の土台にまとめる。"""
        base = group = None  # 土台のレイヤーと、その上にクリッピングを重ねた画像
        for layer in layers:
            if layer.get("LayerClip") and base is not None:
                if group is not None and self._visible(layer):
                    self._clip_onto(group, layer)
                continue
            if group is not None:
                self._blend(painter, group, base)
            base, group = layer, self._render(layer) if self._visible(layer) else None
        if group is not None:
            self._blend(painter, group, base)

    def _clip_onto(self, group: QImage, layer: dict):
        image = self._render(layer)
        if image is None:
            return
        if not layer.get("LayerComposite"):  # 通常合成は土台のアルファを保ったまま重ねられる
            painter = QPainter(group)
            opacity = layer.get("LayerOpacity")
            painter.setOpacity((256 if opacity is None else opacity) / 256)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
            painter.drawImage(0, 0, image)
        else:  # 先に土台の形で切り抜いてから合成する(半透明の縁は近似)
            painter = QPainter(image)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            painter.drawImage(0, 0, group)
            painter.end()
            painter = QPainter(group)
            self._blend(painter, image, layer)
        painter.end()

    def compose(self) -> QImage:
        result = QImage(self.width, self.height, QImage.Format.Format_ARGB32_Premultiplied)
        result.fill(Qt.GlobalColor.white)
        self._visited.clear()
        painter = QPainter(result)
        try:
            self._draw_all(painter, self._siblings(self.layers[self.root]["LayerFirstChildIndex"]))
        finally:
            painter.end()
        return result


ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.02, 16.0, 1.25


class SimplePaintWidget(QWidget):
    zoom_requested = Signal(float, QPointF)  # 倍率の変化(掛け算), 中心(ウィジェット座標)
    zoom_changed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StaticContents)  # PyQt5: Qt.WA_StaticContents
        self.image = QImage(800, 600, QImage.Format.Format_ARGB32_Premultiplied)  # PyQt5: QImage.Format_ARGB32_Premultiplied
        self.image.fill(Qt.GlobalColor.white)  # PyQt5: Qt.white

        self.tool = Tool.PEN
        self.pen_color = QColor(Qt.GlobalColor.black)  # PyQt5: Qt.black
        self.pen_width = 4
        self.drawing = False
        self.last_point = QPoint()
        self.undo_stack: list[QImage] = []
        self.zoom = 1.0
        self.setFixedSize(self.image.size())

    def _save_undo_state(self):
        self.undo_stack.append(self.image.copy())
        # 20回まで。大きいキャンバスでは合計約1GBに収まる回数にする
        while len(self.undo_stack) > 1 and (
                len(self.undo_stack) > 20 or sum(i.sizeInBytes() for i in self.undo_stack) > 1 << 30):
            self.undo_stack.pop(0)

    def undo(self):
        if self.undo_stack:
            self._set_image(self.undo_stack.pop())

    def _set_image(self, image: QImage):
        self.image = image
        self._fit_widget()

    def set_zoom(self, zoom: float):
        self.zoom = min(max(zoom, ZOOM_MIN), ZOOM_MAX)
        self._fit_widget()
        self.zoom_changed.emit(self.zoom)

    def _fit_widget(self):
        self.setFixedSize(math.ceil(self.image.width() * self.zoom), math.ceil(self.image.height() * self.zoom))
        self.update()

    def _to_image(self, pos: QPointF) -> QPoint:
        return QPoint(math.floor(pos.x() / self.zoom), math.floor(pos.y() / self.zoom))

    def load_clip(self, path: str) -> list[str]:
        """.clip を読み込んでキャンバスを置き換え、警告の一覧を返す。"""
        reader = ClipReader(path)
        image = reader.compose()
        self._save_undo_state()
        self._set_image(image)
        return reader.warnings

    def clear_canvas(self):
        self._save_undo_state()
        self.image.fill(Qt.GlobalColor.white)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        z, dirty = self.zoom, event.rect().adjusted(-2, -2, 2, 2)
        # 再描画が必要な範囲に対応する画像ピクセルだけを描く
        source = QRectF(dirty.x() / z, dirty.y() / z, dirty.width() / z, dirty.height() / z)
        source = source.toAlignedRect().intersected(self.image.rect())
        if z >= 1:  # 拡大時はドットのまま
            painter.scale(z, z)
            painter.drawImage(source, self.image, source)
            return
        # 縮小時は画素を平均して、細い線が消えないようにする
        part = self.image if source == self.image.rect() else self.image.copy(source)
        small = part.scaled(max(1, round(source.width() * z)), max(1, round(source.height() * z)),
                            Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        painter.drawImage(QRectF(source.x() * z, source.y() * z, source.width() * z, source.height() * z), small)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:  # macOSでは⌘
            self.zoom_requested.emit(ZOOM_STEP ** (event.angleDelta().y() / 120), event.position())
            event.accept()
        else:
            event.ignore()  # 通常のスクロール

    def event(self, event):
        if (event.type() == QEvent.Type.NativeGesture
                and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture):  # ピンチ
            self.zoom_requested.emit(1.0 + event.value(), event.position())
            return True
        return super().event(event)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:  # PyQt5: Qt.LeftButton
            return

        pos = self._to_image(event.position())
        if not self.image.rect().contains(pos):
            return

        self._save_undo_state()

        if self.tool == Tool.FILL:
            self._flood_fill(pos, self.pen_color)
            self.update()
        else:
            self.last_point = pos
            self.drawing = True
            self._draw_line_to(pos)

    def mouseMoveEvent(self, event):
        if (event.buttons() & Qt.MouseButton.LeftButton) and self.drawing:  # PyQt5: Qt.LeftButton
            self._draw_line_to(self._to_image(event.position()))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.drawing:
            self._draw_line_to(self._to_image(event.position()))
            self.drawing = False

    def _draw_line_to(self, end_point: QPoint):
        painter = QPainter(self.image)
        # バケツ塗りで境界に隙間が出ないようアンチエイリアスはOFF（滑らかにしたい場合はTrueに）
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        color = QColor(Qt.GlobalColor.white) if self.tool == Tool.ERASER else self.pen_color
        pen = QPen(
            color,
            self.pen_width,
            Qt.PenStyle.SolidLine,    # PyQt5: Qt.SolidLine
            Qt.PenCapStyle.RoundCap,  # PyQt5: Qt.RoundCap
            Qt.PenJoinStyle.RoundJoin # PyQt5: Qt.RoundJoin
        )
        painter.setPen(pen)
        painter.drawLine(self.last_point, end_point)

        rad = (self.pen_width // 2) + 2
        area = QRect(self.last_point, end_point).normalized().adjusted(-rad, -rad, rad, rad)
        z = self.zoom
        self.update(QRectF(area.x() * z, area.y() * z, area.width() * z, area.height() * z)
                    .toAlignedRect().adjusted(-1, -1, 1, 1))
        self.last_point = end_point

    def _flood_fill(self, start_pos: QPoint, fill_color: QColor):
        """開始点と同じ色の連結領域を塗りつぶす"""
        target_color = self.image.pixelColor(start_pos)
        if target_color == fill_color:
            return

        self._fast_bfs_fill(start_pos, target_color.rgb(), fill_color.rgb())

    def _fast_bfs_fill(self, start_pos: QPoint, target_rgb: int, replacement_rgb: int):
        w, h = self.image.width(), self.image.height()
        # QImageのメモリバッファを1次元配列（uint32）として直接操作して高速化
        buf = self.image.bits().cast("I")  # 32bit unsigned int 配列
        stride = self.image.bytesPerLine() // 4

        sx, sy = start_pos.x(), start_pos.y()
        target_val = buf[sy * stride + sx]
        if target_val == replacement_rgb:
            return

        # スキャンライン法による高速塗りつぶし
        stack = [(sx, sy)]
        while stack:
            x, y = stack.pop()
            row_offset = y * stride

            # 左端を探す
            left = x
            while left > 0 and buf[row_offset + left - 1] == target_val:
                left -= 1

            # 右端を探す
            right = x
            while right < w - 1 and buf[row_offset + right + 1] == target_val:
                right += 1

            # 水平ラインを一括で塗りつぶし
            for i in range(left, right + 1):
                buf[row_offset + i] = replacement_rgb

            # 上下の行をチェック
            for ny in (y - 1, y + 1):
                if 0 <= ny < h:
                    n_offset = ny * stride
                    in_span = False
                    for nx in range(left, right + 1):
                        if buf[n_offset + nx] == target_val:
                            if not in_span:
                                stack.append((nx, ny))
                                in_span = True
                        else:
                            in_span = False


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Simple PyQt Paint")
        self.resize(830, 720)

        self.canvas = SimplePaintWidget()

        # ツールバー用のボタン類
        toolbar = QHBoxLayout()

        btn_pen = QPushButton("ペン")
        btn_pen.clicked.connect(lambda: setattr(self.canvas, "tool", Tool.PEN))

        btn_eraser = QPushButton("消しゴム")
        btn_eraser.clicked.connect(lambda: setattr(self.canvas, "tool", Tool.ERASER))

        btn_fill = QPushButton("バケツ塗り")
        btn_fill.clicked.connect(lambda: setattr(self.canvas, "tool", Tool.FILL))

        btn_color = QPushButton("色選択")
        btn_color.clicked.connect(self._choose_color)

        spin_width = QSpinBox()
        spin_width.setRange(1, 50)
        spin_width.setValue(4)
        spin_width.setPrefix("太さ: ")
        spin_width.valueChanged.connect(lambda v: setattr(self.canvas, "pen_width", v))

        btn_undo = QPushButton("元に戻す")
        btn_undo.clicked.connect(self._undo)

        btn_clear = QPushButton("全消去")
        btn_clear.clicked.connect(self.canvas.clear_canvas)

        btn_open = QPushButton("開く")
        btn_open.clicked.connect(self._choose_clip)

        for w in (btn_open, btn_pen, btn_eraser, btn_fill, btn_color, spin_width, btn_undo, btn_clear):
            toolbar.addWidget(w)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.addLayout(toolbar)
        self.scroll = QScrollArea()
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setWidget(self.canvas)
        layout.addWidget(self.scroll)

        # 拡大縮小
        zoom_bar = QHBoxLayout()
        self.zoom_label = QLabel("100%")
        zoom_bar.addStretch()
        for text, slot in (("－", lambda: self._zoom_by(1 / ZOOM_STEP)), ("＋", lambda: self._zoom_by(ZOOM_STEP)),
                           ("等倍", self._actual_size), ("全体表示", self._fit_view)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            zoom_bar.addWidget(button)
        zoom_bar.addWidget(self.zoom_label)
        layout.addLayout(zoom_bar)

        self.canvas.zoom_requested.connect(self._zoom_by)
        self.canvas.zoom_changed.connect(lambda z: self.zoom_label.setText(f"{z:.0%}"))
        for keys, slot in ((QKeySequence.StandardKey.ZoomIn, lambda: self._zoom_by(ZOOM_STEP)),
                           (QKeySequence.StandardKey.ZoomOut, lambda: self._zoom_by(1 / ZOOM_STEP)),
                           (QKeySequence("Ctrl+="), lambda: self._zoom_by(ZOOM_STEP)),
                           (QKeySequence("Ctrl+1"), self._actual_size),
                           (QKeySequence("Ctrl+0"), self._fit_view)):
            QShortcut(QKeySequence(keys), self, slot)
        self.setCentralWidget(container)

    def _zoom_by(self, factor: float, anchor: QPointF | None = None):
        """anchor(キャンバスのウィジェット座標、省略時は表示の中央)を動かさずに拡大縮小する。"""
        viewport = self.scroll.viewport()
        if anchor is None:
            anchor = QPointF(self.canvas.mapFrom(viewport, viewport.rect().center()))
        on_view = self.canvas.mapTo(viewport, anchor.toPoint())
        old = self.canvas.zoom
        self.canvas.set_zoom(old * factor)
        ratio = self.canvas.zoom / old
        self.scroll.horizontalScrollBar().setValue(round(anchor.x() * ratio - on_view.x()))
        self.scroll.verticalScrollBar().setValue(round(anchor.y() * ratio - on_view.y()))

    def _actual_size(self):
        self._zoom_by(1.0 / self.canvas.zoom)

    def _fit_zoom(self) -> float:
        area, image = self.scroll.maximumViewportSize(), self.canvas.image
        return min(area.width() / image.width(), area.height() / image.height())

    def _fit_view(self):
        self.canvas.set_zoom(self._fit_zoom())

    def _show_whole(self):
        """画像が入れ替わったとき用。全体が見える倍率にする(等倍より大きくはしない)。"""
        self.canvas.set_zoom(min(self._fit_zoom(), 1.0))

    def _undo(self):
        size = self.canvas.image.size()
        self.canvas.undo()
        if self.canvas.image.size() != size:
            self._show_whole()

    def _choose_clip(self):
        path, _ = QFileDialog.getOpenFileName(self, "clipファイルを開く", "", "CLIP STUDIO (*.clip)")
        if path:
            self.open_clip(path)

    def open_clip(self, path: str):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            warnings = self.canvas.load_clip(path)
        except Exception as e:  # 壊れたファイルや未知の形式でもアプリは落とさない
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "読み込みエラー", f"{path}\n{type(e).__name__}: {e}")
            return
        QApplication.restoreOverrideCursor()
        self._show_whole()
        if warnings:
            box = QMessageBox(QMessageBox.Icon.Warning, "読み込み", "一部は元の表示と異なる可能性があります。", parent=self)
            box.setDetailedText("\n".join(warnings))
            box.exec()

    def _choose_color(self):
        color = QColorDialog.getColor(self.canvas.pen_color, self)
        if color.isValid():
            self.canvas.pen_color = color


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    if len(sys.argv) > 1:
        win.open_clip(sys.argv[1])
    sys.exit(app.exec())  # PyQt5: app.exec_()


class ShellArcPackageEntryWin(MainWindow):
    """The window ShellArc opens. It passes parent=None, which MainWindow does not take."""

    def __init__(self, parent=None):
        super().__init__()
        self.setParent(parent, Qt.WindowType.Window)
