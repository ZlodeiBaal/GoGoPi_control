#!/usr/bin/env python3
import argparse
import time

import cv2
import requests


DEFAULT_HOST = "192.168.149.1"
STREAM_URL = "http://{host}:8080/?action=stream"
RPC_URL = "http://{host}:9030/"
PATH_FILE = "path.txt"
PAUSE_BETWEEN_STEPS = 1

CHAR_TO_STEP = {
    "w": (90, 0.15),
    "s": (270, 0.15),
    "a": (180, 0.05),
    "d": (0, 0.05),
}
STEP_COMMANDS = {ord(k): v for k, v in CHAR_TO_STEP.items()}


def call_rpc(session: requests.Session, rpc_url: str, method: str, params=None, timeout: float = 1.5) -> bool:
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": params or [],
        "id": int(time.time() * 1000),
    }
    try:
        resp = session.post(rpc_url, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        print(f"RPC {method} failed: {exc}")
        return False

    if "error" in data:
        print(f"RPC {method} error: {data}")
        return False

    result = data.get("result")
    if isinstance(result, (list, tuple)) and result:
        return bool(result[0])

    print(f"RPC {method} unexpected response: {data}")
    return False


def send_movement(session: requests.Session, rpc_url: str, angle: int) -> bool:
    return call_rpc(session, rpc_url, "SetMovementAngle", [angle])


def load_path_steps(path_file: str):
    try:
        raw = open(path_file, "r", encoding="utf-8").read()
    except OSError as exc:
        print(f"Unable to read {path_file}: {exc}")
        return []

    steps = []
    for ch in raw.lower():
        if ch in CHAR_TO_STEP:
            steps.append(CHAR_TO_STEP[ch])
    return steps


def main() -> None:
    parser = argparse.ArgumentParser(description="PC control step client for TurboPi")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Robot host or IP (default: %(default)s)")
    args = parser.parse_args()

    stream_url = STREAM_URL.format(host=args.host)
    rpc_url = RPC_URL.format(host=args.host)

    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})

    # Ensure camera/remote-control mode is loaded and heartbeat started; otherwise the MJPEG stream freezes.
    if call_rpc(session, rpc_url, "LoadFunc", [1]):
        call_rpc(session, rpc_url, "StartFunc")
        call_rpc(session, rpc_url, "Heartbeat")
        print("Remote control mode loaded.")
    else:
        print("Warning: failed to load RemoteControl function; stream may stay frozen.")

    time.sleep(0.2)

    cap = cv2.VideoCapture(stream_url)
    if not cap.isOpened():
        print(f"Unable to open video stream {stream_url}")
        return

    window = "TurboPi - PC Step Control"
    cv2.namedWindow(window)

    step_end_time = None
    last_step_key = None
    last_heartbeat = time.time()
    heartbeat_interval = 5.0
    key_armed = True
    playback_active = False
    playback_steps = []
    playback_index = 0
    playback_phase = None
    playback_next_time = 0.0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Stream read failed, retrying...")
                cap.release()
                time.sleep(0.5)
                cap = cv2.VideoCapture(stream_url)
                continue

            cv2.putText(
                frame,
                "W/S/A/D step | P play path | Space stop | Q quit",
                (10, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2,
                cv2.LINE_AA,
            )
            cv2.imshow(window, frame)

            key = cv2.waitKey(1) & 0xFF
            now = time.time()

            if key == 255:
                key_armed = True

            if now - last_heartbeat > heartbeat_interval:
                if call_rpc(session, rpc_url, "Heartbeat"):
                    last_heartbeat = now

            if key == ord("q"):
                send_movement(session, rpc_url, -1)
                break

            if key == ord(" "):
                send_movement(session, rpc_url, -1)
                step_end_time = None
                last_step_key = None
                key_armed = False
                playback_active = False
                continue

            if key == ord("p"):
                playback_steps = load_path_steps(PATH_FILE)
                if not playback_steps:
                    print(f"No valid steps found in {PATH_FILE}. Use only w/s/a/d.")
                    continue
                step_end_time = None
                last_step_key = None
                key_armed = False
                playback_active = True
                playback_index = 0
                playback_phase = "move"
                angle, duration = playback_steps[0]
                send_movement(session, rpc_url, angle)
                playback_next_time = now + duration
                continue

            if playback_active:
                if now >= playback_next_time:
                    if playback_phase == "move":
                        send_movement(session, rpc_url, -1)
                        if playback_index + 1 >= len(playback_steps):
                            playback_active = False
                            playback_phase = None
                        else:
                            playback_phase = "pause"
                            playback_next_time = now + PAUSE_BETWEEN_STEPS
                    else:
                        playback_index += 1
                        angle, duration = playback_steps[playback_index]
                        send_movement(session, rpc_url, angle)
                        playback_phase = "move"
                        playback_next_time = now + duration
                continue

            if key in STEP_COMMANDS and key_armed:
                angle, duration = STEP_COMMANDS[key]
                send_movement(session, rpc_url, angle)
                if key == last_step_key and step_end_time is not None and now < step_end_time:
                    step_end_time = step_end_time + duration
                else:
                    step_end_time = now + duration
                last_step_key = key
                key_armed = False

            if step_end_time is not None and now >= step_end_time:
                send_movement(session, rpc_url, -1)
                step_end_time = None
                last_step_key = None

    finally:
        cap.release()
        cv2.destroyAllWindows()
        send_movement(session, rpc_url, -1)
        call_rpc(session, rpc_url, "UnloadFunc")


if __name__ == "__main__":
    main()
