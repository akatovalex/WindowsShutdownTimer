import ctypes
import datetime
import math
import re
import subprocess
import tkinter as tk
from tkinter import messagebox

# Включаем поддержку High-DPI для четкого рендеринга на современных экранах Windows
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


def create_sun_moon_icon() -> tk.PhotoImage:
    """Генерирует иконку 32x32 с Солнцем и Полумесяцем без внешних файлов."""
    img = tk.PhotoImage(width=32, height=32)
    cx, cy = 15.5, 15.5

    for y in range(32):
        row_colors = []
        for x in range(32):
            dx = x - cx
            dy = y - cy
            dist = math.hypot(dx, dy)

            if dist > 15.0:
                row_colors.append("#0F172A")
                continue

            if dx + dy < 0:
                bg = "#1E69DE"
                sd = math.hypot(x - 10.5, y - 10.5)
                if sd <= 5.2:
                    col = "#FFD43B"
                elif sd <= 7.2:
                    col = "#F59F00"
                else:
                    col = bg
            else:
                bg = "#0F172A"
                md1 = math.hypot(x - 20.5, y - 20.5)
                md2 = math.hypot(x - 18.0, y - 18.0)
                if md1 <= 6.2 and md2 > 5.0:
                    col = "#F8FAFC"
                else:
                    col = bg

            if 13.8 <= dist <= 15.0:
                col = "#3B82F6" if (dx + dy < 0) else "#475569"

            row_colors.append(col)
        img.put("{" + " ".join(row_colors) + "}", to=(0, y))
    return img


class ModernTooltip:
    """Всплывающая подсказка при наведении на кнопки управления."""

    def __init__(self, widget: tk.Widget, text_fn):
        self.widget = widget
        self.text_fn = text_fn if callable(text_fn) else (lambda: str(text_fn))
        self.tip_win: tk.Toplevel | None = None
        self.after_id: str | None = None

        self.widget.bind("<Enter>", self._schedule)
        self.widget.bind("<Leave>", self._hide)
        self.widget.bind("<ButtonPress>", self._hide)

    def _schedule(self, _=None):
        self._unschedule()
        self.after_id = self.widget.after(320, self._show)

    def _unschedule(self):
        if self.after_id:
            self.widget.after_cancel(self.after_id)
            self.after_id = None

    def _show(self):
        if self.tip_win:
            return
        text = self.text_fn()
        if not text:
            return

        x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2 - 140
        y = self.widget.winfo_rooty() - 58

        self.tip_win = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{max(10, x)}+{max(10, y)}")
        try:
            tw.wm_attributes("-topmost", True)
        except Exception:
            pass

        frame = tk.Frame(tw, bg="#1E293B", highlightbackground="#475569", highlightthickness=1, padx=12, pady=6)
        frame.pack()
        lbl = tk.Label(
            frame,
            text=text,
            bg="#1E293B",
            fg="#F1F5F9",
            font=("Segoe UI", 9),
            justify="center",
        )
        lbl.pack()

    def _hide(self, _=None):
        self._unschedule()
        if self.tip_win:
            self.tip_win.destroy()
            self.tip_win = None


