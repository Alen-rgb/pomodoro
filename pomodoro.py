#!/usr/bin/env python3
"""
桌面番茄钟 - Pomodoro Timer
一个美观、功能完整的番茄工作法桌面计时器

功能：
  - 25 分钟专注 / 5 分钟短休息 / 15 分钟长休息
  - 环形进度条 + 数字倒计时
  - 会话统计与历史记录
  - 完成通知 (声音 + 弹窗)
  - 可自定义时长
  - 窗口置顶选项
  - 设置持久化保存
"""

import tkinter as tk
from tkinter import ttk, messagebox
import json
import platform
from pathlib import Path
from datetime import date

# ── 平台检测 ──────────────────────────────────────────────
IS_WINDOWS = platform.system() == "Windows"
IS_MACOS = platform.system() == "Darwin"

if IS_WINDOWS:
    import winsound

    def play_notification():
        """Windows 系统提示音"""
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass

elif IS_MACOS:
    import subprocess

    def play_notification():
        """macOS 系统提示音"""
        try:
            subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"])
        except Exception:
            pass

else:
    def play_notification():
        """Linux 系统提示音"""
        try:
            print("\a")  # 终端响铃
        except Exception:
            pass


# ── 通用 JSON 持久化 ──────────────────────────────────────

CONFIG_DIR = Path.home() / ".pomodoro_timer"
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = CONFIG_DIR / "history.json"

DEFAULT_CONFIG = {
    "work_duration": 25,          # 专注时长 (分钟)
    "short_break_duration": 5,    # 短休息时长 (分钟)
    "long_break_duration": 15,    # 长休息时长 (分钟)
    "long_break_interval": 4,     # 每 N 个番茄后长休息
    "always_on_top": False,       # 窗口置顶
    "sound_enabled": True,        # 声音提示
    "auto_start_break": True,     # 完成后自动开始休息
    "auto_start_work": False,     # 休息后自动开始工作
}


def _load_json(filepath, default):
    """通用 JSON 加载"""
    try:
        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return default


def _save_json(filepath, data):
    """通用 JSON 保存"""
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def load_config():
    """加载配置文件 (合并默认值)"""
    saved = _load_json(CONFIG_FILE, {})
    config = DEFAULT_CONFIG.copy()
    config.update(saved)
    return config


def save_config(config):
    """保存配置文件"""
    _save_json(CONFIG_FILE, config)


def load_history():
    """加载历史记录"""
    return _load_json(HISTORY_FILE, {"daily": {}, "total_sessions": 0})


def save_history(history):
    """保存历史记录"""
    _save_json(HISTORY_FILE, history)


# ── 模式数据 (单一数据源) ─────────────────────────────────

MODE_DATA = {
    "work": {
        "label": "🔴 专注时间",
        "color": "#E74C3C",
        "color_light": "#FADBD8",
        "config_key": "work_duration",
    },
    "short_break": {
        "label": "🟢 短休息",
        "color": "#27AE60",
        "color_light": "#D5F5E3",
        "config_key": "short_break_duration",
    },
    "long_break": {
        "label": "🔵 长休息",
        "color": "#2980B9",
        "color_light": "#D6EAF8",
        "config_key": "long_break_duration",
    },
}

NOTIFICATION_MESSAGES = {
    "work":         ("🎉 太棒了！完成了一个番茄！\n\n休息一下吧~", "番茄完成！"),
    "short_break":  ("☕ 短休息结束！\n\n准备开始新的番茄吧！", "休息结束"),
    "long_break":   ("🌴 长休息结束！\n\n精力充沛，开始工作吧！", "休息结束"),
}


# ── 颜色主题 ──────────────────────────────────────────────

