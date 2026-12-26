
import tkinter as tk
from tkinter import ttk
import pygame
import vgamepad as vg
import time
import random
import json
import os

## ==================== CONFIG ====================

CONFIG_FILE = "config.json"

DEFAULT_CONFIG = {
    "controller_type": "PS5",
    "axis": 4,
    "interval": 5.0,
    "random_enabled": True,
    "random_amount": 0.5,
    "press_duration": 0.12
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                saved = json.load(f)
                return {**DEFAULT_CONFIG, **saved}
        except Exception:
            pass

    return DEFAULT_CONFIG.copy()

config = load_config()

## ==================== INITIALISE ====================

pygame.init()
pygame.joystick.init()

controller = None
connected_controllers = {}

running = False
was_pressed = False
trigger_down = False

next_tap = 0
release_at = 0
last_interval = 0

virtual_pad = None

## ==================== GUI ====================

root = tk.Tk()
root.title("MEAKZ Controller")
root.geometry("440x650")
root.resizable(False, False)
root.configure(bg="#17191f")

style = ttk.Style()
style.theme_use("clam")

style.configure(
    "TCombobox",
    fieldbackground="#252833",
    background="#252833",
    foreground="white"
)

def label(text, size=10, colour="#ffffff"):
    return tk.Label(
        root,
        text=text,
        font=("Segoe UI", size),
        bg="#17191f",
        fg=colour
    )

def set_status(text, colour="#aaaaaa"):
    status_label.config(text=text, fg=colour)

## ==================== CONFIG SAVING ====================

def save_config():
    try:
        config["controller_type"] = type_var.get()
        config["axis"] = int(axis_var.get())
        config["interval"] = float(interval_var.get())
        config["random_enabled"] = random_var.get()
        config["random_amount"] = float(random_amount_var.get())
        config["press_duration"] = float(duration_var.get()) / 1000

        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=4)

        set_status("Configuration saved", "#55dd88")

    except (ValueError, OSError) as exc:
        set_status(f"Save error: {exc}", "#ff5555")

## ==================== START / STOP ====================

def toggle_running():
    global running, next_tap, trigger_down

    if running:
        stop_running()
        return

    if not controller or not controller.get_init():
        set_status("Connect a controller first", "#ff5555")
        return

    running = True
    trigger_down = False
    next_tap = time.monotonic()

    start_button.config(
        text="STOP AUTO-TAP",
        bg="#a83232"
    )

    set_status("AUTO-TAP ACTIVE", "#55dd88")

def stop_running():
    global running, trigger_down

    running = False
    trigger_down = False

    if virtual_pad:
        try:
            virtual_pad.left_trigger(value=0)
            virtual_pad.update()
        except Exception:
            pass

    start_button.config(
        text="START AUTO-TAP",
        bg="#285c42"
    )

    set_status("Stopped", "#aaaaaa")

## ==================== CONTROLLER DETECTION ====================

def refresh_controllers():
    global connected_controllers, controller

    try:
        pygame.event.pump()

        new_controllers = {}

        for i in range(pygame.joystick.get_count()):
            try:
                joy = pygame.joystick.Joystick(i)
                joy.init()

                instance_id = joy.get_instance_id()
                new_controllers[instance_id] = joy.get_name()

            except pygame.error:
                continue

        connected_controllers = new_controllers

        devices = [
            f"{instance_id}: {name}"
            for instance_id, name in connected_controllers.items()
        ]

        previous = device_var.get()
        device_box["values"] = devices

        if previous in devices:
            device_var.set(previous)

        elif devices:
            device_box.current(0)

            if not running:
                select_controller()

        else:
            device_var.set("")

            if not running:
                controller = None
                controller_label.config(text="No controller connected")
                set_status("No controllers connected", "#ff5555")

        if controller:
            try:
                if not controller.get_init():
                    if running:
                        stop_running()

                    controller = None
                    controller_label.config(text="Controller disconnected")

            except pygame.error:
                if running:
                    stop_running()

                controller = None

    except pygame.error as exc:
        set_status(f"Detection error: {exc}", "#ff5555")

    root.after(2000, refresh_controllers)

def select_controller(event=None):
    global controller, was_pressed

    if running:
        return

    selected = device_var.get()

    if not selected:
        return

    try:
        instance_id = int(selected.split(":")[0])

        for i in range(pygame.joystick.get_count()):
            joy = pygame.joystick.Joystick(i)
            joy.init()

            if joy.get_instance_id() == instance_id:
                controller = joy
                was_pressed = False

                controller_label.config(text=joy.get_name())
                set_status("Controller connected", "#55dd88")
                return

        controller = None
        controller_label.config(text="Controller unavailable")
        set_status("Reconnect controller", "#ff5555")

    except (pygame.error, ValueError):
        controller = None
        set_status("Could not select controller", "#ff5555")

## ==================== RANDOM INTERVAL ====================

def get_next_interval():
    base = float(interval_var.get())

    if random_var.get():
        variation = float(random_amount_var.get())

        return random.uniform(
            max(0.1, base - variation),
            base + variation
        )

    return base

## ==================== AUTO TAP ENGINE ====================

