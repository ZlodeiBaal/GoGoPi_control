#!/usr/bin/env python3
import os
import sys
from functools import partial

import requests
from flask import Flask, Response, request, send_from_directory, stream_with_context


ROBOT_HOST = os.environ.get("ROBOT_HOST", "192.168.149.1")
STREAM_URL = f"http://{ROBOT_HOST}:8080/?action=stream"
RPC_URL = f"http://{ROBOT_HOST}:9030/"

app = Flask(__name__, static_folder="static", static_url_path="/static")


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/rpc", methods=["POST"])
def rpc_proxy():
    # Pass-through JSON-RPC to the robot; expect JSON payload from the browser.
    try:
        resp = requests.post(RPC_URL, data=request.get_data(), headers={"Content-Type": "application/json"}, timeout=2.0)
    except requests.RequestException as exc:
        return Response(f'{{"error": "rpc_forward_failed", "detail": "{exc}"}}', status=502, mimetype="application/json")

    return Response(resp.content, status=resp.status_code, mimetype=resp.headers.get("Content-Type", "application/json"))


def _stream_generator():
    try:
        with requests.get(STREAM_URL, stream=True, timeout=5.0) as resp:
            if resp.status_code != 200:
                yield b""
                return
            for chunk in resp.iter_content(chunk_size=10240):
                if not chunk:
                    break
                yield chunk
    except requests.RequestException:
        return


@app.route("/stream")
def stream_proxy():
    # Proxy MJPEG so browser talks only to localhost.
    boundary = "--boundarydonotcross"
    return Response(
        stream_with_context(_stream_generator()),
        mimetype=f"multipart/x-mixed-replace; boundary={boundary}",
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "0.0.0.0")
    app.run(host=host, port=port, threaded=True)