class Theme:
    """UI 全局颜色 (不含模式相关颜色，模式颜色见 MODE_DATA)"""
    BG = "#FAFAFA"
    BG_DARK = "#F0F0F0"
    TEXT_PRIMARY = "#2C3E50"
    TEXT_SECONDARY = "#7F8C8D"
    TEXT_LIGHT = "#BDC3C7"
    BTN_START = "#E74C3C"
    BTN_PAUSE = "#F39C12"
    BTN_RESET = "#95A5A6"
    BTN_START_HOVER = "#C0392B"
    BTN_PAUSE_HOVER = "#E67E22"
    BTN_RESET_HOVER = "#7F8C8D"
    CANVAS_BG = "#FAFAFA"

    # ── 控件样式工厂 ────────────────────────────────────

    @staticmethod
    def button(parent, text, command, color, font=None, **kwargs):
        """创建统一样式的按钮"""
        defaults = {
            "text": text,
            "command": command,
            "font": font or ("Microsoft YaHei", 12, "bold"),
            "relief": "flat",
            "borderwidth": 0,
            "padx": 28,
            "pady": 10,
            "cursor": "hand2",
            "bg": color,
            "fg": "white",
            "activeforeground": "white",
        }
        defaults.update(kwargs)
        return tk.Button(parent, **defaults)

    @staticmethod
    def checkbutton(parent, text, variable, command=None):
        """创建统一样式的复选框"""
        return tk.Checkbutton(
            parent,
            text=text,
            variable=variable,
            command=command,
            font=("Microsoft YaHei", 9),
            fg=Theme.TEXT_SECONDARY,
            bg=Theme.BG,
            selectcolor=Theme.BG,
            activebackground=Theme.BG,
            cursor="hand2",
        )


# ── 主应用类 ──────────────────────────────────────────────

