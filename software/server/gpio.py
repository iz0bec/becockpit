# Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tasti fisici e rotary sul Raspberry (pin come nei passi di montaggio)."""
KEY_PINS = [17, 27, 22, 23, 24, 25]
ENC_A, ENC_B, ENC_PUSH = 5, 13, 26


def start(loop, trigger):
    """trigger(slot) è una coroutine. Senza GPIO (es. su un PC) non fa nulla."""
    try:
        from gpiozero import Button, RotaryEncoder

        def fire(slot):
            return lambda: loop.call_soon_threadsafe(lambda: loop.create_task(trigger(slot)))

        parts = []
        for i, pin in enumerate(KEY_PINS, 1):
            button = Button(pin, bounce_time=0.03)
            button.when_pressed = fire(f"k{i}")
            parts.append(button)
        push = Button(ENC_PUSH, bounce_time=0.03)
        push.when_pressed = fire("enc_push")
        encoder = RotaryEncoder(ENC_A, ENC_B, max_steps=0)
        encoder.when_rotated_clockwise = fire("enc_right")
        encoder.when_rotated_counter_clockwise = fire("enc_left")
        return parts + [push, encoder]
    except Exception as exc:
        print(f"GPIO non disponibili: {exc}")
        return []
