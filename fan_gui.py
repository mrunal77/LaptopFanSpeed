#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk
import math
import os
import glob

SYSFS_HWMON = "/sys/class/hwmon"


def find_fan():
    for hwmon in sorted(glob.glob(f"{SYSFS_HWMON}/hwmon*")):
        for i in range(1, 5):
            path = f"{hwmon}/fan{i}_input"
            label_path = f"{hwmon}/fan{i}_label"
            try:
                with open(path) as f:
                    speed = int(f.read().strip())
                try:
                    with open(label_path) as f:
                        label = f.read().strip()
                except:
                    label = f"fan{i}"
                return speed, label, hwmon, i
            except:
                continue
    return None, None, None, None


def read_sysfs_int(path):
    try:
        with open(path) as f:
            return int(f.read().strip())
    except:
        return None


def write_sysfs(path, val):
    try:
        with open(path, "w") as f:
            f.write(str(val))
        return True
    except:
        return False


def speed_color(rpm):
    if rpm is None or rpm == 0:
        return "#555555"
    if rpm < 2000:
        return "#00cc66"
    if rpm < 3500:
        return "#66cc00"
    if rpm < 5000:
        return "#cccc00"
    return "#ff4444"


class FanSpeedGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Fan Speed Monitor")
        self.root.resizable(False, False)
        if os.environ.get("DISPLAY") is None:
            raise RuntimeError("No DISPLAY available")

        W, H = 380, 510
        self.cx, self.cy = W // 2, 180
        self.base_r = 105
        self.bg = "#121212"

        self.canvas = tk.Canvas(self.root, width=W, height=H,
                                bg=self.bg, highlightthickness=0)
        self.canvas.pack()

        self.angle = 0.0
        self.vis_rpm = 0.0
        self.target_rpm = 0
        self.label = ""
        self.fan_hwmon = None
        self.fan_index = None
        self.control_available = False
        self.writable = False
        self.slider_active = False
        self.fan_arts = []

        self._build_static()
        self._build_anim()
        self._probe_control()
        self._build_controls()
        self._tick()
        self.root.mainloop()

    def _probe_control(self):
        if self.fan_hwmon is None or self.fan_index is None:
            return
        idx = self.fan_index
        pwm_path = f"{self.fan_hwmon}/pwm{idx}"
        enable_path = f"{self.fan_hwmon}/pwm{idx}_enable"
        self.control_available = os.path.exists(pwm_path)
        self.writable = self.control_available and os.access(pwm_path, os.W_OK)

    def _build_static(self):
        c = self.canvas
        cx, cy, r = self.cx, self.cy, self.base_r

        c.create_oval(cx - r, cy - r, cx + r, cy + r,
                      outline="#2a2a2a", width=3)
        for deg in range(0, 360, 30):
            a = math.radians(deg)
            c.create_line(
                cx + r * 0.85 * math.cos(a),
                cy + r * 0.85 * math.sin(a),
                cx + r * math.cos(a),
                cy + r * math.sin(a),
                fill="#1e1e1e", width=1)

        self.rpm_text = c.create_text(
            cx, 345, text="RPM: --", fill="#888888",
            font=("Helvetica", 26, "bold"))
        self.label_text = c.create_text(
            cx, 378, text="", fill="#555555",
            font=("Helvetica", 13))

    def _build_anim(self):
        c = self.canvas
        self.fan_arts = []
        for _ in range(4):
            art = c.create_polygon(0, 0, 0, 0, 0, 0, 0, 0,
                                   fill="#2a7fff", outline="#5a9fff",
                                   width=1.5, smooth=True)
            self.fan_arts.append(art)
        self.hub = c.create_oval(
            self.cx - 14, self.cy - 14, self.cx + 14, self.cy + 14,
            fill="#333333", outline="#888888", width=2)
        self.hub_inner = c.create_oval(
            self.cx - 6, self.cy - 6, self.cx + 6, self.cy + 6,
            fill="#555555", outline="#aaaaaa", width=1)

    def _build_controls(self):
        cx = self.cx
        y0 = 415

        self.ctrl_frame = tk.Frame(self.root, bg=self.bg)
        self.ctrl_frame.pack()

        self.ctrl_label = tk.Label(
            self.ctrl_frame,
            text="",
            bg=self.bg, fg="#888888",
            font=("Helvetica", 12))
        self.ctrl_label.pack()

        self.slider_var = tk.IntVar(value=0)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TScale", background=self.bg, troughcolor="#2a2a2a",
                        lightcolor="#444444", darkcolor="#444444")

        self.scale = ttk.Scale(
            self.ctrl_frame, from_=0, to=255,
            orient=tk.HORIZONTAL, length=280,
            variable=self.slider_var,
            state=tk.DISABLED,
            command=self._on_slider)
        self.scale.pack(pady=(4, 0))

        self.slider_val_label = tk.Label(
            self.ctrl_frame,
            text="",
            bg=self.bg, fg="#666666",
            font=("Helvetica", 10))
        self.slider_val_label.pack()

        self.auto_btn = tk.Button(
            self.ctrl_frame,
            text="Set Auto Mode",
            bg="#333333", fg="#aaaaaa",
            relief=tk.FLAT, padx=10, pady=4,
            state=tk.DISABLED,
            command=self._set_auto,
            font=("Helvetica", 10))
        self.auto_btn.pack(pady=(6, 0))

    def _blade_coords(self, base_angle):
        cx, cy, L, W = self.cx, self.cy, 85, 26
        a = math.radians(base_angle)
        tip_x = cx + L * math.cos(a)
        tip_y = cy + L * math.sin(a)
        p1x = cx + W * math.cos(a + math.radians(100))
        p1y = cy + W * math.sin(a + math.radians(100))
        p2x = cx + W * math.cos(a - math.radians(100))
        p2y = cy + W * math.sin(a - math.radians(100))
        return [tip_x, tip_y, p1x, p1y, cx, cy, p2x, p2y]

    def _animate(self):
        if self.target_rpm > 0:
            self.vis_rpm = self.vis_rpm * 0.85 + self.target_rpm * 0.15
        else:
            self.vis_rpm *= 0.92
            if self.vis_rpm < 0.5:
                self.vis_rpm = 0.0

        degrees_per_frame = max(self.vis_rpm / 60 * 6, 0)
        self.angle = (self.angle + degrees_per_frame) % 360

        for i, art in enumerate(self.fan_arts):
            coords = self._blade_coords(self.angle + i * 90)
            self.canvas.coords(art, *coords)

        clr = speed_color(self.target_rpm)
        for art in self.fan_arts:
            self.canvas.itemconfig(art, fill=clr,
                                   outline=clr if self.target_rpm else "#555555")

    def _on_slider(self, val):
        if not self.slider_active:
            return
        pwm = int(float(val))
        self.slider_val_label.config(text=f"PWM: {pwm}  ({pwm * 100 // 255}%)")
        if self.writable and self.fan_hwmon and self.fan_index:
            write_sysfs(f"{self.fan_hwmon}/pwm{self.fan_index}", pwm)

    def _set_auto(self):
        if self.fan_hwmon and self.fan_index:
            ok = write_sysfs(f"{self.fan_hwmon}/pwm{self.fan_index}_enable", 2)
            if ok:
                self.scale.config(state=tk.DISABLED)
                self.auto_btn.config(state=tk.DISABLED, text="Auto Mode")
                self.slider_active = False
                self.ctrl_label.config(text="Fan control: automatic")

    def _update_controls(self):
        if not self.control_available:
            self.ctrl_label.config(
                text="No manual fan control available on this system",
                fg="#666666")
            return

        enable_path = f"{self.fan_hwmon}/pwm{self.fan_index}_enable"
        pwm_path = f"{self.fan_hwmon}/pwm{self.fan_index}"
        enable = read_sysfs_int(enable_path)

        if enable is None:
            self.scale.config(state=tk.DISABLED)
            self.auto_btn.config(state=tk.DISABLED)
            self.slider_active = False
            return

        if enable == 2:
            self.scale.config(state=tk.DISABLED)
            self.auto_btn.config(state=tk.NORMAL, text="Already in Auto Mode")
            self.slider_active = False

            if self.target_rpm and self.target_rpm > 0:
                self.ctrl_label.config(
                    text=f"Fan control: automatic  ({self.target_rpm} RPM)",
                    fg="#888888")
            else:
                self.ctrl_label.config(
                    text="Fan control: automatic",
                    fg="#888888")
        elif enable == 1:
            current_pwm = read_sysfs_int(pwm_path)
            if current_pwm is not None:
                self.slider_var.set(current_pwm)
                self.slider_val_label.config(
                    text=f"PWM: {current_pwm}  ({current_pwm * 100 // 255}%)")
            self.scale.config(state=tk.NORMAL)
            self.auto_btn.config(state=tk.NORMAL, text="Switch to Auto Mode")
            self.slider_active = True
            self.ctrl_label.config(
                text="Fan control: manual  (drag to adjust)",
                fg="#cccc00")

            if not self.writable:
                self.scale.config(state=tk.DISABLED)
                self.auto_btn.config(state=tk.DISABLED)
                self.slider_active = False
                self.ctrl_label.config(
                    text="Fan control: manual  (run as root to control)",
                    fg="#cc8800")

    def _tick(self):
        speed, self.label, self.fan_hwmon, self.fan_index = find_fan()
        if speed is not None:
            self.target_rpm = speed
            self.canvas.itemconfig(self.rpm_text, text=f"RPM: {speed}",
                                   fill=speed_color(speed))
            self.canvas.itemconfig(self.label_text,
                                   text=f"{self.label}" if self.label else "")
        else:
            self.target_rpm = 0
            self.canvas.itemconfig(self.rpm_text, text="RPM: --", fill="#888888")
            self.canvas.itemconfig(self.label_text, text="(no fan detected)")

        self._probe_control()
        self._update_controls()

        if self.target_rpm > 0 or self.vis_rpm > 1:
            self._animate()

        self.root.after(30, self._tick)


if __name__ == "__main__":
    try:
        FanSpeedGUI()
    except RuntimeError as e:
        print(f"Error: {e}")
        print("Run this on a system with a graphical display.")
    except KeyboardInterrupt:
        pass