class PomodoroTimer:
    """番茄钟主应用"""

    def __init__(self):
        self.config = load_config()
        self.history = load_history()

        # 运行时状态
        self.is_running = False
        self.is_paused = False
        self.current_mode = "work"
        self._sync_time_from_mode()
        self.sessions_completed = 0
        self.today_sessions = 0
        self.after_id = None
        self.dot_labels = []       # 进度点 Label 引用 (复用，不重建)
        self.progress_arc = None   # Canvas arc 对象 ID (复用 itemconfig)

        # 加载今日会话数
        self._load_today_sessions()

        # 构建窗口
        self.root = tk.Tk()
        self.root.title("🍅 番茄钟")
        self.root.geometry("420x620")
        self.root.minsize(380, 560)
        self.root.configure(bg=Theme.BG)
        self.root.resizable(True, True)

        self._set_window_icon()

        if self.config["always_on_top"]:
            self.root.attributes("-topmost", True)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # 构建界面
        self._build_ui()
        self._update_time_display()
        self._center_window()

    # ── 模式时间计算 ────────────────────────────────────

    def _mode_seconds(self, mode=None):
        """返回指定模式的秒数"""
        if mode is None:
            mode = self.current_mode
        key = MODE_DATA[mode]["config_key"]
        return self.config[key] * 60

    def _sync_time_from_mode(self):
        """将 time_left / total_time 同步为当前模式的时长"""
        seconds = self._mode_seconds()
        self.time_left = seconds
        self.total_time = seconds

    # ── 计时器取消 (复用) ─────────────────────────────────

    def _cancel_tick(self):
        """取消定时器并清空 handle"""
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None

    # ── 弹窗居中 (复用) ──────────────────────────────────

    def _center_popup(self, popup, width, height):
        """将 Toplevel 相对于主窗口居中"""
        popup.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - height) // 2
        popup.geometry(f"{width}x{height}+{x}+{y}")

    # ── 窗口辅助 ────────────────────────────────────────

    def _set_window_icon(self):
        """设置窗口图标"""
        try:
            icon = tk.PhotoImage(width=32, height=32)
            for y in range(32):
                for x in range(32):
                    dx, dy = x - 16, y - 16
                    if dx * dx + dy * dy <= 196:          # 14² = 196, 避免 sqrt
                        if 5 <= y <= 8 and abs(x - 16) <= 4:
                            icon.put("#27AE60", (x, y))
                        else:
                            icon.put("#E74C3C", (x, y))
            self.root.iconphoto(True, icon)
        except Exception:
            pass

    def _center_window(self):
        """窗口居中"""
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"+{(sw - w) // 2}+{(sh - h) // 2}")

    def _on_close(self):
        """关闭窗口"""
        self._save_today_sessions()
        save_config(self.config)
        save_history(self.history)
        self.root.destroy()

    def _today_key(self):
        """今日日期键"""
        return date.today().isoformat()

    def _load_today_sessions(self):
        """加载今日会话数"""
        self.today_sessions = self.history.get("daily", {}).get(self._today_key(), 0)

    def _save_today_sessions(self):
        """保存今日会话数"""
        self.history.setdefault("daily", {})[self._today_key()] = self.today_sessions

    # ── 界面构建 ────────────────────────────────────────

    def _build_ui(self):
        """构建全部界面"""
        self._build_title()
        self._build_timer_canvas()
        self._build_mode_indicator()
        self._build_controls()
        self._build_session_info()
        self._build_settings_bar()

    def _build_title(self):
        """标题栏"""
        title_frame = tk.Frame(self.root, bg=Theme.BG)
        title_frame.pack(pady=(25, 5))
        tk.Label(
            title_frame, text="🍅 番 茄 钟",
            font=("Microsoft YaHei", 20, "bold"),
            fg=Theme.TEXT_PRIMARY, bg=Theme.BG,
        ).pack()
        tk.Label(
            title_frame, text="Pomodoro Timer",
            font=("Segoe UI", 10),
            fg=Theme.TEXT_SECONDARY, bg=Theme.BG,
        ).pack()

    def _build_timer_canvas(self):
        """中央环形计时器"""
        canvas_size = 320
        self.canvas = tk.Canvas(
            self.root, width=canvas_size, height=canvas_size,
            bg=Theme.CANVAS_BG, highlightthickness=0,
        )
        self.canvas.pack(pady=10)

        self.cx = canvas_size // 2
        self.cy = canvas_size // 2
        self.radius_outer = 130
        self.radius_inner = 105
        self.ring_width = self.radius_outer - self.radius_inner

        # 背景环 (填充)
        self.canvas.create_oval(
            self.cx - self.radius_outer, self.cy - self.radius_outer,
            self.cx + self.radius_outer, self.cy + self.radius_outer,
            outline="", fill=Theme.BG_DARK,
        )

        # 内圆 (白色，遮住背景环中心)
        inset = self.ring_width // 2
        self.canvas.create_oval(
            self.cx - self.radius_inner + inset,
            self.cy - self.radius_inner + inset,
            self.cx + self.radius_inner - inset,
            self.cy + self.radius_inner - inset,
            outline="", fill=Theme.CANVAS_BG,
        )

        # 进度弧 — 创建一次，后续用 itemconfig 更新
        self.progress_arc = self.canvas.create_arc(
            self.cx - self.radius_outer, self.cy - self.radius_outer,
            self.cx + self.radius_outer, self.cy + self.radius_outer,
            start=90, extent=0,
            width=self.ring_width,
            outline=MODE_DATA["work"]["color"],
            style="arc",
        )

        self.time_text = self.canvas.create_text(
            self.cx, self.cy - 8,
            text="25:00",
            font=("Segoe UI", 42, "bold"),
            fill=Theme.TEXT_PRIMARY,
        )
        self.canvas.create_text(
            self.cx, self.cy + 30,
            text="分钟",
            font=("Microsoft YaHei", 12),
            fill=Theme.TEXT_SECONDARY,
        )

    def _build_mode_indicator(self):
        """模式指示器"""
        mode_frame = tk.Frame(self.root, bg=Theme.BG)
        mode_frame.pack(pady=5)

        self.mode_label = tk.Label(
            mode_frame,
            text=MODE_DATA["work"]["label"],
            font=("Microsoft YaHei", 14, "bold"),
            fg=MODE_DATA["work"]["color"],
            bg=Theme.BG,
        )
        self.mode_label.pack()

        # 进度点 (显示当前是第几个番茄)
        self.dots_frame = tk.Frame(self.root, bg=Theme.BG)
        self.dots_frame.pack(pady=2)
        self._rebuild_dots()

    def _build_controls(self):
        """控制按钮"""
        btn_frame = tk.Frame(self.root, bg=Theme.BG)
        btn_frame.pack(pady=15)

        self.btn_start = Theme.button(
            btn_frame, "▶  开 始", self._toggle_timer, Theme.BTN_START,
            activebackground=Theme.BTN_START_HOVER,
        )
        self.btn_start.pack(side=tk.LEFT, padx=5)

        self.btn_reset = Theme.button(
            btn_frame, "↺  重 置", self._reset_timer, Theme.BTN_RESET,
            activebackground=Theme.BTN_RESET_HOVER,
        )
        self.btn_reset.pack(side=tk.LEFT, padx=5)

        self.btn_skip = Theme.button(
            btn_frame, "⏭  跳 过", self._skip_session, "#BDC3C7",
            activebackground="#A0A8AB",
        )
        self.btn_skip.pack(side=tk.LEFT, padx=5)

    def _build_session_info(self):
        """会话信息"""
        info_frame = tk.Frame(self.root, bg=Theme.BG)
        info_frame.pack(pady=8)
        self.session_label = tk.Label(
            info_frame,
            text="本轮: 0 个番茄  |  今日: 0 个番茄  |  总计: 0 个番茄",
            font=("Microsoft YaHei", 9),
            fg=Theme.TEXT_SECONDARY, bg=Theme.BG,
        )
        self.session_label.pack()

    def _build_settings_bar(self):
        """底部设置栏"""
        bottom_frame = tk.Frame(self.root, bg=Theme.BG)
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=20, pady=12)

        self.top_var = tk.BooleanVar(value=self.config["always_on_top"])
        Theme.checkbutton(
            bottom_frame, "置顶", self.top_var, self._toggle_always_on_top,
        ).pack(side=tk.LEFT)

        self.sound_var = tk.BooleanVar(value=self.config["sound_enabled"])
        Theme.checkbutton(
            bottom_frame, "声音", self.sound_var,
            command=lambda: self._update_config("sound_enabled", self.sound_var.get()),
        ).pack(side=tk.LEFT, padx=10)

        tk.Button(
            bottom_frame, text="⚙  设置", command=self._open_settings,
            font=("Microsoft YaHei", 9),
            relief="flat", borderwidth=0,
            bg=Theme.BG, fg=Theme.TEXT_SECONDARY,
            activebackground=Theme.BG_DARK, cursor="hand2",
        ).pack(side=tk.RIGHT)

    # ── Dots 指示器 ─────────────────────────────────────

    def _rebuild_dots(self):
        """首次创建或间隔变动时重建进度点"""
        for w in self.dots_frame.winfo_children():
            w.destroy()
        self.dot_labels.clear()

        interval = self.config["long_break_interval"]
        for _ in range(interval):
            dot = tk.Label(
                self.dots_frame, text="●",
                font=("Segoe UI", 14),
                fg=Theme.TEXT_LIGHT, bg=Theme.BG,
            )
            dot.pack(side=tk.LEFT, padx=3)
            self.dot_labels.append(dot)
        self._update_dots()

    def _update_dots(self):
        """更新进度点颜色 (仅 reconfigure，不重建)"""
        interval = self.config["long_break_interval"]

        # 若间隔数变化则重建
        if len(self.dot_labels) != interval:
            self._rebuild_dots()
            return

        filled = self.sessions_completed % interval
        for i, dot in enumerate(self.dot_labels):
            dot.config(fg=MODE_DATA["work"]["color"] if i < filled else Theme.TEXT_LIGHT)

    # ── 计时逻辑 ────────────────────────────────────────

    def _toggle_timer(self):
        """切换 开始/暂停"""
        if not self.is_running and not self.is_paused:
            self._start_timer()
        elif self.is_running:
            self._pause_timer()
        elif self.is_paused:
            self._resume_timer()

    def _start_timer(self):
        """开始计时"""
        self.is_running = True
        self.is_paused = False
        self.btn_start.config(
            text="⏸  暂 停", bg=Theme.BTN_PAUSE,
            activebackground=Theme.BTN_PAUSE_HOVER,
        )
        self._update_mode_display()
        self._tick()

    def _pause_timer(self):
        """暂停计时"""
        self.is_running = False
        self.is_paused = True
        self.btn_start.config(
            text="▶  继 续", bg=Theme.BTN_START,
            activebackground=Theme.BTN_START_HOVER,
        )
        self._cancel_tick()

    def _resume_timer(self):
        """继续计时"""
        self.is_running = True
        self.is_paused = False
        self.btn_start.config(
            text="⏸  暂 停", bg=Theme.BTN_PAUSE,
            activebackground=Theme.BTN_PAUSE_HOVER,
        )
        self._tick()

    def _reset_timer(self):
        """重置计时器"""
        self.is_running = False
        self.is_paused = False
        self._cancel_tick()

        self._sync_time_from_mode()

        self.btn_start.config(
            text="▶  开 始", bg=Theme.BTN_START,
            activebackground=Theme.BTN_START_HOVER,
        )
        self._update_time_display()
        self._update_dots()

    def _skip_session(self):
        """跳过当前会话"""
        if messagebox.askyesno("跳过确认", "确定要跳过当前会话吗？"):
            self._on_timer_complete()

    def _tick(self):
        """计时器滴答"""
        if not self.is_running:
            return

        if self.time_left > 0:
            self.time_left -= 1
            self._update_time_display()
            if self.time_left <= 5:
                self._flash_effect()
            self.after_id = self.root.after(1000, self._tick)
        else:
            self._on_timer_complete()

    def _flash_effect(self):
        """倒计时最后几秒闪烁"""
        self.canvas.itemconfig(
            self.time_text,
            fill=MODE_DATA["work"]["color"] if self.time_left % 2 == 0 else Theme.TEXT_PRIMARY,
        )

    def _on_timer_complete(self):
        """计时完成"""
        self.is_running = False
        self.is_paused = False
        self._cancel_tick()

        if self.config["sound_enabled"]:
            play_notification()

        if self.current_mode == "work":
            self.sessions_completed += 1
            self.today_sessions += 1
            self.history["total_sessions"] = self.history.get("total_sessions", 0) + 1
            self._save_today_sessions()

        self._show_notification()
        self._switch_mode()
        self._update_time_display()
        self._update_dots()
        self._update_mode_display()
        self._update_session_label()

        self.btn_start.config(
            text="▶  开 始", bg=Theme.BTN_START,
            activebackground=Theme.BTN_START_HOVER,
        )

        # 自动开始 (用 mode category 判断而非 mode 名称)
        if self.current_mode != "work" and self.config["auto_start_break"]:
            self.root.after(2000, self._start_timer)
        elif self.current_mode == "work" and self.config["auto_start_work"]:
            self.root.after(2000, self._start_timer)

    def _switch_mode(self):
        """切换到下一个模式"""
        if self.current_mode == "work":
            if self.sessions_completed % self.config["long_break_interval"] == 0:
                self.current_mode = "long_break"
            else:
                self.current_mode = "short_break"
        else:
            self.current_mode = "work"
        self._sync_time_from_mode()

    def _show_notification(self):
        """显示通知弹窗"""
        msg, title = NOTIFICATION_MESSAGES[self.current_mode]

        popup = tk.Toplevel(self.root)
        popup.title(title)
        popup.resizable(False, False)
        popup.configure(bg=Theme.BG)
        popup.transient(self.root)
        popup.grab_set()
        self._center_popup(popup, 300, 160)

        tk.Label(
            popup, text=msg,
            font=("Microsoft YaHei", 11),
            fg=Theme.TEXT_PRIMARY, bg=Theme.BG, justify=tk.CENTER,
        ).pack(pady=20)

        Theme.button(
            popup, "✓  知道了", popup.destroy, MODE_DATA["work"]["color"],
            font=("Microsoft YaHei", 10, "bold"),
            padx=30, pady=8,
            activebackground=Theme.BTN_START_HOVER,
        ).pack()

        popup.after(5000, popup.destroy)

    # ── 显示更新 ────────────────────────────────────────

    def _update_time_display(self):
        """更新时间和进度环 (每 tick)"""
        self._draw_progress_ring()
        self._update_time_text()

    def _update_mode_display(self):
        """更新模式标签 (仅模式切换时调用)"""
        data = MODE_DATA[self.current_mode]
        self.mode_label.config(text=data["label"], fg=data["color"])

    def _draw_progress_ring(self):
        """更新环形进度条 — 复用 arc 对象，仅改 extent"""
        extent = -(self.time_left / self.total_time) * 360
        self.canvas.itemconfig(self.progress_arc, extent=extent,
                               outline=MODE_DATA[self.current_mode]["color"])

    def _update_time_text(self):
        """更新时间文字"""
        minutes, seconds = divmod(self.time_left, 60)
        self.canvas.itemconfig(self.time_text, text=f"{minutes:02d}:{seconds:02d}")

    def _update_session_label(self):
        """更新会话统计 (仅状态变化时调用)"""
        total = self.history.get("total_sessions", 0)
        self.session_label.config(
            text=f"本轮: {self.sessions_completed} 个番茄  |  "
                 f"今日: {self.today_sessions} 个番茄  |  "
                 f"总计: {total} 个番茄"
        )

    def _toggle_always_on_top(self):
        """切换窗口置顶"""
        self.root.attributes("-topmost", self.top_var.get())
        self._update_config("always_on_top", self.top_var.get())

    def _update_config(self, key, value):
        """更新并保存配置"""
        self.config[key] = value
        save_config(self.config)

    # ── 设置窗口 ────────────────────────────────────────

    def _open_settings(self):
        """打开设置窗口"""
        settings = tk.Toplevel(self.root)
        settings.title("设置")
        settings.resizable(False, False)
        settings.configure(bg=Theme.BG)
        settings.transient(self.root)
        settings.grab_set()
        self._center_popup(settings, 380, 380)

        tk.Label(
            settings, text="⚙  设置",
            font=("Microsoft YaHei", 16, "bold"),
            fg=Theme.TEXT_PRIMARY, bg=Theme.BG,
        ).pack(pady=(15, 20))

        container = tk.Frame(settings, bg=Theme.BG)
        container.pack(fill=tk.BOTH, expand=True, padx=30)

        items = [
            ("专注时长 (分钟):", "work_duration", 1, 120),
            ("短休息时长 (分钟):", "short_break_duration", 1, 60),
            ("长休息时长 (分钟):", "long_break_duration", 1, 60),
            ("长休息间隔 (个番茄):", "long_break_interval", 1, 10),
        ]

        self.setting_vars = {}

        for label_text, key, min_val, max_val in items:
            row = tk.Frame(container, bg=Theme.BG)
            row.pack(fill=tk.X, pady=6)

            tk.Label(
                row, text=label_text,
                font=("Microsoft YaHei", 10),
                fg=Theme.TEXT_PRIMARY, bg=Theme.BG,
            ).pack(side=tk.LEFT)

            val = tk.IntVar(value=self.config[key])
            self.setting_vars[key] = val

            # 使用 textvariable 代替 lambda 手动更新
            lbl = tk.Label(
                row,
                font=("Microsoft YaHei", 10, "bold"),
                fg=MODE_DATA["work"]["color"], bg=Theme.BG, width=4,
                textvariable=val,
            )
            lbl.pack(side=tk.RIGHT)

            ttk.Scale(
                row, from_=min_val, to=max_val,
                variable=val, orient=tk.HORIZONTAL, length=140,
            ).pack(side=tk.RIGHT, padx=(0, 5))

        # 自动开始选项
        auto_frame = tk.Frame(container, bg=Theme.BG)
        auto_frame.pack(fill=tk.X, pady=(12, 6))

        self.auto_break_var = tk.BooleanVar(value=self.config["auto_start_break"])
        Theme.checkbutton(
            auto_frame, "专注完成后自动开始休息", self.auto_break_var,
        ).pack(anchor=tk.W)

        self.auto_work_var = tk.BooleanVar(value=self.config["auto_start_work"])
        Theme.checkbutton(
            auto_frame, "休息结束后自动开始专注", self.auto_work_var,
        ).pack(anchor=tk.W)

        # 按钮
        btn_frame = tk.Frame(settings, bg=Theme.BG)
        btn_frame.pack(pady=15)

        Theme.button(
            btn_frame, "取消", settings.destroy, Theme.BTN_RESET,
            font=("Microsoft YaHei", 10), padx=20, pady=8,
            activebackground=Theme.BTN_RESET_HOVER,
        ).pack(side=tk.LEFT, padx=5)

        Theme.button(
            btn_frame, "✓  保 存", lambda: self._save_settings(settings),
            MODE_DATA["work"]["color"],
            font=("Microsoft YaHei", 10, "bold"), padx=20, pady=8,
            activebackground=Theme.BTN_START_HOVER,
        ).pack(side=tk.LEFT, padx=5)

    def _save_settings(self, settings_window):
        """保存设置"""
        for key, var in self.setting_vars.items():
            self.config[key] = var.get()

        self.config["auto_start_break"] = self.auto_break_var.get()
        self.config["auto_start_work"] = self.auto_work_var.get()

        save_config(self.config)

        # 如果当前未运行，重置计时器以应用新时长
        if not self.is_running and not self.is_paused:
            self._reset_timer()
        else:
            self._update_dots()

        settings_window.destroy()
        messagebox.showinfo("设置已保存", "设置已成功保存！")

    # ── 运行 ────────────────────────────────────────────

    def run(self):
        """启动应用"""
        self.root.mainloop()


# ── 入口 ──────────────────────────────────────────────────

def main():
    app = PomodoroTimer()
    app.run()


if __name__ == "__main__":
    main()
