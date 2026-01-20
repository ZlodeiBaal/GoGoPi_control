#!/usr/bin/env python3
import argparse
import time

import cv2
import requests


DEFAULT_HOST = "192.168.149.1"
STREAM_URL = "http://{host}:8080/?action=stream"
RPC_URL = "http://{host}:9030/"

KEY_TO_ANGLE = {
    ord("w"): 90,
    ord("s"): 270,
    ord("a"): 180,
    ord("d"): 0,
}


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


def main() -> None:
    parser = argparse.ArgumentParser(description="PC control client for TurboPi")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Robot host or IP (default: %(default)s)")
    args = parser.parse_args()

    stream_url = STREAM_URL.format(host=args.host)
    rpc_url = RPC_URL.format(host=args.host)

    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})

    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})

    # Ensure camera/remote-control mode is loaded and heartbeat started; otherwise the MJPEG stream freezes.
    if call_rpc(session, rpc_url, "LoadFunc", [1]):
        call_rpc(session, rpc_url, "StartFunc")
        call_rpc(session, rpc_url, "Heartbeat")  # prime the watchdog
        print("Remote control mode loaded.")
    else:
        print("Warning: failed to load RemoteControl function; stream may stay frozen.")

    time.sleep(0.2)

    cap = cv2.VideoCapture(stream_url)
    if not cap.isOpened():
        print(f"Unable to open video stream {stream_url}")
        return

    window = "TurboPi - PC Control"
    cv2.namedWindow(window)

    last_drive_angle = None
    last_key_time = 0.0
    last_heartbeat = time.time()
    heartbeat_interval = 5.0
    stop_after_idle_straight = 0.4
    stop_after_idle_turn = 0.1  # shorter pulse for left/right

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
                "WASD drive | Space stop | Q quit",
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

            if now - last_heartbeat > heartbeat_interval:
                if call_rpc(session, rpc_url, "Heartbeat"):
                    last_heartbeat = now

            if key == ord("q"):
                if last_drive_angle is not None:
                    send_movement(session, rpc_url, -1)
                break

            if key in KEY_TO_ANGLE:
                angle = KEY_TO_ANGLE[key]
                if angle != last_drive_angle:
                    send_movement(session, rpc_url, angle)
                    last_drive_angle = angle
                last_key_time = now
            elif key == ord(" "):
                send_movement(session, rpc_url, -1)
                last_drive_angle = None
                last_key_time = now

            if last_drive_angle is not None:
                idle_limit = stop_after_idle_turn if last_drive_angle in (0, 180) else stop_after_idle_straight
                if (now - last_key_time) > idle_limit:
                    send_movement(session, rpc_url, -1)
                    last_drive_angle = None

    finally:
        cap.release()
        cv2.destroyAllWindows()
        send_movement(session, rpc_url, -1)
        call_rpc(session, rpc_url, "UnloadFunc")


if __name__ == "__main__":
    main()
