# -*- coding: utf-8 -*-
import os
import re

from airtest.core.android.constant import FINGER_RELEASE_DEX
from airtest.core.error import AirtestError
from airtest.utils.logger import get_logger

LOGGING = get_logger(__name__)

HELPER_PATH = "/data/local/tmp/fingerrelease.dex"
_VERIFIER = re.compile(r"Verifier on (\d+) : \{(.*)\}")
_FILTER_VERIFIER = re.compile(r"Filter verifier on display (\d+):")
_TOUCHING = re.compile(r"Touching pointer IDs by device: \{(.*)\}")
_INJECTED = re.compile(r"DeviceId\(-1\): \{([\d, ]*)\}")


class HeldFingersError(AirtestError):
    """Android still holds injected fingers down, so it refuses every new tap until a reboot."""


def held_fingers(adb):
    """{display id: [finger ids]} that Android holds down for injected input; {} when none are held."""
    held = {}
    display = None
    for line in adb.raw_shell(["dumpsys", "input"]).splitlines():
        header = _FILTER_VERIFIER.search(line)
        verifier = _VERIFIER.search(line)
        touching = _TOUCHING.search(line)
        if header:
            display = int(header.group(1))
        elif verifier:
            _note_injected(held, int(verifier.group(1)), verifier.group(2))
        elif touching and display is not None:
            _note_injected(held, display, touching.group(1))
    return held


def _note_injected(held, display, devices):
    injected = _INJECTED.search(devices)
    fingers = sorted(int(finger) for finger in injected.group(1).replace(" ", "").split(",") if finger) if injected else []
    if fingers:
        held[display] = fingers


def release_held_fingers(adb, positions=None):
    """Lift every finger Android holds down for injected input, and return what was held.

    Android 16 refuses a new touch while an earlier injected gesture is still down, and Airtest's
    maxtouch sends the lift of a second finger in a form Android 16 drops (AUTO-7056). The helper
    lifts the fingers one by one with every remaining finger in each event, as Android expects.
    """
    held = held_fingers(adb)
    if not held:
        return {}
    _install(adb)
    positions = positions or {}
    for display, fingers in held.items():
        args = " ".join(_finger_arg(finger, positions.get(finger)) for finger in fingers)
        LOGGING.info(adb.raw_shell("CLASSPATH={} app_process / FingerRelease {} {}".format(HELPER_PATH, display, args)))
    still_held = held_fingers(adb)
    if still_held:
        raise HeldFingersError("The phone still holds fingers {} down after lifting them, so it will ignore every "
                               "tap until it is rebooted".format(_describe(still_held)))
    LOGGING.warning("Lifted fingers %s that an earlier gesture left held down", _describe(held))
    return held


def _install(adb):
    try:
        on_phone = adb.file_size(HELPER_PATH)
    except Exception:
        on_phone = None
    if on_phone != os.path.getsize(FINGER_RELEASE_DEX):
        adb.push(FINGER_RELEASE_DEX, HELPER_PATH)


def _finger_arg(finger, position):
    if not position:
        return str(finger)
    return "{}:{:.1f}:{:.1f}".format(finger, position[0], position[1])


def _describe(held):
    return ", ".join("{} on display {}".format(fingers, display) for display, fingers in sorted(held.items()))
