# GoGoPi PC Control

This repository contains PC-side control tools for the HiWonder GoGoPi/TurboPi robot.
It connects to the robot's MJPEG stream (port 8080) and JSON-RPC control API (port 9030).

## Contents
- `PC_control.py`: OpenCV desktop client (hold-to-drive, heartbeat, live video).
- `PC_control_step.py`: step client (single impulse per key press; `p` plays `path.txt`).
- `app.py`: Flask proxy for browser control (proxies `/stream` and `/rpc`).
- `static/index.html`: browser UI served by `app.py`.
- `requirements.txt`: Python dependencies for PC tools.
- `path.txt`: sample step sequence for `PC_control_step.py`.

## Requirements
- Python 3.8+
- Network access to the robot (default IP `192.168.149.1`)

Install dependencies:

```bash
pip install -r requirements.txt
```

## Usage

OpenCV client (hold-to-drive):

```bash
python PC_control.py --host 192.168.149.1
```

Step client (impulse per key press):

```bash
python PC_control_step.py --host 192.168.149.1
```

Controls:
- `W/S/A/D` send a single movement impulse.
- `Space` stop.
- `Q` stop + unload.
- `P` play the sequence in `path.txt` with 0.3s pauses between steps.

Web UI (browser):

```bash
python app.py
```

Open `http://localhost:5000`.
Set a different robot IP via `ROBOT_HOST` if needed:

```bash
set ROBOT_HOST=192.168.149.1
python app.py
```

## Robot-side notes
The robot must run its main control program (e.g., `TurboPi.py`) which starts:
- MJPEG stream on port 8080
- JSON-RPC server on port 9030

The PC clients send `LoadFunc/StartFunc/Heartbeat` to keep the camera alive.

## Custom path format
`path.txt` may contain a sequence of characters like `wwddw`.
Only `w/s/a/d` are used; other characters are ignored.