class SolarAstronomy:
    """
    Астрономический расчет положения Солнца, времени восхода, заката,
    фазы Луны и созвездий (Москва: 55.7558° N, 37.6173° E, UTC+3).
    """

    LATITUDE = 55.7558
    LONGITUDE = 37.6173
    TZ_OFFSET = 3.0

    # 12 зодиакальных созвездий: (название, список звезд (x, y в 0..1), список линий)
    ZODIAC_CONSTELLATIONS = [
        (
            "♈ Овен",
            [(0.15, 0.55), (0.48, 0.35), (0.76, 0.44), (0.88, 0.65)],
            [(0, 1), (1, 2), (2, 3)],
        ),
        (
            "♉ Телец",
            [(0.15, 0.25), (0.42, 0.45), (0.58, 0.55), (0.85, 0.72), (0.22, 0.72), (0.78, 0.30)],
            [(0, 1), (1, 2), (2, 3), (4, 1), (2, 5)],
        ),
        (
            "♊ Близнецы",
            [(0.25, 0.18), (0.68, 0.22), (0.22, 0.52), (0.64, 0.55), (0.18, 0.85), (0.58, 0.85)],
            [(0, 1), (0, 2), (2, 4), (1, 3), (3, 5)],
        ),
        (
            "♋ Рак",
            [(0.50, 0.20), (0.48, 0.50), (0.25, 0.82), (0.75, 0.78)],
            [(0, 1), (1, 2), (1, 3)],
        ),
        (
            "♌ Лев",
            [(0.78, 0.22), (0.62, 0.15), (0.48, 0.28), (0.55, 0.48), (0.68, 0.78), (0.22, 0.72), (0.15, 0.48)],
            [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)],
        ),
        (
            "♍ Дева",
            [(0.18, 0.45), (0.40, 0.52), (0.62, 0.48), (0.82, 0.80), (0.55, 0.22), (0.25, 0.78)],
            [(0, 1), (1, 2), (2, 3), (1, 4), (1, 5)],
        ),
        (
            "♎ Весы",
            [(0.50, 0.20), (0.22, 0.48), (0.78, 0.45), (0.35, 0.85), (0.68, 0.82)],
            [(0, 1), (0, 2), (1, 2), (1, 3), (2, 4)],
        ),
        (
            "♏ Скорпион",
            [(0.18, 0.22), (0.28, 0.35), (0.42, 0.30), (0.52, 0.55), (0.60, 0.78), (0.78, 0.85), (0.88, 0.68)],
            [(0, 1), (1, 2), (1, 3), (3, 4), (4, 5), (5, 6)],
        ),
        (
            "♐ Стрелец",
            [(0.32, 0.30), (0.55, 0.22), (0.72, 0.48), (0.48, 0.68), (0.22, 0.55), (0.85, 0.28)],
            [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (1, 3), (2, 5)],
        ),
        (
            "♑ Козерог",
            [(0.15, 0.32), (0.85, 0.28), (0.68, 0.78), (0.38, 0.68)],
            [(0, 1), (1, 2), (2, 3), (3, 0)],
        ),
        (
            "♒ Водолей",
            [(0.20, 0.28), (0.45, 0.22), (0.65, 0.42), (0.85, 0.38), (0.55, 0.72), (0.32, 0.82)],
            [(0, 1), (1, 2), (2, 3), (2, 4), (4, 5)],
        ),
        (
            "♓ Рыбы",
            [(0.18, 0.25), (0.35, 0.55), (0.52, 0.82), (0.70, 0.55), (0.85, 0.32)],
            [(0, 1), (1, 2), (2, 3), (3, 4)],
        ),
    ]

    # Известные созвездия северного неба для красивого звездного купола без хаотичного шума:
    # (название, bbox (x_rel, y_rel, w_rel, h_rel), stars_norm, edges)
    MAJOR_SKY_CONSTELLATIONS = [
        (
            "Большая Медведица",
            (0.05, 0.12, 0.18, 0.18),
            [(0.08, 0.25), (0.26, 0.32), (0.42, 0.48), (0.58, 0.52), (0.62, 0.82), (0.88, 0.78), (0.92, 0.46)],
            [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)],
        ),
        (
            "Малая Медведица",
            (0.28, 0.06, 0.13, 0.15),
            [(0.92, 0.15), (0.72, 0.28), (0.52, 0.42), (0.35, 0.58), (0.15, 0.62), (0.12, 0.85), (0.32, 0.82)],
            [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)],
        ),
        (
            "Кассиопея",
            (0.48, 0.07, 0.12, 0.12),
            [(0.08, 0.65), (0.30, 0.22), (0.52, 0.52), (0.75, 0.18), (0.94, 0.58)],
            [(0, 1), (1, 2), (2, 3), (3, 4)],
        ),
        (
            "Лебедь",
            (0.66, 0.08, 0.13, 0.18),
            [(0.50, 0.12), (0.50, 0.45), (0.50, 0.88), (0.12, 0.50), (0.88, 0.42)],
            [(0, 1), (1, 2), (3, 1), (1, 4)],
        ),
        (
            "Лира",
            (0.83, 0.09, 0.09, 0.14),
            [(0.25, 0.15), (0.45, 0.38), (0.78, 0.42), (0.72, 0.82), (0.38, 0.78)],
            [(0, 1), (1, 2), (2, 3), (3, 4), (4, 1)],
        ),
        (
            "Орион",
            (0.84, 0.32, 0.12, 0.24),
            [
                (0.22, 0.12), (0.78, 0.16),  # Бетельгейзе и Беллатрикс
                (0.40, 0.50), (0.50, 0.48), (0.60, 0.46),  # Пояс Ориона
                (0.26, 0.88), (0.82, 0.84),  # Саиф и Ригель
            ],
            [(0, 1), (0, 2), (1, 4), (2, 3), (3, 4), (2, 5), (4, 6), (5, 6)],
        ),
    ]

    @classmethod
    def get_solar_params(cls, dt: datetime.datetime):
        day_of_year = dt.timetuple().tm_yday
        hour_float = dt.hour + dt.minute / 60.0 + dt.second / 3600.0

        gamma = 2.0 * math.pi / 365.0 * (day_of_year - 1 + (hour_float - 12.0) / 24.0)

        eqtime = 229.18 * (
            0.000075
            + 0.001868 * math.cos(gamma)
            - 0.032077 * math.sin(gamma)
            - 0.014615 * math.cos(2 * gamma)
            - 0.040849 * math.sin(2 * gamma)
        )

        decl = (
            0.006918
            - 0.399912 * math.cos(gamma)
            + 0.070257 * math.sin(gamma)
            - 0.006758 * math.cos(2 * gamma)
            + 0.000907 * math.sin(2 * gamma)
            - 0.002697 * math.cos(3 * gamma)
            + 0.00148 * math.sin(3 * gamma)
        )

        lat_rad = math.radians(cls.LATITUDE)
        solar_noon = 12.0 + cls.TZ_OFFSET - (cls.LONGITUDE / 15.0) - (eqtime / 60.0)

        tst = hour_float * 60.0 + eqtime + 4.0 * cls.LONGITUDE - 60.0 * cls.TZ_OFFSET
        ha_deg = (tst / 4.0) - 180.0
        ha_rad = math.radians(ha_deg)

        sin_alt = (
            math.sin(lat_rad) * math.sin(decl)
            + math.cos(lat_rad) * math.cos(decl) * math.cos(ha_rad)
        )
        sin_alt = max(-1.0, min(1.0, sin_alt))
        altitude_deg = math.degrees(math.asin(sin_alt))

        sin_noon = math.sin(lat_rad) * math.sin(decl) + math.cos(lat_rad) * math.cos(decl)
        max_noon_alt_deg = math.degrees(math.asin(max(-1.0, min(1.0, sin_noon))))

        zenith_rad = math.radians(90.833)
        cos_ha0 = (
            math.cos(zenith_rad) / (math.cos(lat_rad) * math.cos(decl))
            - math.tan(lat_rad) * math.tan(decl)
        )

        if cos_ha0 >= 1.0:
            sunrise_hour = solar_noon
            sunset_hour = solar_noon
        elif cos_ha0 <= -1.0:
            sunrise_hour = 0.0
            sunset_hour = 24.0
        else:
            ha0_deg = math.degrees(math.acos(cos_ha0))
            half_day_hours = ha0_deg / 15.0
            sunrise_hour = (solar_noon - half_day_hours) % 24.0
            sunset_hour = (solar_noon + half_day_hours) % 24.0

        return {
            "altitude_deg": altitude_deg,
            "max_noon_alt_deg": max_noon_alt_deg,
            "sunrise_hour": sunrise_hour,
            "sunset_hour": sunset_hour,
            "solar_noon_hour": solar_noon,
        }

    @classmethod
    def get_moon_zodiac(cls, dt: datetime.datetime):
        ref_j2000 = datetime.datetime(2000, 1, 1, 12, 0, tzinfo=datetime.timezone.utc)
        dt_utc = dt.astimezone(datetime.timezone.utc) if dt.tzinfo is None else dt
        d = (dt_utc - ref_j2000).total_seconds() / 86400.0

        mean_long = (218.316 + 13.176396 * d) % 360.0
        mean_anom = math.radians((134.963 + 13.064993 * d) % 360.0)
        ecl_lon = (mean_long + 6.289 * math.sin(mean_anom)) % 360.0

        idx = int(ecl_lon // 30) % 12
        z_name, stars, edges = cls.ZODIAC_CONSTELLATIONS[idx]
        return idx, z_name, stars, edges

    @staticmethod
    def format_hour(h_float: float) -> str:
        total_minutes = int(round((h_float % 24.0) * 60))
        hh = (total_minutes // 60) % 24
        mm = total_minutes % 60
        return f"{hh:02d}:{mm:02d}"


class SegmentedToggle(tk.Canvas):
    """Современный скругленный переключатель режимов (Выключение / Перезагрузка)."""

    def __init__(self, master, variable: tk.StringVar, command=None, height=42, **kwargs):
        super().__init__(master, height=height, highlightthickness=0, bd=0, cursor="hand2", **kwargs)
        self.variable = variable
        self.command = command
        self.h = height
        self.options = [
            ("-s", "⏻  Выключение ПК"),
            ("-r", "↻  Перезагрузка ПК"),
        ]
        self.bg_parent = "#0F1424"
        self.track_col = "#1A2238"
        self.active_col = "#3B82F6"
        self.text_active = "#FFFFFF"
        self.text_inactive = "#8E9CC0"

        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Button-1>", self._on_click)

    def set_palette(self, bg_parent, track_col, active_col, text_active, text_inactive):
        self.bg_parent = bg_parent
        self.track_col = track_col
        self.active_col = active_col
        self.text_active = text_active
        self.text_inactive = text_inactive
        self.configure(bg=bg_parent)
        self.redraw()

    def _draw_pill(self, x1, y1, x2, y2, r, color):
        r = min(r, (y2 - y1) / 2, (x2 - x1) / 2)
        self.create_oval(x1, y1, x1 + 2 * r, y1 + 2 * r, fill=color, outline="")
        self.create_oval(x2 - 2 * r, y1, x2, y1 + 2 * r, fill=color, outline="")
        self.create_oval(x1, y2 - 2 * r, x1 + 2 * r, y2, fill=color, outline="")
        self.create_oval(x2 - 2 * r, y2 - 2 * r, x2, y2, fill=color, outline="")
        self.create_rectangle(x1 + r, y1, x2 - r, y2, fill=color, outline="")
        self.create_rectangle(x1, y1 + r, x2, y2 - r, fill=color, outline="")

    def _on_click(self, event):
        w = self.winfo_width()
        if w <= 1:
            return
        idx = 0 if event.x < w / 2 else 1
        new_val = self.options[idx][0]
        if self.variable.get() != new_val:
            self.variable.set(new_val)
            self.redraw()
            if self.command:
                self.command()

    def redraw(self):
        self.delete("all")
        w = self.winfo_width()
        if w <= 10:
            w = 1000
        h = self.h

        self._draw_pill(2, 2, w - 2, h - 2, r=10, color=self.track_col)

        cur = self.variable.get()
        active_idx = 0 if cur == "-s" else 1
        half_w = (w - 8) / 2
        pad = 4
        ax1 = pad + active_idx * half_w
        ax2 = ax1 + half_w

        pill_col = self.active_col if active_idx == 0 else "#0EA5E9"
        self._draw_pill(ax1, pad, ax2, h - pad, r=8, color=pill_col)

        for i, (val, label) in enumerate(self.options):
            cx = pad + i * half_w + half_w / 2
            cy = h / 2
            is_sel = (i == active_idx)
            self.create_text(
                cx,
                cy,
                text=label,
                fill=self.text_active if is_sel else self.text_inactive,
                font=("Segoe UI Semibold" if is_sel else "Segoe UI", 10),
            )


class AstronomicalSkyCanvas(tk.Canvas):
    """
    Большой панорамный холст (1120 x 555) с динамическим небом, известными созвездиями,
    полупрозрачными облаками, 12 месяцами, 5 пятиэтажными хрущёвками, дорогой и новогодней ёлкой.
    """

    MONTH_PROFILES = {
        1: ("Январь • Крещенские морозы", (198, 220, 248), (235, 245, 255), (210, 230, 252), "pine", (180, 220, 255), 0.12),
        2: ("Февраль • Морозный иней", (212, 222, 248), (242, 246, 255), (228, 236, 255), "pine", (210, 195, 255), 0.14),
        3: ("Март • Тающий снег", (162, 178, 175), (208, 218, 215), (92, 118, 95), "bare_bud", (185, 225, 250), 0.08),
        4: ("Апрель • Первая зелень", (95, 165, 102), (72, 145, 82), (120, 195, 110), "leaf", (165, 218, 255), 0.06),
        5: ("Май • Весеннее цветение", (78, 175, 92), (55, 152, 70), (248, 182, 208), "blossom", (145, 210, 255), 0.05),
        6: ("Июнь • Изумрудное лето", (52, 148, 72), (36, 122, 54), (32, 108, 46), "leaf", (120, 195, 255), 0.04),
        7: ("Июль • Солнечный зной", (64, 142, 62), (45, 115, 44), (28, 96, 36), "leaf", (255, 235, 190), 0.08),
        8: ("Август • Золотые нивы", (168, 154, 72), (92, 124, 52), (52, 102, 42), "leaf", (255, 210, 155), 0.11),
        9: ("Сентябрь • Бархатная осень", (175, 132, 52), (128, 108, 44), (228, 148, 36), "leaf", (255, 195, 140), 0.10),
        10: ("Октябрь • Золотой листопад", (188, 104, 42), (146, 76, 28), (218, 78, 24), "leaf", (215, 185, 165), 0.10),
        11: ("Ноябрь • Предзимье и изморозь", (118, 112, 108), (94, 88, 86), (112, 95, 82), "bare", (165, 178, 198), 0.18),
        12: ("Декабрь • Пушистые сугробы", (205, 222, 245), (238, 246, 255), (218, 234, 250), "pine", (175, 200, 245), 0.12),
    }

    def __init__(self, master, width=1120, height=555, **kwargs):
        super().__init__(master, width=width, height=height, highlightthickness=0, **kwargs)
        self.w = width
        self.h = height
        self.anim_phase = 0.0

        self.bind("<Configure>", self._on_resize)

        # Полупрозрачные слоисто-кучевые облака, медленно плывущие по небу
        self.clouds = [
            {
                "x": 0.12 * self.w,
                "y_rel": 0.18,
                "speed": 0.12,
                "scale": 1.15,
                "puffs": [(-38, 4, 34, 11), (-12, -3, 42, 14), (22, 2, 36, 12), (48, 6, 26, 9)],
            },
            {
                "x": 0.38 * self.w,
                "y_rel": 0.28,
                "speed": 0.08,
                "scale": 0.95,
                "puffs": [(-32, 3, 28, 9), (-4, -2, 36, 12), (26, 3, 30, 10)],
            },
            {
                "x": 0.64 * self.w,
                "y_rel": 0.15,
                "speed": 0.14,
                "scale": 1.25,
                "puffs": [(-44, 5, 34, 10), (-15, -3, 45, 15), (18, -1, 38, 13), (48, 5, 28, 9)],
            },
            {
                "x": 0.86 * self.w,
                "y_rel": 0.25,
                "speed": 0.10,
                "scale": 1.05,
                "puffs": [(-30, 3, 30, 10), (0, -2, 38, 13), (32, 4, 28, 9)],
            },
        ]

        # Едва заметные частицы снега и осенних листьев
        self.particles = [
            {
                "x": (i * 97) % self.w,
                "y": (i * 61) % (self.h - 30),
                "vy": 0.55 + (i % 5) * 0.15,
                "vx": 0.22 + (i % 3) * 0.12,
                "phase": i * 0.7,
                "size": 1.8 if (i % 2 == 0) else 2.6,
            }
            for i in range(36)
        ]

    def _on_resize(self, event):
        if event.width > 200 and event.height > 150:
            self.w = event.width
            self.h = event.height

    @staticmethod
    def lerp_rgb(c1, c2, t):
        t = max(0.0, min(1.0, t))
        return (
            int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t),
        )

    @classmethod
    def lerp_color(cls, c1, c2, t):
        r, g, b = cls.lerp_rgb(c1, c2, t)
        return f"#{r:02x}{g:02x}{b:02x}"

    @staticmethod
    def get_moon_phase(dt: datetime.datetime):
        ref_new_moon = datetime.datetime(2000, 1, 6, 18, 14, tzinfo=datetime.timezone.utc)
        dt_utc = dt.astimezone(datetime.timezone.utc) if dt.tzinfo is None else dt

        synodic_month = 29.530588853
        days_elapsed = (dt_utc - ref_new_moon).total_seconds() / 86400.0
        phase = (days_elapsed % synodic_month) / synodic_month
        illumination = 0.5 * (1.0 - math.cos(2.0 * math.pi * phase))

        if phase < 0.03 or phase > 0.97:
            name = "Новолуние"
        elif phase < 0.22:
            name = "Растущий серп"
        elif phase < 0.28:
            name = "Первая четверть"
        elif phase < 0.47:
            name = "Растущая Луна"
        elif phase < 0.53:
            name = "Полнолуние"
        elif phase < 0.72:
            name = "Убывающая Луна"
        elif phase < 0.78:
            name = "Последняя четверть"
        else:
            name = "Стареющий серп"

        return phase, illumination, name

    def get_sky_palette_by_altitude(self, sun_alt_deg: float, month: int):
        keyframes = [
            (-90.0, (6, 9, 22), (16, 22, 48), 1.0),
            (-18.0, (8, 12, 28), (22, 30, 62), 0.95),
            (-12.0, (14, 20, 48), (38, 46, 88), 0.75),
            (-6.0,  (28, 34, 78), (95, 62, 105), 0.35),
            (-2.0,  (52, 52, 108), (210, 98, 72), 0.12),
            (0.0,   (65, 62, 122), (245, 118, 62), 0.04),
            (3.5,   (55, 95, 175), (242, 158, 95), 0.0),
            (8.0,   (45, 112, 205), (155, 202, 242), 0.0),
            (25.0,  (32, 105, 208), (130, 194, 248), 0.0),
            (60.0,  (22, 92, 202), (115, 188, 252), 0.0),
        ]

        alt = max(-90.0, min(60.0, sun_alt_deg))
        top_rgb, bot_rgb, star_a = keyframes[0][1], keyframes[0][2], 1.0
        for i in range(len(keyframes) - 1):
            a1, top1, bot1, st1 = keyframes[i]
            a2, top2, bot2, st2 = keyframes[i + 1]
            if a1 <= alt <= a2:
                t = (alt - a1) / (a2 - a1) if a2 != a1 else 0.0
                top_rgb = self.lerp_rgb(top1, top2, t)
                bot_rgb = self.lerp_rgb(bot1, bot2, t)
                star_a = st1 + (st2 - st1) * t
                break

        _, _, _, _, _, sky_tint, tint_strength = self.MONTH_PROFILES.get(month, self.MONTH_PROFILES[1])
        if alt > -6.0:
            day_factor = min(1.0, (alt + 6.0) / 20.0)
            bot_rgb = self.lerp_rgb(bot_rgb, sky_tint, tint_strength * day_factor)
            top_rgb = self.lerp_rgb(top_rgb, sky_tint, tint_strength * 0.5 * day_factor)

        return top_rgb, bot_rgb, star_a

    def illuminate_surface(self, base_rgb, sun_alt_deg: float, bot_sky_rgb):
        day_light = max(0.0, min(1.0, (sun_alt_deg + 7.0) / 17.0))
        golden_hour = math.exp(-((sun_alt_deg - 0.5) ** 2) / 14.0)

        night_ambient = (12, 19, 42)
        night_rgb = self.lerp_rgb(night_ambient, base_rgb, 0.28)
        lit_rgb = self.lerp_rgb(night_rgb, base_rgb, day_light)

        if golden_hour > 0.05:
            warm_tint = self.lerp_rgb(bot_sky_rgb, (255, 160, 105), 0.5)
            lit_rgb = self.lerp_rgb(lit_rgb, warm_tint, golden_hour * 0.42)

        return lit_rgb

    def _draw_single_constellation(
        self,
        box_x: float,
        box_y: float,
        box_w: float,
        box_h: float,
        stars_norm,
        edges,
        sky_rgb_at_pos,
        star_alpha: float,
        is_active: bool = False,
        label_text: str | None = None,
    ):
        """Отрисовывает одно созвездие (приглушенно для фона или ярко с подписью для текущего знака Луны)."""
        pts = [(box_x + sx * box_w, box_y + sy * box_h) for sx, sy in stars_norm]

        if is_active:
            line_col = self.lerp_color(sky_rgb_at_pos, (145, 195, 255), star_alpha * 0.62)
            glow_col = self.lerp_color(sky_rgb_at_pos, (175, 215, 255), star_alpha * 0.52)
            core_col = self.lerp_color(sky_rgb_at_pos, (255, 255, 255), min(1.0, star_alpha * 0.98))
            lbl_col = self.lerp_color(sky_rgb_at_pos, (215, 232, 255), star_alpha * 0.88)
            line_w = 1.6
            dash_pat = ()
        else:
            line_col = self.lerp_color(sky_rgb_at_pos, (115, 148, 210), star_alpha * 0.20)
            glow_col = self.lerp_color(sky_rgb_at_pos, (150, 180, 235), star_alpha * 0.22)
            core_col = self.lerp_color(sky_rgb_at_pos, (220, 232, 255), star_alpha * 0.52)
            lbl_col = self.lerp_color(sky_rgb_at_pos, (140, 168, 215), star_alpha * 0.35)
            line_w = 1.0
            dash_pat = (2, 4)

        for i1, i2 in edges:
            x1, y1 = pts[i1]
            x2, y2 = pts[i2]
            if dash_pat:
                self.create_line(x1, y1, x2, y2, fill=line_col, width=line_w, dash=dash_pat)
            else:
                self.create_line(x1, y1, x2, y2, fill=line_col, width=line_w)

        for px, py in pts:
            r_glow = 4.8 if is_active else 2.8
            r_core = 2.3 if is_active else 1.4
            self.create_oval(px - r_glow, py - r_glow, px + r_glow, py + r_glow, fill=glow_col, outline="")
            self.create_oval(px - r_core, py - r_core, px + r_core, py + r_core, fill=core_col, outline="")

        if label_text:
            self.create_text(
                box_x + box_w / 2,
                box_y + box_h + (12 if is_active else 9),
                text=label_text,
                fill=lbl_col,
                font=("Segoe UI Semibold" if is_active else "Segoe UI", 9 if is_active else 8),
            )

    def draw_constellation_sky(self, dt: datetime.datetime, top_rgb, bot_rgb, star_alpha: float) -> str:
        """
        Пункт 1: Рисует только известные созвездия северного неба и пояс Зодиака.
        Текущее созвездие, в котором находится Луна, подсвечивается ярче и подписывается.
        """
        active_idx, active_z_name, _, _ = SolarAstronomy.get_moon_zodiac(dt)
        if star_alpha <= 0.06:
            return active_z_name

        # 1. Рисуем известные северные созвездия в верхней части купола (приглушенно)
        for c_name, (rx, ry, rw, rh), stars_norm, edges in SolarAstronomy.MAJOR_SKY_CONSTELLATIONS:
            bx = rx * self.w
            by = ry * self.h
            bw = rw * self.w
            bh = rh * self.h
            sky_here = self.lerp_rgb(top_rgb, bot_rgb, min(1.0, (by + bh * 0.5) / self.h))
            self._draw_single_constellation(
                bx, by, bw, bh,
                stars_norm, edges,
                sky_rgb_at_pos=sky_here,
                star_alpha=star_alpha,
                is_active=False,
                label_text=None,
            )

        # 2. Рисуем дугу из 5 зодиакальных созвездий вдоль эклиптики (2 до, текущее в центре, 2 после)
        ecliptic_slots = [
            (-2, 0.08, 0.34, 0.11, 0.14),
            (-1, 0.25, 0.27, 0.12, 0.15),
            (0,  0.43, 0.22, 0.15, 0.18),  # Центральное (активное лунное созвездие)
            (1,  0.63, 0.27, 0.12, 0.15),
            (2,  0.79, 0.35, 0.11, 0.14),
        ]

        for offset, rx, ry, rw, rh in ecliptic_slots:
            z_idx = (active_idx + offset) % 12
            z_name, z_stars, z_edges = SolarAstronomy.ZODIAC_CONSTELLATIONS[z_idx]
            is_current = (offset == 0)

            bx = rx * self.w
            by = ry * self.h
            bw = rw * self.w
            bh = rh * self.h
            sky_here = self.lerp_rgb(top_rgb, bot_rgb, min(1.0, (by + bh * 0.5) / self.h))

            self._draw_single_constellation(
                bx, by, bw, bh,
                z_stars, z_edges,
                sky_rgb_at_pos=sky_here,
                star_alpha=star_alpha,
                is_active=is_current,
                label_text=f"Луна в знаке {z_name}" if is_current else None,
            )

        return active_z_name

    def _draw_translucent_clouds(self, sun_alt_deg: float, top_rgb, bot_rgb):
        """
        Пункт 2: Едва заметные полупрозрачные облака, цвет которых мягко смешивается
        с градиентом неба на высоте каждого облака.
        """
        # Определяем оттенок подсветки облаков в зависимости от высоты Солнца
        if sun_alt_deg > 6.0:
            cloud_tint = (255, 255, 255)
            opacity = 0.11
        elif sun_alt_deg > -3.0:
            # На закате/восходе облака подсвечиваются теплым персиково-розовым
            cloud_tint = (255, 195, 165)
            opacity = 0.13
        else:
            # Ночью облака — едва уловимая серебристо-синяя дымка
            cloud_tint = (150, 175, 220)
            opacity = 0.07

        for cl in self.clouds:
            cl["x"] = (cl["x"] + cl["speed"]) % (self.w + 180)
            cx = cl["x"] - 90
            cy = cl["y_rel"] * self.h
            sc = cl["scale"]

            sky_at_y = self.lerp_rgb(top_rgb, bot_rgb, max(0.0, min(1.0, cy / self.h)))
            col_outer = self.lerp_color(sky_at_y, cloud_tint, opacity * 0.65)
            col_inner = self.lerp_color(sky_at_y, cloud_tint, opacity)

            for dx, dy, rx, ry in cl["puffs"]:
                px = cx + dx * sc
                py = cy + dy * sc
                rw = rx * sc
                rh = ry * sc
                self.create_oval(
                    px - rw * 1.15, py - rh * 1.15,
                    px + rw * 1.15, py + rh * 1.15,
                    fill=col_outer, outline="",
                )
                self.create_oval(
                    px - rw, py - rh,
                    px + rw, py + rh,
                    fill=col_inner, outline="",
                )

    def draw_moon(self, cx, cy, radius, phase, sky_rgb):
        for r_glow, alpha in [(radius + 18, 0.09), (radius + 9, 0.18)]:
            glow_col = self.lerp_color(sky_rgb, (220, 232, 255), alpha)
            self.create_oval(cx - r_glow, cy - r_glow, cx + r_glow, cy + r_glow, fill=glow_col, outline="")

        dark_rgb = self.lerp_rgb(sky_rgb, (50, 60, 85), 0.45)
        dark_hex = f"#{dark_rgb[0]:02x}{dark_rgb[1]:02x}{dark_rgb[2]:02x}"
        lit_hex = "#F4F6FA"

        self.create_oval(cx - radius, cy - radius, cx + radius, cy + radius, fill=dark_hex, outline="")

        if phase < 0.015 or phase > 0.985:
            self.create_oval(
                cx - radius, cy - radius, cx + radius, cy + radius,
                outline=self.lerp_color(sky_rgb, (160, 175, 210), 0.35), width=1,
            )
            return

        steps = 48
        right_edge, left_edge = [], []
        theta = 2.0 * math.pi * phase
        k = math.cos(theta)

        for i in range(steps + 1):
            lat = -math.pi / 2 + (math.pi * i / steps)
            y = cy + radius * math.sin(lat)
            half_chord = radius * math.cos(lat)

            if phase <= 0.5:
                x_right = cx + half_chord
                x_left = cx + k * half_chord
            else:
                x_left = cx - half_chord
                x_right = cx - k * half_chord

            right_edge.append((x_right, y))
            left_edge.append((x_left, y))

        polygon_points = right_edge + left_edge[::-1]
        flat_points = [coord for pt in polygon_points for coord in pt]
        self.create_polygon(flat_points, fill=lit_hex, outline="", smooth=True)

        craters = [(-0.25, -0.2, 0.18), (0.3, -0.1, 0.14), (0.1, 0.35, 0.22), (-0.35, 0.25, 0.12)]
        for dx, dy, cr in craters:
            is_lit = (dx > k) if phase <= 0.5 else (dx < -k)
            if is_lit:
                px = cx + dx * radius
                py = cy + dy * radius
                r_c = cr * radius
                self.create_oval(px - r_c, py - r_c, px + r_c, py + r_c, fill="#DDE2EE", outline="")

    @staticmethod
    def is_new_year_period(dt: datetime.datetime) -> bool:
        return (dt.month == 12 and dt.day >= 20) or (dt.month == 1 and dt.day <= 15)

    def _draw_new_year_tree(self, cx, cy_base):
        """
        Пункт 3: Новогодняя ёлка с гирляндой и звездой БЕЗ непрозрачного ореола вокруг дерева.
        """
        # Ствол
        self.create_rectangle(cx - 5, cy_base - 12, cx + 5, cy_base + 8, fill="#4A2E1B", outline="")

        # 4 яруса пушистой хвои
        tiers = [
            (40, 32, 0),
            (33, 29, 20),
            (25, 27, 40),
            (17, 25, 58),
        ]
        for half_w, h_tier, y_off in tiers:
            yb = cy_base - y_off
            self.create_polygon(
                cx - half_w, yb,
                cx, yb - h_tier,
                cx + half_w, yb,
                fill="#14532D",
                outline="#166534",
            )

        # Разноцветные огоньки гирлянды
        garland_pts = [
            (-26, -7), (-12, -13), (4, -15), (21, -9),
            (-20, -27), (-5, -33), (12, -29),
            (-14, -46), (1, -51), (10, -45),
            (-7, -65), (5, -69),
        ]
        palette = ["#FF4D4D", "#FFD93D", "#38BDF8", "#4ADE80", "#F472B6", "#FB923C"]
        phase_idx = int(self.anim_phase * 4)

        for idx, (dx, dy) in enumerate(garland_pts):
            lx = cx + dx
            ly = cy_base + dy
            col = palette[(idx + phase_idx) % len(palette)]
            self.create_oval(lx - 4.2, ly - 4.2, lx + 4.2, ly + 4.2, fill=col, outline="")
            self.create_oval(lx - 1.8, ly - 1.8, lx + 1.8, ly + 1.8, fill="#FFFFFF", outline="")

        # Звезда на макушке (без фонового круга-ореола)
        star_y = cy_base - 85
        pulse = 1.0 + 0.18 * math.sin(self.anim_phase * 3.0)
        sr = 8.5 * pulse
        self.create_polygon(
            cx, star_y - sr,
            cx + sr * 0.35, star_y - sr * 0.35,
            cx + sr, star_y,
            cx + sr * 0.35, star_y + sr * 0.35,
            cx, star_y + sr,
            cx - sr * 0.35, star_y + sr * 0.35,
            cx - sr, star_y,
            cx - sr * 0.35, star_y - sr * 0.35,
            fill="#FEF08A",
            outline="#F59E0B",
        )

    def _draw_khrushchevki(self, dt: datetime.datetime, sun_alt_deg: float, bot_rgb):
        hour_f = dt.hour + dt.minute / 60.0 + dt.second / 3600.0
        is_snowy_roof = dt.month in (12, 1, 2, 3)

        if sun_alt_deg >= 5.0:
            lit_ratio = 0.0
        else:
            dusk_factor = min(1.0, (5.0 - sun_alt_deg) / 8.0)
            if 0.5 <= hour_f < 5.2:
                time_activity = 0.18
            elif 5.2 <= hour_f < 9.0:
                time_activity = 0.58
            elif 23.0 <= hour_f or hour_f < 0.5:
                time_activity = 0.42
            else:
                time_activity = 0.78
            lit_ratio = dusk_factor * time_activity

        time_slot = int(hour_f * 5) + dt.day * 37

        warm_window_palette = [
            (255, 230, 128),
            (255, 204, 102),
            (255, 243, 176),
            (255, 183, 77),
            (195, 228, 255),
        ]

        unlit_glass_rgb = self.lerp_rgb((24, 34, 52), bot_rgb, 0.38)
        unlit_glass_hex = f"#{unlit_glass_rgb[0]:02x}{unlit_glass_rgb[1]:02x}{unlit_glass_rgb[2]:02x}"

        specs = [
            (0.03, 78, 122, 104, 8, (194, 188, 176), 1),
            (0.17, 94, 108,  92, 7, (176, 186, 192), 1),
            (0.30, 104, 98,  84, 6, (198, 180, 168), 1),
            (0.62, 100, 106, 90, 7, (182, 188, 180), -1),
            (0.83, 80, 128, 106, 8, (192, 186, 178), -1),
        ]

        for b_idx, (x_rat, y_off, bw, bh, cols, base_wall_rgb, side_dir) in enumerate(specs):
            bx = int(self.w * x_rat)
            by = self.h - y_off
            top_y = by - bh

            wall_rgb = self.illuminate_surface(base_wall_rgb, sun_alt_deg, bot_rgb)
            side_base = (
                max(0, base_wall_rgb[0] - 28),
                max(0, base_wall_rgb[1] - 28),
                max(0, base_wall_rgb[2] - 24),
            )
            side_rgb = self.illuminate_surface(side_base, sun_alt_deg, bot_rgb)
            roof_rgb = self.illuminate_surface((70, 74, 82), sun_alt_deg, bot_rgb)
            seam_rgb = self.lerp_rgb(wall_rgb, side_rgb, 0.55)

            wall_hex = f"#{wall_rgb[0]:02x}{wall_rgb[1]:02x}{wall_rgb[2]:02x}"
            side_hex = f"#{side_rgb[0]:02x}{side_rgb[1]:02x}{side_rgb[2]:02x}"
            roof_hex = f"#{roof_rgb[0]:02x}{roof_rgb[1]:02x}{roof_rgb[2]:02x}"
            seam_hex = f"#{seam_rgb[0]:02x}{seam_rgb[1]:02x}{seam_rgb[2]:02x}"

            depth = 18 * side_dir
            if side_dir > 0:
                self.create_polygon(
                    bx + bw, top_y,
                    bx + bw + depth, top_y + 6,
                    bx + bw + depth, by - 2,
                    bx + bw, by,
                    fill=side_hex, outline="",
                )
            else:
                self.create_polygon(
                    bx, top_y,
                    bx + depth, top_y + 6,
                    bx + depth, by - 2,
                    bx, by,
                    fill=side_hex, outline="",
                )

            self.create_rectangle(bx, top_y, bx + bw, by, fill=wall_hex, outline=seam_hex)

            floor_h = (bh - 10) / 5.0
            for fl in range(1, 5):
                fy = int(top_y + 5 + fl * floor_h)
                self.create_line(bx + 1, fy, bx + bw - 1, fy, fill=seam_hex)

            self.create_rectangle(bx - 2, top_y - 5, bx + bw + 2, top_y, fill=roof_hex, outline="")
            self.create_rectangle(bx + 16, top_y - 11, bx + 28, top_y - 5, fill=side_hex, outline="")
            self.create_rectangle(bx + bw - 30, top_y - 11, bx + bw - 18, top_y - 5, fill=side_hex, outline="")

            if is_snowy_roof:
                snow_roof_rgb = self.illuminate_surface((240, 248, 255), sun_alt_deg, bot_rgb)
                snow_roof_hex = f"#{snow_roof_rgb[0]:02x}{snow_roof_rgb[1]:02x}{snow_roof_rgb[2]:02x}"
                self.create_rectangle(bx - 2, top_y - 5, bx + bw + 2, top_y - 2, fill=snow_roof_hex, outline="")

            pad_x = 8
            usable_w = bw - 2 * pad_x
            col_step = usable_w / cols
            win_w = max(6.0, col_step - 5.5)
            win_h = max(6.0, floor_h - 5.5)

            for fl in range(5):
                wy1 = top_y + 5 + fl * floor_h + 2.0
                wy2 = wy1 + win_h
                for c in range(cols):
                    wx1 = bx + pad_x + c * col_step + 2.0
                    wx2 = wx1 + win_w

                    apt_hash = ((b_idx + 1) * 131 + (fl + 1) * 31 + (c + 1) * 17 + time_slot * 7) % 100
                    threshold = int(lit_ratio * 100)

                    if apt_hash < threshold:
                        pal_idx = (b_idx * 7 + fl * 3 + c * 5) % len(warm_window_palette)
                        win_rgb = warm_window_palette[pal_idx]
                        win_hex = f"#{win_rgb[0]:02x}{win_rgb[1]:02x}{win_rgb[2]:02x}"
                        glow_hex = self.lerp_color(wall_rgb, win_rgb, 0.38)
                        self.create_rectangle(wx1 - 1.5, wy1 - 1.5, wx2 + 1.5, wy2 + 1.5, fill=glow_hex, outline="")
                        self.create_rectangle(wx1, wy1, wx2, wy2, fill=win_hex, outline="")
                    else:
                        self.create_rectangle(wx1, wy1, wx2, wy2, fill=unlit_glass_hex, outline="")

                    mid_x = (wx1 + wx2) / 2
                    self.create_line(mid_x, wy1, mid_x, wy2, fill=seam_hex)

            entrances = [bx + bw * 0.28, bx + bw * 0.72]
            for ex in entrances:
                self.create_rectangle(ex - 5, by - 12, ex + 5, by, fill="#2B303A", outline="")
                self.create_rectangle(ex - 8, by - 14, ex + 8, by - 12, fill=roof_hex, outline="")
                if sun_alt_deg < 2.0:
                    self.create_oval(ex - 2.5, by - 12, ex + 2.5, by - 8, fill="#FFD54F", outline="")

    def _draw_road_and_streetlights(self, sun_alt_deg: float, bot_rgb):
        asphalt_rgb = self.illuminate_surface((56, 62, 74), sun_alt_deg, bot_rgb)
        curb_rgb = self.illuminate_surface((135, 142, 154), sun_alt_deg, bot_rgb)
        stripe_rgb = self.illuminate_surface((225, 230, 238), sun_alt_deg, bot_rgb)

        asphalt_hex = f"#{asphalt_rgb[0]:02x}{asphalt_rgb[1]:02x}{asphalt_rgb[2]:02x}"
        curb_hex = f"#{curb_rgb[0]:02x}{curb_rgb[1]:02x}{curb_rgb[2]:02x}"
        stripe_hex = f"#{stripe_rgb[0]:02x}{stripe_rgb[1]:02x}{stripe_rgb[2]:02x}"

        road_slices = [
            (self.h - 102, int(self.w * 0.43), 12),
            (self.h - 80,  int(self.w * 0.46), 24),
            (self.h - 54,  int(self.w * 0.51), 42),
            (self.h - 26,  int(self.w * 0.57), 66),
            (self.h,       int(self.w * 0.63), 94),
        ]

        left_curb, right_curb, left_edge, right_edge = [], [], [], []
        for ry, rcx, half_w in road_slices:
            left_curb.append((rcx - half_w - 4.5, ry))
            right_curb.append((rcx + half_w + 4.5, ry))
            left_edge.append((rcx - half_w, ry))
            right_edge.append((rcx + half_w, ry))

        curb_poly = [coord for pt in (left_curb + right_curb[::-1]) for coord in pt]
        self.create_polygon(curb_poly, fill=curb_hex, outline="", smooth=True)

        road_poly = [coord for pt in (left_edge + right_edge[::-1]) for coord in pt]
        self.create_polygon(road_poly, fill=asphalt_hex, outline="", smooth=True)

        for i in range(len(road_slices) - 1):
            y1, x1, _ = road_slices[i]
            y2, x2, _ = road_slices[i + 1]
            mx1 = x1 + (x2 - x1) * 0.2
            my1 = y1 + (y2 - y1) * 0.2
            mx2 = x1 + (x2 - x1) * 0.75
            my2 = y1 + (y2 - y1) * 0.75
            self.create_line(mx1, my1, mx2, my2, fill=stripe_hex, width=i + 1)

        lamps = [
            (int(self.w * 0.41), self.h - 94, 26, 0.70, 1),
            (int(self.w * 0.44), self.h - 68, 34, 0.85, 1),
            (int(self.w * 0.48), self.h - 36, 44, 1.05, 1),
            (int(self.w * 0.61), self.h - 52, 38, 0.92, -1),
        ]
        pole_rgb = self.illuminate_surface((60, 68, 82), sun_alt_deg, bot_rgb)
        pole_hex = f"#{pole_rgb[0]:02x}{pole_rgb[1]:02x}{pole_rgb[2]:02x}"

        for lx, ly, ph, sc, arm_dir in lamps:
            self.create_line(lx, ly, lx, ly - ph, fill=pole_hex, width=max(2, int(3 * sc)))
            head_x = lx + int(10 * sc * arm_dir)
            head_y = ly - ph
            self.create_line(lx, ly - ph, head_x, head_y, fill=pole_hex, width=max(1, int(2 * sc)))

            if sun_alt_deg < 1.5:
                glow_col = self.lerp_color(asphalt_rgb, (255, 210, 115), 0.36)
                self.create_oval(
                    head_x - 16 * sc, ly - 5 * sc,
                    head_x + 22 * sc, ly + 7 * sc,
                    fill=glow_col, outline="",
                )
                lamp_glow = self.lerp_color(bot_rgb, (255, 225, 130), 0.42)
                self.create_oval(
                    head_x - 10 * sc, head_y - 10 * sc,
                    head_x + 10 * sc, head_y + 10 * sc,
                    fill=lamp_glow, outline="",
                )
                self.create_oval(
                    head_x - 3.5 * sc, head_y - 2.5 * sc,
                    head_x + 3.5 * sc, head_y + 2.5 * sc,
                    fill="#FFFBEB", outline="",
                )

    def _draw_monthly_landscape(self, dt: datetime.datetime, sun_alt_deg: float, bot_rgb):
        m = dt.month
        month_title, base_back, base_front, base_tree, tree_style, _, _ = self.MONTH_PROFILES.get(
            m, self.MONTH_PROFILES[1]
        )

        col_back_rgb = self.illuminate_surface(base_back, sun_alt_deg, bot_rgb)
        col_front_rgb = self.illuminate_surface(base_front, sun_alt_deg, bot_rgb)
        col_tree_rgb = self.illuminate_surface(base_tree, sun_alt_deg, bot_rgb)
        trunk_rgb = self.illuminate_surface((75, 52, 38), sun_alt_deg, bot_rgb)

        col_back = f"#{col_back_rgb[0]:02x}{col_back_rgb[1]:02x}{col_back_rgb[2]:02x}"
        col_front = f"#{col_front_rgb[0]:02x}{col_front_rgb[1]:02x}{col_front_rgb[2]:02x}"
        col_tree = f"#{col_tree_rgb[0]:02x}{col_tree_rgb[1]:02x}{col_tree_rgb[2]:02x}"
        col_trunk = f"#{trunk_rgb[0]:02x}{trunk_rgb[1]:02x}{trunk_rgb[2]:02x}"

        # 1. Дальний панорамный склон
        self.create_polygon(
            0, self.h,
            0, self.h - 92,
            int(self.w * 0.22), self.h - 128,
            int(self.w * 0.52), self.h - 82,
            int(self.w * 0.78), self.h - 118,
            self.w, self.h - 86,
            self.w, self.h,
            fill=col_back, outline="", smooth=True,
        )

        # 2. Пять пятиэтажных хрущёвок
        self._draw_khrushchevki(dt, sun_alt_deg, bot_rgb)

        # 3. Ближний склон двора
        self.create_polygon(
            0, self.h,
            0, self.h - 56,
            int(self.w * 0.32), self.h - 86,
            int(self.w * 0.68), self.h - 48,
            self.w, self.h - 68,
            self.w, self.h,
            fill=col_front, outline="", smooth=True,
        )

        if m == 3:
            thaw_rgb = self.illuminate_surface((88, 72, 58), sun_alt_deg, bot_rgb)
            thaw_hex = f"#{thaw_rgb[0]:02x}{thaw_rgb[1]:02x}{thaw_rgb[2]:02x}"
            for px, py, pw in [
                (int(self.w * 0.18), self.h - 32, 42),
                (int(self.w * 0.36), self.h - 52, 36),
                (int(self.w * 0.76), self.h - 28, 44),
            ]:
                self.create_oval(px - pw, py - 6, px + pw, py + 6, fill=thaw_hex, outline="")
        elif m == 8:
            hay_rgb = self.illuminate_surface((218, 175, 68), sun_alt_deg, bot_rgb)
            hay_hex = f"#{hay_rgb[0]:02x}{hay_rgb[1]:02x}{hay_rgb[2]:02x}"
            for hx, hy in [
                (int(self.w * 0.39), self.h - 68),
                (int(self.w * 0.74), self.h - 54),
                (int(self.w * 0.79), self.h - 46),
            ]:
                self.create_oval(hx - 14, hy - 12, hx + 14, hy + 8, fill=hay_hex, outline="")

        # 4. Дорога и уличные фонари
        self._draw_road_and_streetlights(sun_alt_deg, bot_rgb)

        # 5. Дворовые деревья между домами
        tree_positions = [
            (int(self.w * 0.15), self.h - 68, 1.35),
            (int(self.w * 0.28), self.h - 74, 1.20),
            (int(self.w * 0.40), self.h - 72, 1.15),
            (int(self.w * 0.59), self.h - 66, 1.30),
            (int(self.w * 0.74), self.h - 64, 1.40),
            (int(self.w * 0.81), self.h - 58, 1.25),
        ]
        for tx, ty, scale in tree_positions:
            self.create_rectangle(tx - 3, ty - 14, tx + 3, ty + 10, fill=col_trunk, outline="")
            if tree_style == "pine":
                for tier in range(3):
                    tw = (15 - tier * 3.2) * scale
                    th = 14 * scale
                    y_base = ty - tier * 9.5 * scale
                    self.create_polygon(
                        tx - tw, y_base,
                        tx, y_base - th,
                        tx + tw, y_base,
                        fill=col_tree, outline="",
                    )
            elif tree_style in ("bare", "bare_bud"):
                for dx, dy in [(-11, -20), (11, -19), (-5, -28), (7, -27)]:
                    self.create_line(tx, ty - 8, tx + dx * scale, ty + dy * scale, fill=col_trunk, width=2)
                    if tree_style == "bare_bud":
                        self.create_oval(
                            tx + dx * scale - 2.5, ty + dy * scale - 2.5,
                            tx + dx * scale + 2.5, ty + dy * scale + 2.5,
                            fill=col_tree, outline="",
                        )
            else:
                r = 13 * scale
                self.create_oval(tx - r, ty - 2.2 * r, tx + r, ty - 0.2 * r, fill=col_tree, outline="")
                self.create_oval(tx - 0.8 * r - 5, ty - 1.7 * r, tx + 0.5 * r - 5, ty - 0.1 * r, fill=col_tree, outline="")
                self.create_oval(tx - 0.5 * r + 5, ty - 1.7 * r, tx + 0.8 * r + 5, ty - 0.1 * r, fill=col_tree, outline="")

        if m in (5, 6, 7):
            fl_col = "#FDE047" if m == 5 else ("#F472B6" if m == 6 else "#60A5FA")
            for fx in range(45, self.w - 45, 65):
                if abs(fx - int(self.w * 0.56)) < 85:
                    continue
                fy = self.h - 16 - (fx % 19)
                self.create_oval(fx - 2.2, fy - 2.2, fx + 2.2, fy + 2.2, fill=fl_col, outline="")

        # 6. Сияющая новогодняя ёлка с 20 декабря по 15 января (без непрозрачного ореола)
        if self.is_new_year_period(dt):
            self._draw_new_year_tree(cx=int(self.w * 0.53), cy_base=self.h - 52)

        return month_title

    def _draw_subtle_weather_particles(self, month: int, top_rgb, bot_rgb):
        is_winter = month in (12, 1, 2)
        is_autumn = month in (9, 10, 11)
        if not (is_winter or is_autumn):
            return

        bg_mid = self.lerp_rgb(top_rgb, bot_rgb, 0.55)

        for idx, p in enumerate(self.particles):
            p["y"] += p["vy"]
            sway = math.sin(self.anim_phase * 1.8 + p["phase"]) * (0.45 if is_winter else 0.90)
            p["x"] = (p["x"] + (0.10 if is_winter else p["vx"]) + sway) % self.w

            if p["y"] > self.h - 20:
                p["y"] = 6.0
                p["x"] = (p["x"] + 89) % self.w

            px, py = p["x"], p["y"]
            sz = p["size"]

            if is_winter:
                snow_col = self.lerp_color(bg_mid, (245, 250, 255), 0.26)
                self.create_oval(px - sz, py - sz, px + sz, py + sz, fill=snow_col, outline="")
            else:
                leaf_base = (225, 145, 45) if (idx % 2 == 0) else (205, 85, 38)
                leaf_col = self.lerp_color(bg_mid, leaf_base, 0.28)
                dx = math.cos(self.anim_phase * 2.0 + p["phase"]) * 3.2
                self.create_oval(px - dx, py - 1.6, px + dx, py + 1.6, fill=leaf_col, outline="")

    def render_sky(self, dt: datetime.datetime):
        self.delete("all")
        self.anim_phase = (self.anim_phase + 0.12) % (200.0 * math.pi)

        hour_float = dt.hour + dt.minute / 60.0 + dt.second / 3600.0
        solar = SolarAstronomy.get_solar_params(dt)
        sun_alt = solar["altitude_deg"]
        sunrise_h = solar["sunrise_hour"]
        sunset_h = solar["sunset_hour"]

        top_rgb, bot_rgb, star_alpha = self.get_sky_palette_by_altitude(sun_alt, dt.month)

        # 1. Вертикальный градиент неба
        bands = 56
        band_h = self.h / bands
        for i in range(bands):
            t = i / (bands - 1)
            col = self.lerp_color(top_rgb, bot_rgb, t)
            y0 = int(i * band_h)
            y1 = int((i + 1) * band_h) + 1
            self.create_rectangle(0, y0, self.w, y1, fill=col, outline="")

        # 2. Только известные созвездия (с яркой подсветкой и подписью активного знака Луны)
        zodiac_name = self.draw_constellation_sky(dt, top_rgb, bot_rgb, star_alpha)

        # 3. Траектория Солнца
        day_duration = (sunset_h - sunrise_h) % 24.0
        if sun_alt >= -2.5 and day_duration > 0.5:
            sun_t = (hour_float - sunrise_h) / day_duration
            sun_t = max(-0.04, min(1.04, sun_t))
            sun_x = 90 + sun_t * (self.w - 180)

            alt_ratio = max(0.0, sun_alt) / 60.0
            horizon_y = self.h - 90
            sun_y = horizon_y - alt_ratio * (self.h - 175)

            sky_at_sun = self.lerp_rgb(top_rgb, bot_rgb, max(0.0, min(1.0, sun_y / self.h)))
            sun_core_col = "#FFD89B" if sun_alt < 4.0 else "#FFF6C5"
            sun_glow_rgb = (255, 145, 75) if sun_alt < 3.0 else (255, 220, 110)

            for glow_r, a in [(64, 0.16), (44, 0.32), (30, 0.58)]:
                g_col = self.lerp_color(sky_at_sun, sun_glow_rgb, a)
                self.create_oval(sun_x - glow_r, sun_y - glow_r, sun_x + glow_r, sun_y + glow_r, fill=g_col, outline="")
            self.create_oval(sun_x - 22, sun_y - 22, sun_x + 22, sun_y + 22, fill=sun_core_col, outline="")

        # 4. Траектория Луны
        phase, illum, phase_name = self.get_moon_phase(dt)
        night_duration = 24.0 - day_duration
        if sun_alt < 0.0 and night_duration > 0.5:
            moon_t = ((hour_float - sunset_h) % 24.0) / night_duration
            moon_t = max(0.0, min(1.0, moon_t))
            moon_x = 100 + moon_t * (self.w - 200)
            moon_y = (self.h - 105) - math.sin(moon_t * math.pi) * (self.h - 210)
            sky_at_moon = self.lerp_rgb(top_rgb, bot_rgb, max(0.0, min(1.0, moon_y / self.h)))
            self.draw_moon(moon_x, moon_y, radius=28, phase=phase, sky_rgb=sky_at_moon)
        else:
            self.draw_moon(self.w - 48, 44, radius=16, phase=phase, sky_rgb=top_rgb)

        # 5. Едва заметные полупрозрачные облака
        self._draw_translucent_clouds(sun_alt, top_rgb, bot_rgb)

        # 6. Пейзаж 12 месяцев, 5 хрущёвок, дорога и новогодняя ёлка
        month_title = self._draw_monthly_landscape(dt, sun_alt, bot_rgb)

        # 7. Едва заметный снег или осенний листопад
        self._draw_subtle_weather_particles(dt.month, top_rgb, bot_rgb)

        # 8. Текстовая сводка
        text_fg = "#FFFFFF" if sun_alt < 3.0 else "#0F2540"
        sr_str = SolarAstronomy.format_hour(sunrise_h)
        ss_str = SolarAstronomy.format_hour(sunset_h)

        self.create_text(
            22, 18,
            anchor="nw",
            text=f"{dt.strftime('%H:%M:%S')}  •  {dt.strftime('%d.%m.%Y')} ({month_title})",
            fill=text_fg,
            font=("Segoe UI Semibold", 11),
        )
        self.create_text(
            22, 42,
            anchor="nw",
            text=f"Луна: {phase_name} ({int(round(illum * 100))}%) в знаке {zodiac_name}  •  ☀ Восход {sr_str} — Закат {ss_str}  •  Высота Солнца: {sun_alt:+.1f}°",
            fill=text_fg,
            font=("Segoe UI", 9),
        )

        return sun_alt


class ShutdownTimerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Таймер выключения и перезагрузки ПК")

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        win_w = min(1120, screen_w - 20)
        win_h = min(1080, screen_h - 60)
        pos_x = max(0, (screen_w - win_w) // 2)
        pos_y = max(0, (screen_h - win_h - 40) // 2)

        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.root.minsize(900, 820)

        try:
            self.app_icon = create_sun_moon_icon()
            self.root.iconphoto(True, self.app_icon)
        except Exception:
            pass

        self.target_shutdown_dt: datetime.datetime | None = None
        self.action_mode = tk.StringVar(value="-s")
        self.sim_offset_hours = tk.DoubleVar(value=0.0)
        self.sim_offset_days = tk.IntVar(value=0)
        self._last_theme_is_night: bool | None = None

        self.hours_var = tk.StringVar(value="00")
        self.mins_var = tk.StringVar(value="30")
        self.secs_var = tk.StringVar(value="00")

        self._build_ui(win_w, win_h)
        self.detect_existing_windows_shutdown()
        self._sync_preview_display()
        self._tick()

    def _build_ui(self, win_w: int, win_h: int):
        self.main_frame = tk.Frame(self.root, padx=36, pady=12)
        self.main_frame.pack(fill="x", side="bottom")

        sky_h = max(440, win_h - 465)
        self.sky = AstronomicalSkyCanvas(self.root, width=win_w, height=sky_h)
        self.sky.pack(fill="both", expand=True, side="top")

        self.status_label = tk.Label(
            self.main_frame,
            text="Задайте время с помощью кнопок ниже и нажмите «Старт»",
            font=("Segoe UI", 9),
        )
        self.status_label.pack(pady=(0, 2))

        self.countdown_label = tk.Label(
            self.main_frame,
            text="00:30:00",
            font=("Segoe UI", 38, "bold"),
        )
        self.countdown_label.pack(pady=(0, 8))

        presets_frame = tk.Frame(self.main_frame)
        presets_frame.pack(fill="x", pady=(0, 12))
        self.preset_buttons = []

        add_buttons = [
            ("+15 мин", 15 * 60),
            ("+30 мин", 30 * 60),
            ("+1 час", 3600),
            ("+2 часа", 7200),
        ]
        for idx, (label, secs) in enumerate(add_buttons):
            btn = tk.Button(
                presets_frame,
                text=label,
                font=("Segoe UI Semibold", 9),
                relief="flat",
                bd=0,
                padx=8,
                pady=8,
                cursor="hand2",
                command=lambda s=secs: self.add_seconds_to_input(s),
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=4)
            presets_frame.columnconfigure(idx, weight=1)
            self.preset_buttons.append(btn)

        self.reset_time_btn = tk.Button(
            presets_frame,
            text="✕ Сброс",
            font=("Segoe UI Semibold", 9),
            relief="flat",
            bd=0,
            padx=10,
            pady=8,
            cursor="hand2",
            command=self.clear_input_time,
        )
        self.reset_time_btn.grid(row=0, column=len(add_buttons), sticky="ew", padx=4)
        presets_frame.columnconfigure(len(add_buttons), weight=1)

        self.input_container = tk.Frame(self.main_frame)
        self.input_container.pack(fill="x", pady=(0, 12))

        self.unit_widgets = []
        units_spec = [
            ("ЧАСЫ", self.hours_var, 3600),
            ("МИНУТЫ", self.mins_var, 60),
            ("СЕКУНДЫ", self.secs_var, 1),
        ]

        for col, (title, var, step_sec) in enumerate(units_spec):
            card = tk.Frame(self.input_container, padx=10, pady=6)
            card.grid(row=0, column=col, sticky="ew", padx=4)
            self.input_container.columnconfigure(col, weight=1)

            lbl = tk.Label(card, text=title, font=("Segoe UI Semibold", 8))
            lbl.pack(anchor="center", pady=(0, 2))

            row_box = tk.Frame(card)
            row_box.pack(fill="x")

            btn_minus = tk.Button(
                row_box,
                text="−",
                font=("Segoe UI", 14, "bold"),
                width=3,
                relief="flat",
                bd=0,
                cursor="hand2",
                command=lambda s=-step_sec: self.add_seconds_to_input(s),
            )
            btn_minus.pack(side="left", padx=(0, 4))

            entry = tk.Entry(
                row_box,
                textvariable=var,
                font=("Segoe UI", 18, "bold"),
                justify="center",
                width=4,
                relief="flat",
                bd=0,
            )
            entry.pack(side="left", fill="x", expand=True, ipady=2)
            entry.bind("<FocusOut>", lambda e: self._normalize_manual_entries())
            entry.bind("<Return>", lambda e: self._normalize_manual_entries())
            entry.bind(
                "<MouseWheel>",
                lambda e, s=step_sec: self.add_seconds_to_input(s if e.delta > 0 else -s),
            )

            btn_plus = tk.Button(
                row_box,
                text="+",
                font=("Segoe UI", 14, "bold"),
                width=3,
                relief="flat",
                bd=0,
                cursor="hand2",
                command=lambda s=step_sec: self.add_seconds_to_input(s),
            )
            btn_plus.pack(side="right", padx=(4, 0))

            self.unit_widgets.append((card, lbl, row_box, btn_minus, entry, btn_plus))

        self.mode_toggle = SegmentedToggle(
            self.main_frame,
            variable=self.action_mode,
            command=self._on_mode_changed,
            height=42,
        )
        self.mode_toggle.pack(fill="x", pady=(0, 14))

        actions_frame = tk.Frame(self.main_frame)
        actions_frame.pack(fill="x", pady=(0, 12))
        actions_frame.columnconfigure(0, weight=68, uniform="act")
        actions_frame.columnconfigure(1, weight=32, uniform="act")

        self.start_btn = tk.Button(
            actions_frame,
            text="▶  Старт",
            font=("Segoe UI Semibold", 15),
            relief="flat",
            bd=0,
            pady=18,
            cursor="hand2",
            justify="center",
            command=self.start_custom_timer,
        )
        self.start_btn.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.cancel_btn = tk.Button(
            actions_frame,
            text="⏹  Отмена",
            font=("Segoe UI Semibold", 15),
            relief="flat",
            bd=0,
            pady=18,
            cursor="hand2",
            justify="center",
            command=self.cancel_shutdown,
        )
        self.cancel_btn.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        ModernTooltip(
            self.start_btn,
            lambda: (
                "Запустить системный таймер выключения ПК\n"
                "Компьютер автоматически завершит работу по истечении времени"
                if self.action_mode.get() == "-s"
                else "Запустить системный таймер перезагрузки ПК\n"
                "Компьютер автоматически перезагрузится по истечении времени"
            ),
        )
        ModernTooltip(
            self.cancel_btn,
            "Отменить активный системный таймер (shutdown /a)\n"
            "Предотвращает запланированное выключение или перезагрузку",
        )

        sim_frame = tk.Frame(self.main_frame)
        sim_frame.pack(fill="x", side="bottom", pady=(4, 2))
        sim_frame.columnconfigure(0, weight=1)
        sim_frame.columnconfigure(1, weight=1)

        self.sim_time_lbl = tk.Label(
            sim_frame,
            text="Часы (±12ч)",
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        self.sim_time_lbl.grid(row=0, column=0, sticky="w", padx=(2, 8), pady=(0, 2))
        self.sim_time_lbl.bind("<Double-Button-1>", self._reset_simulation)

        self.sim_date_lbl = tk.Label(
            sim_frame,
            text="Дата (±180д)",
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        self.sim_date_lbl.grid(row=0, column=1, sticky="w", padx=(8, 2), pady=(0, 2))
        self.sim_date_lbl.bind("<Double-Button-1>", self._reset_simulation)

        self.sim_time_scale = tk.Scale(
            sim_frame,
            from_=-12,
            to=12,
            resolution=0.1,
            orient="horizontal",
            variable=self.sim_offset_hours,
            showvalue=False,
            highlightthickness=0,
            bd=0,
            width=14,
            sliderlength=28,
            sliderrelief="flat",
            cursor="hand2",
            command=self._on_sim_change,
        )
        self.sim_time_scale.grid(row=1, column=0, sticky="ew", padx=(0, 8), ipady=2)

        self.sim_season_scale = tk.Scale(
            sim_frame,
            from_=-180,
            to=180,
            resolution=1,
            orient="horizontal",
            variable=self.sim_offset_days,
            showvalue=False,
            highlightthickness=0,
            bd=0,
            width=14,
            sliderlength=28,
            sliderrelief="flat",
            cursor="hand2",
            command=self._on_sim_change,
        )
        self.sim_season_scale.grid(row=1, column=1, sticky="ew", padx=(8, 0), ipady=2)

        self.extra_containers = [
            presets_frame,
            self.input_container,
            actions_frame,
            sim_frame,
        ]

    def _get_input_total_seconds(self) -> int:
        try:
            h = max(0, int(self.hours_var.get() or 0))
        except ValueError:
            h = 0
        try:
            m = max(0, int(self.mins_var.get() or 0))
        except ValueError:
            m = 0
        try:
            s = max(0, int(self.secs_var.get() or 0))
        except ValueError:
            s = 0
        return h * 3600 + m * 60 + s

    def _set_input_from_seconds(self, total_seconds: int):
        total_seconds = max(0, min(99 * 3600 + 59 * 60 + 59, int(total_seconds)))
        h = total_seconds // 3600
        m = (total_seconds % 3600) // 60
        s = total_seconds % 60
        self.hours_var.set(f"{h:02d}")
        self.mins_var.set(f"{m:02d}")
        self.secs_var.set(f"{s:02d}")
        self._sync_preview_display()

    def _normalize_manual_entries(self):
        total = self._get_input_total_seconds()
        self._set_input_from_seconds(total)

    def add_seconds_to_input(self, delta_seconds: int):
        current = self._get_input_total_seconds()
        new_total = max(0, current + delta_seconds)
        self._set_input_from_seconds(new_total)
        if self.target_shutdown_dt is None:
            h, m, s = new_total // 3600, (new_total % 3600) // 60, new_total % 60
            self.status_label.config(
                text=f"Выбрано время: {h:02d}:{m:02d}:{s:02d} — нажмите «Старт»"
            )

    def clear_input_time(self):
        self._set_input_from_seconds(0)
        if self.target_shutdown_dt is None:
            self.status_label.config(text="Время сброшено на 00:00:00")

    def _sync_preview_display(self):
        if self.target_shutdown_dt is None:
            total = self._get_input_total_seconds()
            h = total // 3600
            m = (total % 3600) // 60
            s = total % 60
            self.countdown_label.config(text=f"{h:02d}:{m:02d}:{s:02d}")

    def _on_mode_changed(self):
        self._last_theme_is_night = None
        self.update_visual_theme(force_widgets=True)

    def _reset_simulation(self, _=None):
        self.sim_offset_hours.set(0.0)
        self.sim_offset_days.set(0)
        self._on_sim_change()

    def _on_sim_change(self, _=None):
        h_off = self.sim_offset_hours.get()
        d_off = self.sim_offset_days.get()

        if abs(h_off) < 0.05:
            self.sim_time_lbl.config(text="Часы (±12ч)")
        else:
            self.sim_time_lbl.config(text=f"Часы ({h_off:+.1f}ч • 2×клик сброс)")

        if d_off == 0:
            self.sim_date_lbl.config(text="Дата (±180д)")
        else:
            self.sim_date_lbl.config(text=f"Дата ({d_off:+d}д • 2×клик сброс)")

        self.update_visual_theme()

    def detect_existing_windows_shutdown(self):
        ps_script = r"""
        $ErrorActionPreference = 'SilentlyContinue'
        $ev = Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='User32'; Id=1074,1075} -MaxEvents 1
        if ($ev -and $ev.Id -eq 1074) {
            $created = [DateTimeOffset]::new($ev.TimeCreated.ToUniversalTime()).ToUnixTimeSeconds()
            $msg = $ev.Message -replace "`r|`n", " "
            Write-Output "EVENT1074|$created|$msg"
        }
        """
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=3.5,
                startupinfo=startupinfo,
            )
            output = res.stdout.strip()
            if output.startswith("EVENT1074|"):
                parts = output.split("|", 2)
                msg = parts[2] if len(parts) > 2 else ""

                match_ts = re.search(r"TARGET_TS:(\d+)", msg)
                now_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp())

                if match_ts:
                    target_ts = int(match_ts.group(1))
                    if target_ts > now_ts:
                        self.target_shutdown_dt = datetime.datetime.fromtimestamp(target_ts)
                        rem = target_ts - now_ts
                        self._set_input_from_seconds(rem)
                        self.status_label.config(
                            text="⚡ Подхвачен активный таймер из журнала событий Windows!"
                        )
        except Exception:
            pass

    def schedule_system_shutdown(self, seconds: int):
        seconds = max(1, int(seconds))
        target_dt = datetime.datetime.now() + datetime.timedelta(seconds=seconds)
        target_ts = int(target_dt.astimezone(datetime.timezone.utc).timestamp())
        mode = self.action_mode.get()

        self._run_hidden(["shutdown", "/a"])

        comment = f"SmartShutdownTimer TARGET_TS:{target_ts}"
        code = self._run_hidden(["shutdown", mode, "/t", str(seconds), "/c", comment])

        if code == 0:
            self.target_shutdown_dt = target_dt
            action_str = "Выключение ПК" if mode == "-s" else "Перезагрузка ПК"
            self.status_label.config(
                text=f"✅ ТАЙМЕР АКТИВЕН: {action_str} в {target_dt.strftime('%H:%M:%S (%d.%m)')}"
            )
            self.update_visual_theme(force_widgets=True)
        else:
            messagebox.showerror(
                "Ошибка Windows",
                f"Не удалось запланировать таймер (код {code}).",
            )

    def start_custom_timer(self):
        self._normalize_manual_entries()
        total = self._get_input_total_seconds()
        if total <= 0:
            messagebox.showwarning(
                "Время не выбрано",
                "Пожалуйста, добавьте время кнопками (+15 мин, +1 час) или введите его вручную.",
            )
            return
        self.schedule_system_shutdown(total)

    def cancel_shutdown(self):
        code = self._run_hidden(["shutdown", "/a"])
        self.target_shutdown_dt = None
        self._sync_preview_display()
        if code == 0:
            self.status_label.config(text="🛑 Таймер остановлен! Выключение компьютера отменено.")
        else:
            self.status_label.config(text="Нет запущенных системных таймеров (отмена не требуется).")
        self.update_visual_theme(force_widgets=True)

    @staticmethod
    def _run_hidden(cmd_list):
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        res = subprocess.run(cmd_list, capture_output=True, startupinfo=startupinfo)
        return res.returncode

    def update_visual_theme(self, force_widgets=False):
        now_dt = datetime.datetime.now() + datetime.timedelta(
            days=self.sim_offset_days.get(),
            hours=self.sim_offset_hours.get(),
        )
        sun_alt = self.sky.render_sky(now_dt)
        is_night = (sun_alt < -1.0)

        if not force_widgets and self._last_theme_is_night == is_night:
            return
        self._last_theme_is_night = is_night

        if is_night:
            bg_main = "#0F1424"
            bg_card = "#1A2238"
            bg_btn_sub = "#25304D"
            fg_primary = "#F0F4FF"
            fg_muted = "#8E9CC0"
            fg_subtle = "#4B5B82"
            trough_subtle = "#161F36"
            accent = "#3B82F6" if self.action_mode.get() == "-s" else "#0EA5E9"
            danger = "#DC2626"
        else:
            bg_main = "#F2F7FD"
            bg_card = "#E1ECF9"
            bg_btn_sub = "#C9DDF6"
            fg_primary = "#0F2540"
            fg_muted = "#486588"
            fg_subtle = "#8AA4C2"
            trough_subtle = "#DCE8F7"
            accent = "#1D6CE0" if self.action_mode.get() == "-s" else "#0284C7"
            danger = "#D93838"

        self.root.configure(bg=bg_main)
        self.main_frame.configure(bg=bg_main)
        for frame in self.extra_containers:
            frame.configure(bg=bg_main)

        self.status_label.configure(
            bg=bg_main,
            fg="#34D399" if (self.target_shutdown_dt and is_night)
            else ("#059669" if self.target_shutdown_dt else fg_muted),
        )
        self.countdown_label.configure(bg=bg_main, fg=fg_primary)

        for lbl in (self.sim_time_lbl, self.sim_date_lbl):
            lbl.configure(bg=bg_main, fg=fg_subtle)

        for scale in (self.sim_time_scale, self.sim_season_scale):
            scale.configure(
                bg=bg_main,
                fg=fg_subtle,
                troughcolor=trough_subtle,
                activebackground=accent,
            )

        for btn in self.preset_buttons:
            btn.configure(bg=bg_card, fg=fg_primary, activebackground=accent, activeforeground="#FFFFFF")

        self.reset_time_btn.configure(
            bg=bg_card,
            fg=danger if not is_night else "#F87171",
            activebackground=danger,
            activeforeground="#FFFFFF",
        )

        for card, lbl, row_box, btn_m, entry, btn_p in self.unit_widgets:
            card.configure(bg=bg_card)
            lbl.configure(bg=bg_card, fg=fg_muted)
            row_box.configure(bg=bg_card)
            entry.configure(bg=bg_card, fg=fg_primary, insertbackground=fg_primary)
            for b in (btn_m, btn_p):
                b.configure(
                    bg=bg_btn_sub,
                    fg=fg_primary,
                    activebackground=accent,
                    activeforeground="#FFFFFF",
                )

        self.mode_toggle.set_palette(
            bg_parent=bg_main,
            track_col=bg_card,
            active_col=accent,
            text_active="#FFFFFF",
            text_inactive=fg_muted,
        )

        self.start_btn.configure(
            bg=accent,
            fg="#FFFFFF",
            activebackground="#2563EB",
            activeforeground="#FFFFFF",
        )
        self.cancel_btn.configure(
            bg=danger,
            fg="#FFFFFF",
            activebackground="#B91C1C",
            activeforeground="#FFFFFF",
        )

    def _tick(self):
        if self.target_shutdown_dt is not None:
            remaining = int((self.target_shutdown_dt - datetime.datetime.now()).total_seconds())
            if remaining > 0:
                h = remaining // 3600
                m = (remaining % 3600) // 60
                s = remaining % 60
                self.countdown_label.config(text=f"{h:02d}:{m:02d}:{s:02d}")
            else:
                self.countdown_label.config(text="00:00:00")
                self.target_shutdown_dt = None
        else:
            self._sync_preview_display()

        self.update_visual_theme()
        self.root.after(100, self._tick)


if __name__ == "__main__":
    root = tk.Tk()
    app = ShutdownTimerApp(root)
    root.mainloop()