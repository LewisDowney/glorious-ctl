"""
Model I 2 lighting report layout, as mapped on hardware (see HANDOVER.md).
Run: .venv/bin/python tests/test_model_i2.py (also works under pytest).
"""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("mouse", Path(__file__).parent.parent / "mouse.py")
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)

C, E = m.Color, m.Effect
R, G, B = C(255, 0, 0), C(0, 255, 0), C(0, 0, 255)


def build(effect):
    return bytes(m._build_model_i2_rgb(effect)).hex()


def test_matches_glorious_core_captures():
    assert build(E.Off()) == "070201000a14" + "00" * 258
    assert build(E.Solid(R)) == "070201040a14" + "00" * 28 + "ff0000" + "00" * 227


def test_effect_ids_and_period():
    for i, effect in enumerate([E.Glorious(55), E.Cycle(55), E.Pulse(55, [R]), E.Solid(R), E.PulseOne(55, R),
                                E.Tail(55), E.Rave(55, [R, B]), E.Wave(55)], start=1):
        assert m._build_model_i2_rgb(effect)[3] == i
    assert build(E.Glorious(55))[:12] == "070201010a14"  # rate 55 == Core's default period
    assert m._build_model_i2_rgb(E.Pulse(100, [R]))[4] == 1  # lower period = faster


def test_colour_slots():
    pulse = build(E.Pulse(55, [R, G, B]))
    assert pulse[12:14] == "02"  # count - 1
    assert pulse[32:50] == "ff000000ff000000ff"  # from byte 16
    assert build(E.PulseOne(55, G))[74:80] == "00ff00"  # byte 37
    assert build(E.Rave(55, [B, R]))[80:92] == "0000ffff0000"  # bytes 40 and 43


def test_limits():
    report = m._build_model_i2_rgb(E.Pulse(55, [R] * 9))
    assert len(report) == 264 and report[6] == 5 and report[34:37] == [0, 0, 0]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