def update():
    global was_pressed, next_tap
    global release_at, trigger_down, last_interval

    try:
        pygame.event.pump()

        if controller and controller.get_init():

            axis = int(axis_var.get())

            if controller.get_numaxes() > axis:
                raw = controller.get_axis(axis)

                l2_value = (
                    (raw + 1.0) / 2.0 if raw < -0.2 else raw
                )

                pressed = l2_value >= 0.65

                if pressed and not was_pressed:
                    toggle_running()

                was_pressed = pressed

        now = time.monotonic()

        if running:

            if not trigger_down and now >= next_tap:

                virtual_pad.left_trigger(value=255)
                virtual_pad.update()

                trigger_down = True

                release_at = (
                    now + float(duration_var.get()) / 1000
                )

                last_interval = get_next_interval()
                next_tap = now + last_interval

                interval_display.config(
                    text=f"Next interval: {last_interval:.2f}s"
                )

            if trigger_down and now >= release_at:

                virtual_pad.left_trigger(value=0)
                virtual_pad.update()

                trigger_down = False

    except Exception as exc:
        stop_running()
        set_status(f"Error: {exc}", "#ff5555")

    root.after(10, update)

## ==================== UI LAYOUT ====================

label("MEAKZ CONTROLLER", 21).pack(pady=(20, 2))

label(
    "CONTROLLER AUTOMATION",
    9,
    "#888888"
).pack(pady=(0, 15))

controller_label = label(
    "No controller selected",
    10,
    "#55dd88"
)
controller_label.pack()

label("CONNECTED DEVICES").pack(pady=(15, 5))

device_var = tk.StringVar()

device_box = ttk.Combobox(
    root,
    textvariable=device_var,
    state="readonly",
    width=38
)
device_box.pack()

device_box.bind(
    "<<ComboboxSelected>>",
    select_controller
)

type_var = tk.StringVar(
    value=config["controller_type"]
)

label("CONTROLLER TYPE").pack(pady=(12, 5))

type_box = ttk.Combobox(
    root,
    textvariable=type_var,
    values=["PS5", "PS4", "Xbox"],
    state="readonly",
    width=15
)
type_box.pack()

label("TRIGGER AXIS").pack(pady=(10, 4))

axis_var = tk.StringVar(
    value=str(config["axis"])
)

tk.Entry(
    root,
    textvariable=axis_var,
    width=8,
    justify="center",
    bg="#252833",
    fg="white",
    insertbackground="white",
    relief="flat"
).pack()

label(
    "BASE INTERVAL (SECONDS)"
).pack(pady=(12, 4))

interval_var = tk.DoubleVar(
    value=config["interval"]
)

tk.Scale(
    root,
    from_=1,
    to=30,
    resolution=0.1,
    orient="horizontal",
    variable=interval_var,
    bg="#17191f",
    fg="white",
    highlightthickness=0,
    length=300
).pack()

random_var = tk.BooleanVar(
    value=config["random_enabled"]
)

tk.Checkbutton(
    root,
    text="Enable randomised intervals",
    variable=random_var,
    bg="#17191f",
    fg="white",
    selectcolor="#252833",
    activebackground="#17191f",
    activeforeground="white"
).pack(pady=(5, 3))

random_amount_var = tk.DoubleVar(
    value=config["random_amount"]
)

label(
    "RANDOM VARIATION (+/- SECONDS)"
).pack()

tk.Scale(
    root,
    from_=0,
    to=2,
    resolution=0.1,
    orient="horizontal",
    variable=random_amount_var,
    bg="#17191f",
    fg="white",
    highlightthickness=0,
    length=300
).pack()

duration_var = tk.DoubleVar(
    value=config["press_duration"] * 1000
)

label(
    "PRESS DURATION (MS)"
).pack(pady=(5, 0))

tk.Scale(
    root,
    from_=50,
    to=1000,
    resolution=10,
    orient="horizontal",
    variable=duration_var,
    bg="#17191f",
    fg="white",
    highlightthickness=0,
    length=300
).pack()

interval_display = label(
    "Next interval: --",
    9,
    "#aaaaaa"
)
interval_display.pack(pady=5)

start_button = tk.Button(
    root,
    text="START AUTO-TAP",
    command=toggle_running,
    bg="#285c42",
    fg="white",
    activebackground="#347653",
    activeforeground="white",
    font=("Segoe UI", 11, "bold"),
    relief="flat",
    width=25,
    pady=9
)
start_button.pack(pady=6)

tk.Button(
    root,
    text="SAVE CONFIGURATION",
    command=save_config,
    bg="#303541",
    fg="white",
    relief="flat",
    width=25,
    pady=7
).pack()

status_label = label(
    "Waiting for controller...",
    9
)
status_label.pack(pady=9)

tk.Button(
    root,
    text="REFRESH CONTROLLERS",
    command=lambda: refresh_controllers_now(),
    bg="#252833",
    fg="white",
    relief="flat"
).pack()

## ==================== REFRESH BUTTON ====================

def refresh_controllers_now():
    refresh_controllers()

## ==================== START ====================

def close_app():
    stop_running()

    try:
        save_config()

        if controller:
            controller.quit()

        pygame.quit()

    finally:
        root.destroy()

root.protocol(
    "WM_DELETE_WINDOW",
    close_app
)

refresh_controllers()
root.after(10, update)

try:
    virtual_pad = vg.VX360Gamepad()
except Exception as exc:
    set_status(
        f"Virtual controller error: {exc}",
        "#ff5555"
    )

root.mainloop()
