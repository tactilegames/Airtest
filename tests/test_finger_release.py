# -*- coding: utf-8 -*-
import os
import unittest

from airtest.core.android.constant import FINGER_RELEASE_DEX
from airtest.core.android.touch_methods.base_touch import BaseTouch, DownEvent, MoveEvent, UpEvent
from airtest.core.android.touch_methods.finger_release import (HELPER_PATH, HeldFingersError, held_fingers,
                                                               release_held_fingers)
from airtest.core.error import AdbShellError

ANDROID_14 = "Input Dispatcher State:\n  DispatchEnabled: true\n  PendingEvent: <none>\n"
CLEAN = "  Verifier on 0 : {}  RecentQueue: length=10\n"
HELD = ("  TouchStatesByDisplay:\n"
        "  Verifier on 0 : {DeviceId(-1): {1, 0}}  RecentQueue: length=10\n"
        "    DeviceResetEvent(deviceId=3624), policyFlags=0x00000000, age=66408ms\n")
ANDROID_17_CLEAN = ("  Filter verifier on display 0:\n"
                    "    Touching pointer IDs by device: {}\n"
                    "    Hovering pointer IDs by device: {}\n"
                    "    Down times by device: {DeviceId(-1): 164938562000000}\n")
ANDROID_17_HELD = ("  Filter verifier on display 0:\n"
                   "    Touching pointer IDs by device: {DeviceId(-1): {1, 0}}\n"
                   "    Hovering pointer IDs by device: {}\n"
                   "    Down times by device: {DeviceId(-1): 241988002000000}\n")


class FakeAdb(object):

    def __init__(self, *dumps, size_on_phone=None):
        self.dumps = list(dumps)
        self.size_on_phone = size_on_phone
        self.commands = []
        self.pushed = []

    def raw_shell(self, cmds):
        if cmds == ["dumpsys", "input"]:
            return self.dumps.pop(0)
        self.commands.append(cmds)
        return "ACTION_POINTER_UP(1) fingers=2 -> accepted\nACTION_UP fingers=1 -> accepted"

    def file_size(self, path):
        if self.size_on_phone is None:
            raise AdbShellError("ls: {}: No such file or directory".format(path), "")
        return self.size_on_phone

    def push(self, local, remote):
        self.pushed.append((local, remote))


class FakeTouch(BaseTouch):

    def __init__(self, adb):
        super(FakeTouch, self).__init__(adb, size_info={"width": 1080, "height": 2340})
        self.sent = []
        self.lifts = []

    def install(self):
        pass

    def setup_server(self):
        pass

    def setup_client(self):
        self.handle = self.sent.append

    def lift_held_fingers(self, positions=None):
        self.lifts.append(positions)


class HeldFingersTest(unittest.TestCase):

    def test_a_phone_without_the_check_holds_nothing(self):
        self.assertEqual(held_fingers(FakeAdb(ANDROID_14)), {})

    def test_an_empty_verifier_holds_nothing(self):
        self.assertEqual(held_fingers(FakeAdb(CLEAN)), {})

    def test_the_held_fingers_are_read_per_display_in_order(self):
        self.assertEqual(held_fingers(FakeAdb(HELD)), {0: [0, 1]})

    def test_android_17_with_nothing_touching_holds_nothing(self):
        self.assertEqual(held_fingers(FakeAdb(ANDROID_17_CLEAN)), {})

    def test_android_17_held_fingers_are_read_under_their_display(self):
        self.assertEqual(held_fingers(FakeAdb(ANDROID_17_HELD)), {0: [0, 1]})


class ReleaseHeldFingersTest(unittest.TestCase):

    def test_nothing_held_runs_nothing(self):
        adb = FakeAdb(CLEAN)
        self.assertEqual(release_held_fingers(adb), {})
        self.assertEqual((adb.commands, adb.pushed), ([], []))

    def test_held_fingers_are_lifted_with_the_helper(self):
        adb = FakeAdb(HELD, CLEAN)
        self.assertEqual(release_held_fingers(adb), {0: [0, 1]})
        self.assertEqual(adb.pushed, [(FINGER_RELEASE_DEX, HELPER_PATH)])
        self.assertEqual(adb.commands, ["CLASSPATH={} app_process / FingerRelease 0 0 1".format(HELPER_PATH)])

    def test_each_finger_lifts_where_it_was_last(self):
        adb = FakeAdb(HELD, CLEAN)
        release_held_fingers(adb, {0: (100, 200), 1: (300.5, 400)})
        self.assertTrue(adb.commands[0].endswith("FingerRelease 0 0:100.0:200.0 1:300.5:400.0"))

    def test_the_helper_is_not_pushed_again_when_it_is_already_there(self):
        adb = FakeAdb(HELD, CLEAN, size_on_phone=os.path.getsize(FINGER_RELEASE_DEX))
        release_held_fingers(adb)
        self.assertEqual(adb.pushed, [])

    def test_fingers_that_stay_held_stop_the_test_with_a_clear_reason(self):
        with self.assertRaisesRegex(HeldFingersError, r"\[0, 1\] on display 0 down .* ignore every tap"):
            release_held_fingers(FakeAdb(HELD, HELD))


class PerformTest(unittest.TestCase):

    def test_a_two_finger_gesture_lifts_its_fingers_where_they_ended(self):
        touch = FakeTouch(FakeAdb())
        touch.perform([DownEvent((10, 20), contact=0), DownEvent((30, 40), contact=1),
                       MoveEvent((50, 60), contact=1), UpEvent(contact=0), UpEvent(contact=1)], interval=0)
        self.assertEqual(touch.lifts, [None, {0: (10, 20), 1: (50, 60)}])

    def test_a_one_finger_gesture_only_checks_at_connect(self):
        touch = FakeTouch(FakeAdb())
        touch.perform([DownEvent((10, 20)), MoveEvent((30, 40)), UpEvent()], interval=0)
        self.assertEqual(touch.lifts, [None])


class LiftHeldFingersTest(unittest.TestCase):

    def test_a_failed_check_does_not_stop_the_touch_setup(self):
        class Broken(FakeAdb):
            def raw_shell(self, cmds):
                raise AdbShellError("dumpsys: not allowed", "")
        BaseTouch.lift_held_fingers(FakeTouch(Broken()))

    def test_fingers_that_stay_held_stop_the_touch_setup(self):
        with self.assertRaises(HeldFingersError):
            BaseTouch.lift_held_fingers(FakeTouch(FakeAdb(HELD, HELD)))


if __name__ == "__main__":
    unittest.main()
