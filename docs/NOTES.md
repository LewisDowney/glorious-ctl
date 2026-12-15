# Handover: glorious-ctl lighting for Model I 2 Wired

## Goal

Make the Qt control panel (`mouse_gui.py`) apply lighting to the Glorious Model I 2 Wired (`320f:831a`) on Linux, run from source.

## Environment

- Ubuntu, Python 3.12, project venv at `.venv` (managed with uv).
- Run the app with the venv interpreter. Bare `python3` is system Python and has no PySide6.
  - `.venv/bin/python mouse_gui.py`
  - `sudo .venv/bin/python mouse_gui.py` also works (used for testing).
- Apt packages installed or required:
  - `libxcb-cursor0` (Qt xcb plugin)
  - `libhidapi-hidraw0` (native library for the `hid` Python package)
  - `usbutils` (provides `lsusb` and `usbhid-dump`, already installed)
- Permissions: `setup_permissions.sh` writes the udev rules and the `plugdev` group. The README permission steps are for the AppImage, but the rules are still needed to run without sudo.
- The mouse is on bus 003. The device number changes on every replug (last seen as 22). `hidraw` numbers can also change.

## Files

- `mouse.py`: backend. Builds and sends HID feature reports. Loaded by `mouse_gui.py` via `importlib`.
- `mouse_gui.py`: PySide6 UI. Contains its own HID path selection in `_hid_accessible()`.
- `devices.json`: supported devices. Each entry has `name`, `vid`, `pid`, and an optional `protocol` (`model_o` is the default).
- `setup_permissions.sh`: udev rules, `plugdev` group, libinput quirks.
- `build.sh`: PyInstaller / AppImage build.
- `glorious.pcap`, `glorious2.pcap`, `glorious3.pcap`: USB captures in the repo root. Do not commit them.

## Findings

### Model I 2 Wired protocol (from `glorious3.pcap`)

- Glorious Core sends one HID SET_REPORT per Save click. Nothing is sent when the dropdown changes.
  - `bmRequestType 0x21`, `bRequest 0x09`, `wValue 0x0307` (feature, report ID 7), `wIndex 2`, `wLength 264`.
- Off: `07 02 01 00 0a 14` followed by zeros to 264 bytes.
- Solid red: `07 02 01 04 0a 14`, then `ff 00 00` at bytes 34-36, then zeros.
- Byte 3 is the effect ID. Bytes 4-5 (`0a 14`) were constant in both captures.
- Full layout, mapped live on 2026-12-15 by setting bytes and having the user watch the mouse:
  - Byte 3 effect: 0 Off, 1 Glorious, 2 Cycle, 3 Pulse, 4 Solid, 5 PulseOne, 6 Tail, 7 Rave, 8 Wave.
  - Byte 4 is the period (lower is faster). It uses the Model O `rate_check` scale. Core sends 10, which is rate 55.
  - Byte 5 is brightness. Core sends 0x14. 0x64 is visibly brighter and 0x01 is very dim.
  - Byte 6 is the number of Pulse colours minus 1. Pulse colours are at 16 + 3i, up to 6 colours.
  - Colour slots: Solid at 34, PulseOne at 37, Rave at 40 and 43.
  - Glorious, Cycle, Tail and Wave use built-in colours.
  - The ack echoes bytes 1-4 for any effect ID, valid or not, so it can't be used to validate a command.
  - `GET_FEATURE` report 7 returns all zeros, so there is no way to read the state back.
- Ack: the mouse replies within about 15 ms on interrupt IN endpoint `0x82` (interface 1) with 9 bytes, starting `04 e2 02 01 00 0a`.
- Interface 2 is the lighting interface. Its HID usage page is `0xFF01`.

### Why the original code failed

- `set_rgb` sent report ID 0 with a 65-byte buffer. The kernel rejects that for this interface (`EPIPE`, shown as "Broken pipe").

### Model O protocol (unchanged)

- Report ID 0, 65 bytes, effect at index 9, profile at index 7. Only Model O hardware has been tested against this path.

## Current state

Done:

- `mouse.py` picks the hidraw node by usage page and interface (`_interface_score`, `0xFF01` first). On this machine the lighting interface is `/dev/hidraw2`.
- `devices.json`: one `320f:831a` entry (`Glorious Model I 2 Wired`) with `"protocol": "model_i2"`.
- `mouse.py`: `set_rgb` dispatches on `device_protocol`. `_build_model_i2_rgb` builds the 264-byte report with the layout above. `tests/test_model_i2.py` covers it.
- 2026-12-15: All 9 effects work on the hardware, with colours and rate, according to what the user saw. Pulse, Rave and Glorious were also checked through `set_rgb`.
- 2026-12-15: Fixed a crash when opening the RGB picker: `mouse_gui.py` called `QColor.r()`, which does not exist. It now calls `.red()`, `.green()` and `.blue()`.

