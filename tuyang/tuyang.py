# -*- coding: utf-8 -*-
"""tuyang · 分层图按布上色/上图（轻量 Tkinter GUI）。

用法：
    python tuyang/tuyang.py            # 开窗口
    python tuyang/tuyang.py --selftest # 无界面自检（V1/V1B 合成、导出）
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import sys
import threading
import time

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import core
import modes
import knobs as knobmod
import dyn_modes


def repo_root():
    cands = []
    try:
        cands.append(os.path.dirname(HERE))
    except NameError:
        pass
    if getattr(sys, "frozen", False):
        d = os.path.dirname(sys.executable)
        for _ in range(4):
            cands.append(d)
            d = os.path.dirname(d)
    cands.append(HERE)
    for c in cands:
        if os.path.isdir(os.path.join(c, "layer")) and os.path.isdir(os.path.join(c, "hanfu-studio")):
            return c
    raise FileNotFoundError("找不到 hanfu 仓库根（含 layer/ 与 hanfu-studio/）")


def layer_svg_path(mode_key):
    return os.path.join(repo_root(), "layer", modes.MODES[mode_key]["svg"])


def load_mode(mode_key):
    p = layer_svg_path(mode_key)
    with open(p, "r", encoding="utf-8") as fh:
        text = fh.read()
    return core.parse_layer_svg(text)


def load_image_file(path):
    """读任意图片：常见位图用 Pillow；SVG 用 Edge 渲成位图。返回 PIL Image（最长边 ≤ 1600）。"""
    ext = os.path.splitext(path)[1].lower()
    img = None
    if ext == ".svg":
        img = _svg_file_to_image(path)
    else:
        try:
            with Image.open(path) as im:
                im.load()
                img = im.copy()
        except Exception:
            if ext in (".svg",):
                img = _svg_file_to_image(path)
            else:
                raise
    if img is None:
        raise ValueError("无法读取图片：%s" % path)
    img = _shrink(img)
    return img


def _shrink(img, max_side=1600):
    w, h = img.size
    m = max(w, h)
    if m <= max_side:
        return img
    k = max_side / float(m)
    return img.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)


def _svg_file_to_image(path):
    import re
    import tempfile
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    vb = re.search(r'viewBox="\s*(-?[\d.]+)\s+(-?[\d.]+)\s+([\d.]+)\s+([\d.]+)\s*"', text)
    if vb:
        vw, vh = float(vb.group(3)), float(vb.group(4))
    else:
        vw = vh = 1.0
    W = 1024
    H = max(1, int(round(W * vh / max(vw, 1e-9))))
    tmp = os.path.join(tempfile.gettempdir(), "tuyang_img_%d.svg.png" % os.getpid())
    core.edge_render_svg(text, tmp, W, H)
    with Image.open(tmp) as im:
        out = im.copy()
    try:
        os.remove(tmp)
    except OSError:
        pass
    return out


def grab_clipboard_image():
    try:
        from PIL import ImageGrab
        data = ImageGrab.grabclipboard()
    except Exception:
        return None
    if isinstance(data, Image.Image):
        return _shrink(data)
    if isinstance(data, list) and data:
        for p in data:
            if isinstance(p, str) and os.path.exists(p):
                try:
                    return load_image_file(p)
                except Exception:
                    continue
    return None


def point_in_rings(x, y, rings):
    """偶奇规则点内测试。rings: 层 paths 的扁平环列表。"""
    inside = False
    for ring in rings:
        n = len(ring)
        j = n - 1
        for i in range(n):
            xi, yi = ring[i]
            xj, yj = ring[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-30) + xi):
                inside = not inside
            j = i
    return inside


def _screen_pick_color():
    """屏幕任意位置点一下取色（Windows GDI）；返回 '#rrggbb'，右键/Esc 取消返回 None。"""
    if os.name != "nt":
        raise RuntimeError("屏幕取色目前仅支持 Windows")
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetDC.restype = ctypes.c_void_p
    user32.GetDC.argtypes = [ctypes.c_void_p]
    user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.GetPixel.restype = ctypes.c_uint32
    gdi32.GetPixel.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]

    def down(vk):
        return (user32.GetAsyncKeyState(vk) & 0x8000) != 0

    # 等面板「吸管：屏幕」按钮松开、窗口隐藏完成
    t0 = time.time()
    while time.time() - t0 < 0.6 and down(0x01):
        time.sleep(0.01)
    time.sleep(0.10)
    while True:
        if down(0x1B) or down(0x02):          # Esc / 右键取消
            return None
        if down(0x01):                        # 左键取色
            pt = wintypes.POINT()
            if not user32.GetCursorPos(ctypes.byref(pt)):
                return None
            hdc = user32.GetDC(None)
            if not hdc:
                raise RuntimeError("GetDC 失败")
            ref = gdi32.GetPixel(hdc, pt.x, pt.y)
            user32.ReleaseDC(None, hdc)
            if ref == 0xFFFFFFFF:
                raise RuntimeError("GetPixel 失败")
            return "#%02x%02x%02x" % (ref & 0xFF, (ref >> 8) & 0xFF, (ref >> 16) & 0xFF)
        time.sleep(0.008)


def _enable_dpi_awareness():
    """屏幕取色用物理像素坐标：启动 GUI 前声明 DPI 感知（Windows）。"""
    if os.name != "nt":
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


class App:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        self.tk = tk
        self.ttk = ttk
        self.root = root
        root.title("tuyang · 分层图按布上色/上图")
        root.geometry("1500x950")

        self.mode_key = "V1"
        self.parsed = None
        self.mode = None
        self.base_mode = None
        self.base_parsed = None
        self.states = {}
        self.selected = None
        self.scale = 0.5
        self.photo = None
        self._drag = None
        self._last_compose = 0.0
        self._inc = None               # 脏区增量：当前帧对应的 parsed/mode/scale/overlay
        self._pick = None
        self._color_panel = None
        # 旋钮联动
        self.kit = None
        self.knob_vars = {}
        self.knob_defs = {}
        self.knob_scales = {}
        self.overrides = {}
        self._applied_overrides = {}
        self._knob_job = None
        self._knob_syncing = False
        self._knob_gen = 0
        self._knob_worker_running = False
        self._knob_pending = None
        self._knob_result = None
        self._knob_poll_job = None
        self._knob_cache = {}          # (mode_key, ov_tuple) -> (svg, params, resolved, canvas)
        # overlay 后台渲染（精确分辨率的标题/图例/说明由 Edge 无头渲；不阻塞界面）
        self._ov_running = False
        self._ov_pending = None
        self._ov_result = None
        self._ov_poll_job = None
        self._ov_failed = set()
        self._view_overlay_exact = True

        left = tk.Frame(root, width=290, padx=8, pady=8)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        tk.Label(left, text="分层图（版型）", anchor="w").pack(fill=tk.X)
        self.mode_var = tk.StringVar(value=self.mode_key)
        self.mode_box = ttk.Combobox(left, textvariable=self.mode_var, state="readonly",
                                     values=list(modes.MODES.keys()))
        self.mode_box.pack(fill=tk.X, pady=(2, 8))
        self.mode_box.bind("<<ComboboxSelected>>", self.on_mode_change)

        tk.Label(left, text="布（逐块选色/图，cover 毛样）", anchor="w").pack(fill=tk.X)
        self.cloth_box = tk.Listbox(left, exportselection=False, height=7)
        self.cloth_box.pack(fill=tk.X, pady=(2, 6))
        self.cloth_box.bind("<<ListboxSelect>>", self.on_select)

        btns = tk.Frame(left)
        btns.pack(fill=tk.X)
        tk.Button(btns, text="选色…", command=self.act_color).pack(side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(btns, text="选图…", command=self.act_image).pack(side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(btns, text="粘贴", command=self.act_paste).pack(side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(btns, text="清除", command=self.act_clear).pack(side=tk.LEFT, expand=True, fill=tk.X)

        btns_ori = tk.Frame(left)
        btns_ori.pack(fill=tk.X, pady=(3, 0))
        tk.Button(btns_ori, text="按经纬重置朝向", command=self.act_reset_orientation).pack(
            fill=tk.X)

        # 旋钮区（随版型；改值即调 layer 脚本重算分层图）
        head = tk.Frame(left)
        head.pack(fill=tk.X, pady=(10, 2))
        tk.Label(head, text="旋钮（联动重算分层图）", anchor="w").pack(side=tk.LEFT)
        self.knob_reset_btn = tk.Button(head, text="重置", command=self.act_reset_knobs)
        self.knob_reset_btn.pack(side=tk.RIGHT)
        self.knob_changed_lbl = tk.Label(left, text="", anchor="w", fg="#555555")
        self.knob_changed_lbl.pack(fill=tk.X)
        kwrap = tk.Frame(left)
        kwrap.pack(fill=tk.X)
        self.knob_canvas = tk.Canvas(kwrap, height=40, highlightthickness=0, width=278)
        self.knob_scroll = tk.Scrollbar(kwrap, orient=tk.VERTICAL, command=self.knob_canvas.yview)
        self.knob_canvas.configure(yscrollcommand=self.knob_scroll.set)
        self.knob_canvas.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.knob_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.knob_frame = tk.Frame(self.knob_canvas)
        self._knob_win = self.knob_canvas.create_window((0, 0), anchor="nw", window=self.knob_frame)
        self.knob_frame.bind("<Configure>", self._on_knob_frame_cfg)
        self.knob_canvas.bind("<Configure>", self._on_knob_canvas_cfg)

        self.hint = tk.Label(left, text="", justify="left", anchor="w", fg="#555555",
                             wraplength=270)
        self.hint.pack(fill=tk.X, pady=(8, 0))

        ex = tk.Frame(left)
        ex.pack(fill=tk.X, side=tk.BOTTOM)
        tk.Button(ex, text="导出 SVG…", command=self.act_export_svg).pack(side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(ex, text="导出 PNG…", command=self.act_export_png).pack(side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(left, text="全部清除", command=self.act_clear_all).pack(side=tk.BOTTOM, fill=tk.X, pady=(4, 4))

        right = tk.Frame(root)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(right, bg="#808080", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<MouseWheel>", self.on_wheel)
        self.canvas.bind("<ButtonPress-3>", self.on_rpress)
        self.canvas.bind("<B3-Motion>", self.on_rmotion)
        self.canvas.bind("<ButtonRelease-3>", self.on_rrelease)
        self.canvas.bind("<Motion>", self.on_pick_motion, add="+")
        self._rrot = None

        self.load_mode(self.mode_key)
        # 空闲时后台预热默认 4 模式的旋钮默认值（首次切过去不卡）
        self._warm_job = self.root.after(1200, self._start_kit_warmup)

    def _start_kit_warmup(self):
        self._warm_job = None

        def work():
            root = repo_root()
            for mk, m in knobmod.META.items():
                if m.get("kind") != "default":
                    continue
                try:
                    knobmod.kit(root, mk)
                except Exception:
                    pass

        threading.Thread(target=work, daemon=True).start()

    # ── 模式/列表 ────────────────────────────────────────────────────
    def load_mode(self, key):
        self.mode_key = key
        self.base_mode = modes.get(key)
        self.base_parsed = load_mode(key)
        self.mode = self.base_mode
        self.parsed = self.base_parsed
        self.states = {}
        self.selected = None
        self.overrides = {}
        self._applied_overrides = {}
        self._knob_gen += 1          # 作废在途的旧旋钮重算
        self._knob_pending = None
        if self._knob_job:
            try:
                self.root.after_cancel(self._knob_job)
            except Exception:
                pass
            self._knob_job = None
        self._setup_knobs()
        # 预览比例：按页面宽度适配 ~1150 px
        self.scale = 1150.0 / self.parsed["vbw"]
        self.canvas.delete("all")
        self._compose(full=True)
        self._fill_cloth_list(reset=True)
        self.refresh_hint()

    def _fill_cloth_list(self, reset=False, keep_selected=False):
        prev = self.selected
        cloths = self.mode["cloths"]
        self.cloth_box.delete(0, "end")
        for c in cloths:
            self.cloth_box.insert("end", "　" + c["name"])
        if reset or not cloths:
            idx = 0
        else:
            ids = [c["id"] for c in cloths]
            target = prev if (keep_selected and prev in ids) else ids[0]
            idx = ids.index(target)
        self.cloth_box.selection_clear(0, "end")
        self.cloth_box.selection_set(idx)
        self.cloth_box.see(idx)
        self.selected = cloths[idx]["id"] if cloths else None

    # ── 旋钮（联动重算）───────────────────────────────────────────────
    def _on_knob_frame_cfg(self, _ev=None):
        req = max(1, self.knob_frame.winfo_reqheight())
        self.knob_canvas.configure(height=min(req, 300), scrollregion=(0, 0, 280, req))

    def _on_knob_canvas_cfg(self, ev):
        try:
            self.knob_canvas.itemconfigure(self._knob_win, width=max(1, ev.width))
        except Exception:
            pass

    def _knob_wheel(self, ev):
        req = self.knob_frame.winfo_reqheight()
        if req > 300:
            self.knob_canvas.yview_scroll(int(-1 * (ev.delta / 120.0)), "units")

    def _setup_knobs(self):
        tk, ttk = self.tk, self.ttk
        for w in self.knob_frame.winfo_children():
            w.destroy()
        self.kit = None
        self.knob_vars = {}
        self.knob_defs = {}
        self.knob_scales = {}
        try:
            self.hint.config(text="读取旋钮…")
            self.root.update_idletasks()
        except Exception:
            pass
        try:
            self.kit = knobmod.kit(repo_root(), self.mode_key)
        except Exception as e:
            tk.Label(self.knob_frame, text="旋钮不可用：%s" % e, anchor="w", fg="#aa3333",
                     wraplength=260, justify="left").pack(fill=tk.X)
            self.knob_reset_btn.config(state="disabled")
            self.knob_changed_lbl.config(text="")
            self.knob_canvas.yview_moveto(0)
            return
        knobs = self.kit["knobs"]
        base = self.kit["base"]
        if not knobs:
            tk.Label(self.knob_frame, text="这个版型没有可调旋钮", anchor="w", fg="#777777").pack(fill=tk.X)
            self.knob_reset_btn.config(state="disabled")
            self.knob_changed_lbl.config(text="")
            self.knob_canvas.yview_moveto(0)
            return
        for k in knobs:
            key = k["key"]
            self.knob_defs[key] = k
            v0 = min(max(float(base.get(key, 0.0)), k["min"]), k["max"])
            var = tk.DoubleVar(value=v0)
            self.knob_vars[key] = var
            row = tk.Frame(self.knob_frame)
            row.pack(fill=tk.X, pady=(3, 0))
            top = tk.Frame(row)
            top.pack(fill=tk.X)
            lab = k.get("label") or key
            if k.get("unit"):
                lab += " %s" % k["unit"]
            lb = tk.Label(top, text=lab, anchor="w", font=("", 9))
            lb.pack(side=tk.LEFT)
            ent = tk.Entry(top, textvariable=var, width=8, justify="right")
            ent.pack(side=tk.RIGHT)
            ent.bind("<Return>", lambda e, kk=key: self._on_knob_entry(kk))
            ent.bind("<FocusOut>", lambda e, kk=key: self._on_knob_entry(kk))
            for wdg in (top, row, lb):
                wdg.bind("<MouseWheel>", self._knob_wheel)
            sc = ttk.Scale(row, from_=k["min"], to=k["max"], variable=var,
                           command=lambda v, kk=key: self._on_knob_scale(kk, v))
            sc.pack(fill=tk.X)
            self.knob_scales[key] = sc
        self.knob_frame.update_idletasks()
        self._on_knob_frame_cfg()
        self.knob_canvas.yview_moveto(0)
        self._update_knob_status()

    def _knob_status(self):
        n = len(self._collect_overrides())
        try:
            if not n:
                txt = "＝版型默认值"
            elif self._knob_worker_running or self._knob_pending is not None:
                txt = "已改 %d 项（重算中…）" % n
            else:
                txt = "已改 %d 项" % n
            self.knob_changed_lbl.config(text=txt)
            self.knob_reset_btn.config(state=("normal" if n else "disabled"))
        except Exception:
            pass

    def _update_knob_status(self):
        self._knob_status()

    def _collect_overrides(self):
        if not self.kit:
            return {}
        out = {}
        base = self.kit["base"]
        for key, var in self.knob_vars.items():
            try:
                v = float(var.get())
            except Exception:
                continue
            b = float(base.get(key, 0.0))
            if abs(v - b) > 1e-6:
                out[key] = v
        return out

    def _clamp_knob(self, key, v):
        k = self.knob_defs[key]
        step = float(k["step"] or 1.0)
        if step > 0:
            v = round(float(v) / step) * step
        return min(max(float(v), float(k["min"])), float(k["max"]))

    def _on_knob_scale(self, key, val):
        if self._knob_syncing:
            return
        v = self._clamp_knob(key, val)
        var = self.knob_vars.get(key)
        if var is None:
            return
        if abs(float(var.get()) - v) > 1e-9:
            self._knob_syncing = True
            try:
                var.set(v)
            finally:
                self._knob_syncing = False
        self._update_knob_status()
        self._schedule_knobs()

    def _on_knob_entry(self, key):
        if self._knob_syncing:
            return
        var = self.knob_vars.get(key)
        if var is None:
            return
        try:
            raw = float(var.get())
        except Exception:
            self._restore_knobs(self._applied_overrides)
            return
        v = self._clamp_knob(key, raw)
        self._knob_syncing = True
        try:
            var.set(v)
        finally:
            self._knob_syncing = False
        self._update_knob_status()
        self._schedule_knobs()

    def _schedule_knobs(self):
        if self._knob_job:
            try:
                self.root.after_cancel(self._knob_job)
            except Exception:
                pass
        self._knob_job = self.root.after(300, self._apply_knobs)
        self.hint.config(text="旋钮改动，等待重算分层图…")

    def _restore_knobs(self, overrides):
        if not self.kit:
            return
        self._knob_syncing = True
        try:
            for key, var in self.knob_vars.items():
                if key in overrides:
                    v = float(overrides[key])
                else:
                    v = float(self.kit["base"].get(key, 0.0))
                k = self.knob_defs[key]
                var.set(min(max(v, k["min"]), k["max"]))
        finally:
            self._knob_syncing = False
        self._update_knob_status()

    def act_reset_knobs(self):
        if not self.kit:
            return
        if self._knob_job:
            try:
                self.root.after_cancel(self._knob_job)
            except Exception:
                pass
            self._knob_job = None
        self._restore_knobs({})
        self._apply_knobs()

    def _apply_knobs(self):
        self._knob_job = None
        if not self.kit:
            return
        ov = self._collect_overrides()
        if ov == self._applied_overrides:
            # 已回到当前已应用的值：作废在途/排队的重算，界面保持当前结果
            self.overrides = ov
            self._knob_gen += 1
            self._knob_pending = None
            self._update_knob_status()
            self.refresh_hint()
            return
        self.overrides = ov
        self._knob_gen += 1
        gen = self._knob_gen
        self._knob_pending = None
        if not ov:
            self._commit_layout({}, self.base_mode, self.base_parsed)
            return
        self._launch_or_apply(gen, ov)

    def _launch_or_apply(self, gen, ov):
        ckey = (self.mode_key, tuple(sorted((k, float(v)) for k, v in ov.items())))
        cached = self._knob_cache.get(ckey)
        if cached is not None:
            self._handle_knob_result(gen, ov, True, cached)
            return
        if self._knob_worker_running:
            self._knob_pending = (gen, ov)
            self.hint.config(text="旋钮改动排队，等待重算分层图…")
            self._update_knob_status()
            return
        self._start_knob_worker(gen, ov, ckey)

    def _start_knob_worker(self, gen, ov, ckey):
        self._knob_worker_running = True
        self._knob_result = None
        self._knob_pending = None
        mode_key = self.mode_key
        root_dir = repo_root()
        self.hint.config(text="按旋钮重算分层图…（后台，不卡界面）")
        self._update_knob_status()
        self.root.update_idletasks()

        def work():
            try:
                payload = knobmod.regenerate(root_dir, mode_key, ov)
                svg, params, resolved, canvas = payload
                parsed = core.parse_layer_svg(svg)
                cloths = dyn_modes.rebuild_cloths(mode_key, parsed, params, resolved)
                self._knob_result = (gen, mode_key, ov, ckey, True,
                                     (svg, params, resolved, canvas, parsed, cloths))
            except Exception as e:      # 交给主线程弹窗/回滚
                self._knob_result = (gen, mode_key, ov, ckey, False, e)

        threading.Thread(target=work, daemon=True).start()
        if self._knob_poll_job:
            try:
                self.root.after_cancel(self._knob_poll_job)
            except Exception:
                pass
        self._knob_poll_job = self.root.after(30, self._poll_knob_result)

    def _poll_knob_result(self):
        self._knob_poll_job = None
        res = self._knob_result
        if res is None:
            self._knob_poll_job = self.root.after(30, self._poll_knob_result)
            return
        self._knob_result = None
        self._knob_worker_running = False
        gen, mode_key, ov, ckey, ok, payload = res
        if ok:
            self._knob_cache[ckey] = payload[:4]
            while len(self._knob_cache) > 12:
                self._knob_cache.pop(next(iter(self._knob_cache)))
        if gen == self._knob_gen and mode_key == self.mode_key:
            self._handle_knob_result(gen, ov, ok, payload)
        else:
            # 过期结果（旋钮又改 / 重置 / 切了模式）：丢弃
            self._update_knob_status()
            if self._knob_pending is None:
                self.refresh_hint()
        # 处理排队中的下一次请求
        if self._knob_pending is not None:
            pgen, pov = self._knob_pending
            self._knob_pending = None
            if pgen == self._knob_gen:
                self._launch_or_apply(pgen, pov)
            else:
                self._update_knob_status()

    def _handle_knob_result(self, gen, ov, ok, payload):
        if not ok:
            from tkinter import messagebox
            messagebox.showerror("tuyang", "旋钮重算失败：%s" % payload)
            self._restore_knobs(self._applied_overrides)
            self.overrides = dict(self._applied_overrides)
            self._update_knob_status()
            self.refresh_hint()
            return
        try:
            if len(payload) == 6:
                _svg, _params, _resolved, _canvas, parsed, cloths = payload
            else:
                svg, params, resolved, canvas = payload
                parsed = core.parse_layer_svg(svg)
                cloths = dyn_modes.rebuild_cloths(self.mode_key, parsed, params, resolved)
            mode = dict(self.base_mode)
            mode["cloths"] = cloths
        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("tuyang", "旋钮重算结果解析失败：%s" % e)
            self._restore_knobs(self._applied_overrides)
            self.overrides = dict(self._applied_overrides)
            self._update_knob_status()
            self.refresh_hint()
            return
        self._commit_layout(ov, mode, parsed)

    def _commit_layout(self, ov, mode, parsed):
        self.mode = mode
        self.parsed = parsed
        self._applied_overrides = dict(ov)
        self.overrides = dict(ov)
        self.scale = 1150.0 / self.parsed["vbw"]
        self.canvas.delete("all")
        self._fill_cloth_list(keep_selected=True)
        self._compose(full=True)
        self._update_knob_status()
        self.refresh_hint()

    def on_mode_change(self, _ev=None):
        k = self.mode_var.get()
        if k in modes.MODES:
            self.load_mode(k)

    def on_select(self, _ev=None):
        sel = self.cloth_box.curselection()
        if sel:
            self.selected = self.mode["cloths"][sel[0]]["id"]
            self.refresh_hint()

    def cloth(self, cid=None):
        cid = cid or self.selected
        for c in self.mode["cloths"]:
            if c["id"] == cid:
                return c
        return None

    def refresh_hint(self):
        if self.parsed is None:
            return
        c = self.cloth(self.selected)
        if c is None:
            self.hint.config(text="")
            return
        st = self.states.get(c["id"])
        if not st:
            s = "原色（未改）"
        elif st.get("img") is not None:
            s = "图片（按经纬朝向；可拖/滚轮缩放/Shift+滚轮或右键旋转）"
        else:
            s = "纯色 %s" % st.get("color")
        self.hint.config(text="当前：%s　%.0f×%.0f mm 毛样\n%s\n画布：拖=移动，滚轮=缩放，Shift+滚轮/右键拖=旋转"
                         % (c["name"], c["w"], c["h"], s))

    # ── 合成/显示 ────────────────────────────────────────────────────
    def _view_px_size(self, parsed=None, scale=None):
        parsed = parsed or self.parsed
        scale = self.scale if scale is None else scale
        W = max(1, int(round(parsed["vbw"] * scale)))
        H = max(1, int(round(parsed["vbh"] * scale)))
        return W, H

    def _request_overlay(self, parsed, slug, W, H):
        """后台渲染精确分辨率的 overlay（标题/图例/说明）；完成后主线程补精确帧。"""
        svg, _h, exact_path = core._overlay_info(slug, parsed, W, H)
        task = (parsed, slug, W, H)
        if self._ov_running:
            self._ov_pending = task
            return
        self._ov_running = True
        self._ov_result = None

        def work():
            try:
                core.edge_render_svg(svg, exact_path, W, H)
                self._ov_result = (task, None)
            except Exception as e:
                self._ov_result = (task, e)

        threading.Thread(target=work, daemon=True).start()
        if self._ov_poll_job:
            try:
                self.root.after_cancel(self._ov_poll_job)
            except Exception:
                pass
        self._ov_poll_job = self.root.after(30, self._poll_overlay)

    def _poll_overlay(self):
        self._ov_poll_job = None
        res = self._ov_result
        if res is None:
            self._ov_poll_job = self.root.after(30, self._poll_overlay)
            return
        self._ov_result = None
        self._ov_running = False
        task, err = res
        parsed_t, slug_t, W_t, H_t = task
        if err is not None:
            h = core._pcache(parsed_t).get("overlay_hash")
            self._ov_failed.add((slug_t, h, W_t, H_t))
        else:
            slug = self.mode["slug"]
            parsed = self.parsed
            W, H = self._view_px_size()
            status, _, _ = core.overlay_status(slug, parsed, W, H, reuse_larger=False)
            if status == "exact" and not self._view_overlay_exact:
                self._compose(full=True)
        if self._ov_pending is not None:
            t = self._ov_pending
            self._ov_pending = None
            self._request_overlay(*t)

    def _compose(self, full=True):
        parsed = self.parsed
        mode = self.mode
        slug = mode["slug"]
        W, H = self._view_px_size(parsed)
        status, _path, _svg = core.overlay_status(slug, parsed, W, H, reuse_larger=False)
        if status == "exact":
            img = core.compose(slug, parsed, mode, self.states, self.scale, overlay=True)
            self._view_overlay_exact = True
            ov_kind = "exact"
        else:
            st2, _, _ = core.overlay_status(slug, parsed, W, H, reuse_larger=True)
            if st2 == "larger":
                # 临时用更大缓存缩图的 overlay，后台补精确分辨率
                img = core.compose(slug, parsed, mode, self.states, self.scale,
                                   overlay=True, overlay_reuse=True)
                ov_kind = "reuse"
            else:
                # 精确 overlay 还没渲：先出无标题/图例的即时帧，后台渲完再补精确帧
                img = core.compose(slug, parsed, mode, self.states, self.scale, overlay=False)
                ov_kind = "none"
            self._view_overlay_exact = False
            h = core._pcache(parsed).get("overlay_hash")
            if (slug, h, W, H) not in self._ov_failed:
                self._request_overlay(parsed, slug, W, H)
        self._last_compose = time.time()
        # 显示：等比缩到 canvas 宽度内
        from PIL import ImageTk
        self._cur_pil = img
        self.photo = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self.canvas.config(scrollregion=(0, 0, img.size[0], img.size[1]))
        # 之后布状态只改脏区：记录这帧是哪个 parsed/mode/scale、用的哪种 overlay
        self._inc = dict(parsed=parsed, mode=mode, scale=self.scale, W=W, H=H,
                         overlay=ov_kind)

    def _update_regions(self, cids):
        """布状态改动后只重算这些布的可见 bbox，贴回 _cur_pil 与 PhotoImage 的同一块。

        成功（含该布不可见＝无需改）返回 True；没有可用增量帧返回 False，调用方走 _compose()。
        成本 ∝ 脏区面积 × 与脏区相交的层/布，不随整页面积、总布数增长。
        """
        inc = self._inc
        if (inc is None or inc["parsed"] is not self.parsed or inc["mode"] is not self.mode
                or inc["scale"] != self.scale or self.photo is None):
            return False
        W, H = self._cur_pil.size
        if (W, H) != (inc["W"], inc["H"]):
            return False
        box = None
        for cid in cids:
            b = core.cloth_dirty_box(self.parsed, self.mode, cid, self.scale)
            if b is None:
                continue
            if box is None:
                box = b
            else:
                box = (min(box[0], b[0]), min(box[1], b[1]),
                       max(box[2], b[2]), max(box[3], b[3]))
        if box is None:
            return True
        kind = inc["overlay"]
        region = core.compose_region(self.mode["slug"], self.parsed, self.mode, self.states,
                                     self.scale, box, overlay=(kind != "none"),
                                     overlay_reuse=(kind == "reuse"))
        self._cur_pil.paste(region, (box[0], box[1]))
        # Tk PhotoImage 原地 copy 一小块；canvas 上的 image item 仍是同一个 photo。
        from PIL import ImageTk
        tmp = ImageTk.PhotoImage(region)
        self.photo.tk.call(self.photo, "copy", tmp, "-from", 0, 0,
                           box[2] - box[0], box[3] - box[1], "-to", box[0], box[1])
        return True

    def _recompose_fast(self):
        """拖动/缩放/旋转中：只重算当前布的脏区并局部刷新（全分辨率，逐像素一致）。

        增量帧不可用时退回旧的低分辨率整页快速帧（并作废 _inc）。
        """
        now = time.time()
        if now - getattr(self, "_fast_last", 0.0) < 0.022:
            return
        self._fast_last = now
        if self.selected and self._update_regions([self.selected]):
            return
        parsed = self.parsed
        mode = self.mode
        slug = mode["slug"]
        fast_scale = self.scale * 0.62
        W, H = self._view_px_size(parsed, fast_scale)
        st, _, _ = core.overlay_status(slug, parsed, W, H, reuse_larger=True)
        if st == "none":
            img = core.compose(slug, parsed, mode, self.states, fast_scale, overlay=False)
        else:
            img = core.compose(slug, parsed, mode, self.states, fast_scale,
                               overlay=True, overlay_reuse=True)
        from PIL import ImageTk
        W = self._cur_pil.size[0]
        H = self._cur_pil.size[1]
        disp = img.resize((W, H), Image.BILINEAR)
        self.photo = ImageTk.PhotoImage(disp)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self.photo)
        self._inc = None

    # ── 布状态操作 ───────────────────────────────────────────────────
    def ensure_state(self, cid):
        c = self.cloth(cid)
        st = self.states.get(cid)
        if st is None:
            st = dict(color=None, img=None, cu=0.0, cv=0.0, wmm=1.0, hmm=1.0, rot=0.0,
                      flip=False)
            self.states[cid] = st
        st.setdefault("flip", False)
        return c, st

    def set_color(self, cid, color):
        c, st = self.ensure_state(cid)
        st["img"] = None
        st["color"] = color
        if not self._update_regions([cid]):
            self._compose()

    def set_image(self, cid, img):
        c, st = self.ensure_state(cid)
        st["color"] = None
        st["img"] = img
        st["cu"], st["cv"], st["wmm"], st["hmm"], st["rot"], st["flip"] = \
            core.default_placement(c, img)
        if not self._update_regions([cid]):
            self._compose()
        self.refresh_hint()

    def act_reset_orientation(self):
        """当前布图片按经纬重置朝向（并重新 cover 整块布面）。"""
        if not self.selected:
            return
        c = self.cloth(self.selected)
        st = self.states.get(self.selected)
        if not c or not st or st.get("img") is None:
            self.refresh_hint()
            return
        st["cu"], st["cv"], st["wmm"], st["hmm"], st["rot"], st["flip"] = \
            core.default_placement(c, st["img"])
        if not self._update_regions([self.selected]):
            self._compose()
        self.refresh_hint()

    PALETTE = (
        "#ffffff", "#e6e6e6", "#bfbfbf", "#999999", "#737373", "#4d4d4d", "#262626", "#000000",
        "#fbe5d6", "#f8cbad", "#f4b084", "#ed7d31", "#e53935", "#c00000", "#843c0c", "#5b2c1a",
        "#fff2cc", "#ffe699", "#ffd600", "#a9d08e", "#70ad47", "#43a047", "#385723", "#1b5e20",
        "#ddebf7", "#bdd7ee", "#9bc2e6", "#5b9bd5", "#1e88e5", "#1f4e79", "#00acc1", "#006064",
        "#e4dfec", "#ccc1da", "#b4a7d6", "#8e7cc3", "#8e24aa", "#5b4b8a", "#c8b99c", "#7a5c3e",
    )

    def _valid_hex(self, s):
        s = (s or "").strip()
        if not s.startswith("#"):
            s = "#" + s
        if len(s) == 4:
            s = "#" + "".join(ch * 2 for ch in s[1:])
        if len(s) != 7:
            return None
        try:
            int(s[1:], 16)
        except ValueError:
            return None
        return s.lower()

    def _set_panel_color(self, hexs):
        p = self._color_panel
        if not p:
            return
        try:
            p["hex"].set(hexs)
            p["swatch"].config(bg=hexs)
        except Exception:
            pass

    def _close_color_panel(self):
        p = self._color_panel
        self._color_panel = None
        if p:
            try:
                p["win"].destroy()
            except Exception:
                pass

    def _panel_confirm(self):
        p = self._color_panel
        if not p:
            return
        hexs = self._valid_hex(p["hex"].get())
        if not hexs:
            try:
                p["win"].bell()
            except Exception:
                pass
            return
        if self.selected:
            self._close_color_panel()
            self.set_color(self.selected, hexs)
            self.refresh_hint()
        else:
            self._close_color_panel()

    def act_color(self):
        """选色面板：色板＋hex＋吸管（画布/屏幕）＋更多颜色。"""
        if not self.selected:
            return
        c = self.cloth(self.selected)
        if not c:
            return
        if self._pick:
            return
        self._close_color_panel()
        st = self.states.get(self.selected) or {}
        init = self._valid_hex(st.get("color") or "") or "#cfe5b5"
        tk = self.tk
        top = tk.Toplevel(self.root)
        top.title("选色 · %s" % c["name"])
        top.transient(self.root)
        top.resizable(False, False)
        top.protocol("WM_DELETE_WINDOW", self._close_color_panel)
        body = tk.Frame(top, padx=12, pady=10)
        body.pack()

        cur = tk.StringVar(value=init)
        sw = tk.Label(body, text="", width=8, height=2, bg=init, relief="solid", bd=1)
        sw.grid(row=0, column=0, sticky="w")
        ent = tk.Entry(body, textvariable=cur, width=10, font=("Consolas", 10))
        ent.grid(row=0, column=1, padx=(6, 0), sticky="w")
        panel = dict(win=top, hex=cur, swatch=sw, entry=ent)
        self._color_panel = panel

        def on_hex(*_a):
            h = self._valid_hex(cur.get())
            if h:
                try:
                    sw.config(bg=h)
                except Exception:
                    pass
        cur.trace_add("write", on_hex)
        ent.bind("<Return>", lambda _e: self._panel_confirm())

        pal = tk.Frame(body)
        pal.grid(row=1, column=0, columnspan=2, pady=(8, 6), sticky="w")
        for i, col in enumerate(self.PALETTE):
            r, cc = divmod(i, 8)
            cell = tk.Frame(pal, width=22, height=20, bg=col, relief="solid", bd=1,
                            cursor="hand2")
            cell.grid(row=r, column=cc, padx=1, pady=1)
            cell.pack_propagate(False)
            cell.bind("<Button-1>", lambda _e, h=col: self._set_panel_color(h))

        row1 = tk.Frame(body)
        row1.grid(row=2, column=0, columnspan=2, sticky="ew")
        tk.Button(row1, text="吸管：画布", command=lambda: self._pick_begin("canvas")).pack(
            side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(row1, text="吸管：屏幕", command=lambda: self._pick_begin("screen")).pack(
            side=tk.LEFT, expand=True, fill=tk.X)
        row2 = tk.Frame(body)
        row2.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        tk.Button(row2, text="更多颜色…", command=self._panel_more).pack(
            side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(row2, text="取消", command=self._close_color_panel).pack(
            side=tk.LEFT, expand=True, fill=tk.X)
        tk.Button(row2, text="确定", command=self._panel_confirm).pack(
            side=tk.LEFT, expand=True, fill=tk.X)
        try:
            top.update_idletasks()
            x = self.root.winfo_rootx() + 320
            y = self.root.winfo_rooty() + 60
            top.geometry("+%d+%d" % (x, y))
        except Exception:
            pass

    def _panel_more(self):
        from tkinter import colorchooser
        p = self._color_panel
        if not p:
            return
        cur = self._valid_hex(p["hex"].get()) or "#cfe5b5"
        _rgb, hexs = colorchooser.askcolor(color=cur, parent=p["win"], title="更多颜色")
        if hexs:
            self._set_panel_color(hexs)

    # ── 吸色器 ────────────────────────────────────────────────────────
    def _canvas_color_at(self, ev):
        pil = getattr(self, "_cur_pil", None)
        if pil is None:
            return None
        cx = int(round(self.canvas.canvasx(ev.x)))
        cy = int(round(self.canvas.canvasy(ev.y)))
        W, H = pil.size
        if cx < 0 or cy < 0 or cx >= W or cy >= H:
            return None
        rgb = pil if pil.mode == "RGB" else pil.convert("RGB")
        r, g, b = rgb.getpixel((cx, cy))
        return "#%02x%02x%02x" % (r, g, b)

    def on_pick_motion(self, ev):
        pick = self._pick
        if not pick or pick.get("src") != "canvas":
            return
        col = self._canvas_color_at(ev)
        if not col:
            return
        cx, cy = self.canvas.canvasx(ev.x), self.canvas.canvasy(ev.y)
        x, y = cx + 14, cy + 14
        self.canvas.delete("pickhud")
        self.canvas.create_rectangle(x, y, x + 36, y + 24, fill=col, outline="#222",
                                     tags="pickhud")
        self.canvas.create_rectangle(x + 40, y, x + 128, y + 24, fill="#ffffff",
                                     outline="#888", tags="pickhud")
        self.canvas.create_text(x + 84, y + 12, text=col, font=("Consolas", 9),
                                fill="#111", tags="pickhud")

    def _pick_begin(self, src):
        p = self._color_panel
        if not p or not self.selected or self._pick:
            return
        self._pick = {"src": src, "panel": p}
        if src == "canvas":
            try:
                p["win"].withdraw()
            except Exception:
                pass
            self._pick["cursor"] = self.canvas.cget("cursor")
            self.canvas.config(cursor="crosshair")
            self._pick["esc_id"] = self.root.bind("<Escape>", self._pick_on_esc, add="+")
            self.hint.config(text="吸色（画布）：左键点一下取色；右键或 Esc 取消")
            return
        # 屏幕取色：先藏起窗口，等窗口消失后再进屏幕采样
        try:
            p["win"].withdraw()
            self.root.withdraw()
            self.root.update()
        except Exception:
            pass
        self.root.after(80, self._pick_screen_run)

    def _pick_screen_run(self):
        pick = self._pick
        if not pick or pick.get("src") != "screen":
            return
        color = None
        try:
            color = _screen_pick_color()
        except Exception as e:
            from tkinter import messagebox
            self.root.deiconify()
            self._pick = None
            self.root.update()
            messagebox.showerror("tuyang", "屏幕取色失败：%s" % e)
            if pick["panel"].get("win") is not None:
                try:
                    pick["panel"]["win"].deiconify()
                except Exception:
                    pass
            self.refresh_hint()
            return
        self.root.deiconify()
        try:
            self.root.lift()
        except Exception:
            pass
        if color:
            self._pick_commit(color)
        else:
            self._pick_cancel(restore_root=False)

    def _pick_on_esc(self, _ev=None):
        if self._pick:
            self._pick_cancel()

    def _pick_cleanup(self, pick):
        if pick.get("src") == "canvas":
            try:
                self.canvas.config(cursor=pick.get("cursor") or "")
            except Exception:
                pass
            eid = pick.get("esc_id")
            if eid:
                try:
                    self.root.unbind("<Escape>", eid)
                except Exception:
                    pass
            try:
                self.canvas.delete("pickhud")
            except Exception:
                pass

    def _pick_commit(self, color):
        pick = self._pick
        if not pick:
            return
        self._pick = None
        self._pick_cleanup(pick)
        try:
            pick["panel"]["win"].destroy()
        except Exception:
            pass
        self._color_panel = None
        if self.selected:
            self.set_color(self.selected, color)
            self.refresh_hint()

    def _pick_cancel(self, restore_root=True):
        pick = self._pick
        if not pick:
            return
        self._pick = None
        self._pick_cleanup(pick)
        if restore_root:
            try:
                self.root.deiconify()
            except Exception:
                pass
        win = pick["panel"].get("win")
        if win is not None:
            try:
                win.deiconify()
                win.lift()
            except Exception:
                pass
        self.refresh_hint()

    def act_image(self):
        from tkinter import filedialog
        if not self.selected:
            return
        p = filedialog.askopenfilename(
            title="给「%s」选图" % self.cloth(self.selected)["name"],
            filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.bmp *.gif *.svg"), ("所有文件", "*.*")])
        if not p:
            return
        try:
            img = load_image_file(p)
        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("tuyang", "读图失败：%s" % e)
            return
        self.set_image(self.selected, img)

    def act_paste(self):
        if not self.selected:
            return
        img = grab_clipboard_image()
        if img is None:
            from tkinter import messagebox
            messagebox.showinfo("tuyang", "剪贴板里没有图片")
            return
        self.set_image(self.selected, img)

    def act_clear(self):
        if not self.selected:
            return
        cid = self.selected
        self.states.pop(cid, None)
        if not self._update_regions([cid]):
            self._compose()
        self.refresh_hint()

    def act_clear_all(self):
        self.states = {}
        self._compose()
        self.refresh_hint()

    # ── 交互 ─────────────────────────────────────────────────────────
    def _page_at(self, ev):
        cx = self.canvas.canvasx(ev.x)
        cy = self.canvas.canvasy(ev.y)
        return (self.parsed["vbx"] + cx / self.scale, self.parsed["vby"] + cy / self.scale)

    def _occ_at(self, cloth, px, py):
        for occ in cloth["occurrences"]:
            for ly in self.parsed["layers"]:
                if ly["key"] == occ["layer"]:
                    allrings = [r for rings in ly["paths"] for r in rings]
                    if point_in_rings(px, py, allrings):
                        return occ
        return cloth["occurrences"][0]

    def _lin_inv(self, occ):
        a, b, c, d, e, f = occ["affine"]
        det = a * d - b * c
        return (d / det, -b / det, -c / det, a / det)

    def on_press(self, ev):
        if self._pick and self._pick.get("src") == "canvas":
            col = self._canvas_color_at(ev)
            if col:
                self._pick_commit(col)
            return
        c = self.cloth()
        if not c or self.selected not in self.states:
            return
        st = self.states[self.selected]
        if st.get("img") is None:
            return
        px, py = self._page_at(ev)
        occ = self._occ_at(c, px, py)
        self._drag = dict(px=px, py=py, occ=occ)
        self.hint.config(text="拖动中…")

    def on_motion(self, ev):
        if self._pick or not self._drag:
            return
        c = self.cloth()
        st = self.states[self.selected]
        px, py = self._page_at(ev)
        dx, dy = px - self._drag["px"], py - self._drag["py"]
        ia, ib, ic, id_ = self._lin_inv(self._drag["occ"])
        st["cu"] += ia * dx + ib * dy
        st["cv"] += ic * dx + id_ * dy
        self._drag["px"], self._drag["py"] = px, py
        self._recompose_fast()

    def on_release(self, _ev):
        if self._pick:
            return
        if self._drag:
            self._drag = None
            self._compose()
            self.refresh_hint()

    def on_wheel(self, ev):
        if self._pick:
            return
        c = self.cloth()
        if not c or self.selected not in self.states:
            return
        st = self.states[self.selected]
        if st.get("img") is None:
            return
        px, py = self._page_at(ev)
        occ = self._occ_at(c, px, py)
        u, v = core.page_to_cloth(occ, px, py)
        steps = (ev.delta / 120.0) if ev.delta else 0.0
        if ev.state & 0x0001:      # Shift → 旋转
            dth = steps * math.radians(4.0)
            self._rotate_about(st, u, v, dth)
        else:
            fac = 1.1 ** steps
            self._scale_about(st, u, v, fac)
        self._recompose_fast()
        self._wheel_job = getattr(self, "_wheel_job", None)
        if self._wheel_job:
            try:
                self.root.after_cancel(self._wheel_job)
            except Exception:
                pass
        self._wheel_job = self.root.after(220, self._wheel_done)

    def _wheel_done(self):
        self._wheel_job = None
        self._compose()
        self.refresh_hint()

    def _scale_about(self, st, u, v, fac):
        fac = max(0.2, min(5.0, fac))
        st["cu"] = u - (u - st["cu"]) * fac
        st["cv"] = v - (v - st["cv"]) * fac
        st["wmm"] *= fac
        st["hmm"] *= fac

    def _rotate_about(self, st, u, v, dth):
        cr, sr = math.cos(st["rot"]), math.sin(st["rot"])
        # local = R(-rot)·(u,v − c)
        lx = cr * (u - st["cu"]) + sr * (v - st["cv"])
        ly = -sr * (u - st["cu"]) + cr * (v - st["cv"])
        st["rot"] += dth
        cr2, sr2 = math.cos(st["rot"]), math.sin(st["rot"])
        st["cu"] = u - (cr2 * lx - sr2 * ly)
        st["cv"] = v - (sr2 * lx + cr2 * ly)

    def on_rpress(self, ev):
        if self._pick and self._pick.get("src") == "canvas":
            self._pick_cancel()
            return
        c = self.cloth()
        if not c or self.selected not in self.states:
            return
        st = self.states[self.selected]
        if st.get("img") is None:
            return
        px, py = self._page_at(ev)
        occ = self._occ_at(c, px, py)
        u, v = core.page_to_cloth(occ, px, py)
        self._rrot = dict(u=u, v=v, ang=math.atan2(v - st["cv"], u - st["cu"]))

    def on_rmotion(self, ev):
        if self._pick or not self._rrot or self.selected not in self.states:
            return
        c = self.cloth()
        st = self.states[self.selected]
        px, py = self._page_at(ev)
        occ = self._occ_at(c, px, py)
        u, v = core.page_to_cloth(occ, px, py)
        ang = math.atan2(v - st["cv"], u - st["cu"])
        d = ang - self._rrot["ang"]
        while d > math.pi:
            d -= 2 * math.pi
        while d < -math.pi:
            d += 2 * math.pi
        self._rotate_about(st, self._rrot["u"], self._rrot["v"], d)
        self._rrot["ang"] = ang
        self._recompose_fast()

    def on_rrelease(self, _ev):
        if self._pick:
            return
        if self._rrot:
            self._rrot = None
            self._compose()
            self.refresh_hint()

    # ── 导出 ─────────────────────────────────────────────────────────
    def act_export_svg(self):
        from tkinter import filedialog
        outdir = os.path.join(repo_root(), "tuyang", "out")
        os.makedirs(outdir, exist_ok=True)
        stem = os.path.splitext(self.mode["svg"])[0]
        p = filedialog.asksaveasfilename(title="导出 SVG", initialdir=outdir,
                                         initialfile=stem + "_图样.svg",
                                         defaultextension=".svg",
                                         filetypes=[("SVG", "*.svg")])
        if not p:
            return
        text = core.export_svg(self.mode["slug"], self.parsed, self.mode, self.states)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
        self._flash("已导出 SVG：%s" % p)

    def act_export_png(self):
        from tkinter import filedialog
        outdir = os.path.join(repo_root(), "tuyang", "out")
        os.makedirs(outdir, exist_ok=True)
        stem = os.path.splitext(self.mode["svg"])[0]
        p = filedialog.asksaveasfilename(title="导出 PNG", initialdir=outdir,
                                         initialfile=stem + "_图样.png",
                                         defaultextension=".png",
                                         filetypes=[("PNG", "*.png")])
        if not p:
            return
        W = 2000
        sc = W / self.parsed["vbw"]
        img = core.compose(self.mode["slug"], self.parsed, self.mode, self.states, sc, overlay=True)
        img.save(p)
        self._flash("已导出 PNG：%s" % p)

    def _flash(self, msg):
        self.hint.config(text=msg)


# ── 自检 ─────────────────────────────────────────────────────────────
# 自检用的旋钮组合（每个模式一组已知合规的值；验证 layer 重算＋布位重算）
KNOB_SMOKE = {
    "V1": {"HALF_L": 700, "BODY_W": 400, "NECK_W": 200, "COLLAR_W": 40},
    "V1B": {"L_BODY": 700, "JS": 250, "BODY_W": 400, "NECK_W": 200},
    "V1C": {"L_BODY": 430, "JL_H": 300, "JS": 280, "BODY_W": 400},
    "V2": {"L_BODY": 500, "GARMENT_L": 1700, "NECK_W": 200, "COLLAR_W": 40},
    "V3": {"L_BODY": 230, "GARMENT_L": 820, "NECK_W": 180, "COLLAR_W": 35},
    "V4": {"L_BODY": 700, "JS": 250, "BODY_W": 400, "NECK_W": 200, "COLLAR_W": 40,
           "PD": 80, "LL_W": 40},
    "V4B": {"L_BODY": 500, "GARMENT_L": 1700, "NECK_W": 200, "COLLAR_W": 40},
    "V4C": {"L_BODY": 750, "JS": 280, "BODY_W": 400, "H_X": -200, "SHANG_H": 200,
            "NECK_W": 180, "COLLAR_W": 40},
    "明制高交领": {"L": 900, "HALF": 600, "NECKW": 110, "XUR_H": 60},
    "唐圆领": {"L": 850, "COLLAR_W": 80, "P_SHIFT": 50, "COLLAR_SPLIT": 0.45},
    "直领对襟": {"L": 900, "NECK_W": 200, "COLLAR_W": 40},
    "竖领浅交襟": {"ARC_R": 220, "COLLAR_W": 40, "PLACKET_W": 40, "XUR": 200, "JY": 120},
}


def _tile():
    from PIL import ImageDraw
    tile = Image.new("RGB", (256, 256), (238, 228, 205))
    d = ImageDraw.Draw(tile)
    for i in range(-256, 512, 64):
        d.line([(i, 0), (i + 256, 256)], fill=(150, 80, 60), width=18)
    for x in range(32, 256, 64):
        for y in range(32, 256, 64):
            d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(60, 90, 130))
    return tile


def _states_for(mode, tile, extra_rot=0.0):
    states = {}
    for i, c in enumerate(mode["cloths"]):
        if i % 2 == 0:
            states[c["id"]] = dict(color="#b06a52", img=None, cu=0, cv=0, wmm=1, hmm=1,
                                   rot=0, flip=False)
        else:
            cu, cv, wmm, hmm, rot0, flip = core.default_placement(c, tile)
            states[c["id"]] = dict(color=None, img=tile, cu=cu, cv=cv, wmm=wmm, hmm=hmm,
                                   rot=rot0 + extra_rot, flip=flip)
    return states


def selftest(knobs=False):
    root_dir = repo_root()
    outdir = os.path.join(HERE, "out")
    os.makedirs(outdir, exist_ok=True)
    tile = _tile()
    for mk in list(modes.MODES.keys()):
        mode = modes.get(mk)
        parsed = load_mode(mk)
        states = _states_for(mode, tile)
        sc = 1200.0 / parsed["vbw"]
        img = core.compose(mode["slug"], parsed, mode, states, sc, overlay=True)
        png = os.path.join(outdir, "_selftest_%s.png" % mode["slug"])
        img.save(png)
        svg = core.export_svg(mode["slug"], parsed, mode, states)
        svgp = os.path.join(outdir, "_selftest_%s.svg" % mode["slug"])
        with open(svgp, "w", encoding="utf-8") as fh:
            fh.write(svg)
        print("selftest OK:", mk, img.size, "->", png)
    # 脏区增量自检：compose_region 只重算 box，结果必须与整页 compose 同一块逐字节一致
    for mk in list(modes.MODES.keys()):
        mode = modes.get(mk)
        parsed = load_mode(mk)
        states = _states_for(mode, tile)
        sc = 1150.0 / parsed["vbw"]
        full = core.compose(mode["slug"], parsed, mode, states, sc, overlay=True)
        n = 0
        for c in mode["cloths"]:
            box = core.cloth_dirty_box(parsed, mode, c["id"], sc)
            if not box:
                continue
            reg = core.compose_region(mode["slug"], parsed, mode, states, sc, box,
                                      overlay=True)
            if reg.tobytes() != full.crop(box).tobytes():
                raise AssertionError("脏区增量不一致：%s %s" % (mk, c["id"]))
            n += 1
        # 改一块有图的布（位移+旋转）后再验一次：状态签名变了也要逐字节一致
        for c in mode["cloths"]:
            if states[c["id"]].get("img") is not None:
                states[c["id"]]["cu"] += 2.0
                states[c["id"]]["rot"] += 0.05
                box = core.cloth_dirty_box(parsed, mode, c["id"], sc)
                reg = core.compose_region(mode["slug"], parsed, mode, states, sc, box,
                                          overlay=True)
                full2 = core.compose(mode["slug"], parsed, mode, states, sc, overlay=True)
                if reg.tobytes() != full2.crop(box).tobytes():
                    raise AssertionError("脏区增量不一致（改动后）：%s %s" % (mk, c["id"]))
                break
        print("selftest inc OK:", mk, n, "boxes")
    if knobs:
        for mk in list(modes.MODES.keys()):
            ov = KNOB_SMOKE[mk]
            svg_new, params, resolved, canvas = knobmod.regenerate(
                root_dir, mk, ov)
            parsed = core.parse_layer_svg(svg_new)
            base = modes.get(mk)
            cloths = dyn_modes.rebuild_cloths(mk, parsed, params, resolved)
            mode = dict(base)
            mode["cloths"] = cloths
            states = _states_for(mode, tile)
            sc = 1200.0 / parsed["vbw"]
            img = core.compose(mode["slug"], parsed, mode, states, sc, overlay=True)
            png = os.path.join(outdir, "_selftest_%s_knob.png" % mode["slug"])
            img.save(png)
            svg = core.export_svg(mode["slug"], parsed, mode, states)
            svgp = os.path.join(outdir, "_selftest_%s_knob.svg" % mode["slug"])
            with open(svgp, "w", encoding="utf-8") as fh:
                fh.write(svg)
            print("selftest knob OK:", mk, img.size, "->", png)
    print("selftest done.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--selftest-knobs", action="store_true",
                    help="连带旋钮联动自检（12 模式各一组旋钮，调 layer 现算）")
    args = ap.parse_args()
    if args.selftest or args.selftest_knobs:
        selftest(knobs=args.selftest_knobs)
        return
    import tkinter as tk
    _enable_dpi_awareness()
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
