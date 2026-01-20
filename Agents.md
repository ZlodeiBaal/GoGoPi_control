# GoGoPi control workspace notes

## What is here
- `PC_control.py`: OpenCV desktop client (WASD drive, space stop, q quit/unload).
- `PC_control_step.py`: step client (one impulse per key press, `p` plays `path.txt`).
- `app.py`: Flask proxy for browser control; `static/index.html` is the UI.
- `requirements.txt`: PC dependencies (`opencv-python`, `requests`, `flask`).

## How it connects
- MJPEG stream: `http://<robot>:8080/?action=stream`
- JSON-RPC: `http://<robot>:9030/`
- Default robot IP: `192.168.149.1`

## Key behavior
- Movement angles: 0=right, 90=forward, 180=left, 270=back; `-1` stops.
- `LoadFunc/StartFunc/Heartbeat` keep manual control and camera running.
- If heartbeat stops, the robot unloads the function and the stream freezes.

## Path playback
- `path.txt` contains a sequence like `wwddw`.
- Press `p` in `PC_control_step.py` to execute it with 0.3s pauses.