Not yet verified:

- The GUI Save button end-to-end. Only the backend was driven directly.

### Incident on 2026-12-15: lighting tests broke the DPI and a button

- Two mapping tests filled unmapped bytes of report 7: bytes 6-263 with 0xFF, and bytes 46-263 with 0x64.
- Afterwards, pointer sensitivity was much higher. Replugging did not fix it, so the setting is stored on the mouse.
- The DPI button on the underside then gave a sensitivity that was much too low. The user thinks it was 400.
- A button mapped to play/pause did nothing, possibly because of the same writes (not confirmed).
- Fix: the user ran Glorious Core (the Windows `.exe`) under Wine and selected the correct DPI. That restored the sensitivity, and the play/pause button worked again.
- Conclusion: report 7 (or the bytes after 45) probably also carries DPI and button-mapping data. **Never put test values in unmapped bytes.**
- **The user has asked for no more live tests on the mouse.** Do not send anything to the mouse without their explicit approval.

### Glorious Core under Wine

- Glorious Core (firmware 3014, "Up to Date") runs under Wine on this machine. Brightness, the 5 DPI stages and button remapping all work.
  - The DPI stages shown are 400 (orange), 800 (blue, selected), 1600 (red) and 3200 (green). A 6400 (purple) stage is shown but not added.
- Macros (part of remapping) do not work under Wine. It is unknown whether they work on Windows.
- This gives a source of captures on the same machine. Run usbmon while changing a setting in Core under Wine, then read the report it sends. That replaces mapping by trial and error.

Known gaps and risks:

- Brightness is fixed at Core's 0x14. The GUI has no brightness control.
- Profile is ignored for Model I 2. Byte 2 is `0x01` in every capture.
- The app has no DPI or button remapping for Model I 2. Use Glorious Core under Wine for those.
- `set_debounce_time` and `get_battery_status` still use the Model O report and `_open_device()`. On Model I 2 the debounce call returns `False` silently and battery raises. Battery is not meaningful on a wired mouse.
- `mouse_gui.py` `_hid_accessible()` and `mouse.py` both implement path selection. Keep them in sync or move the logic into one place.
- Do not run `usbhid-dump` while using the mouse. It detaches the kernel driver and disables the pointer until replug.

## Next steps

1. Click Save once in `mouse_gui.py` with a lighting effect to confirm the GUI path end to end.
2. Capture DPI, brightness, debounce and a button remap from Glorious Core under Wine with usbmon. Only then add `model_i2` support for them, sending exactly what Core sends.
3. Hide or disable battery for `model_i2` in the UI, since it is wired.

## Commands

Offline check of the Model I 2 buffers against the captures (does not touch the mouse):

```bash
cd ~/Documents/Code/glorious-ctl && .venv/bin/python - <<'EOF'
import importlib.util
spec = importlib.util.spec_from_file_location("mouse", "mouse.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
off = bytes(m._build_model_i2_rgb(m.Effect.Off())).hex()
red = bytes(m._build_model_i2_rgb(m.Effect.Solid(m.Color(255, 0, 0)))).hex()
print(off == "070201000a14" + "00" * 258)
print(red == "070201040a14" + "00" * 28 + "ff0000" + "00" * 227)
EOF
```

Show which hidraw node is the lighting interface (`0xFF01`):

```bash
.venv/bin/python -c "import hid; [print(e['path'], hex(e['usage_page']), e['interface_number']) for e in hid.enumerate(0x320f, 0x831a)]"
```

Run the app:

```bash
.venv/bin/python mouse_gui.py
```

Re-extract the lighting commands from a new capture (adjust the device address from `lsusb`):

```bash
tshark -r FILE.pcap -Y 'usb.device_address == N && usbhid.setup.bRequest == 0x09' -T fields -e frame.time_relative -e usbhid.setup.wValue -e usbhid.setup.wIndex -e usb.data_fragment
```

Capture (use the `usbmon` bus from `lsusb`, not `usbhid-dump`):

```bash
sudo modprobe usbmon
sudo tcpdump -i usbmon3 -s 400 -B 8192 -w /tmp/glorious.pcap
```

The layout is tested offline in `tests/test_model_i2.py`. Run it with `.venv/bin/python tests/test_model_i2.py`. The `*.pcap` files and `log.txt` are now in `.gitignore`.
