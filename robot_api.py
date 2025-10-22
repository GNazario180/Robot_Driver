from flask import Flask, jsonify, request
import os
from robot import run_robot
import logging

app = Flask(__name__)
logger = logging.getLogger(__name__)

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/run-login", methods=["POST", "GET"])
def run_login_endpoint():
    """
    Triggers the automation and returns the structured result (JSON).
    Optional JSON body (POST) can include:
        - login_url: str (override)
        - targets: list of selectors
        - headless: bool
    """

    data = {}
    if request.method == "POST" and request.is_json:
        data = request.get_json()

    login_url = data.get("login_url", os.environ.get("LOGIN_URL"))
    targets = data.get("targets", None)
    headless = data.get("headless", None)
    if isinstance(headless, str):
        headless = headless.lower() in ("1", "true", "yes")

    try:
        result = run_robot(login_url=login_url, targets=targets, headless=headless if headless is not None else None)
        return jsonify(result)
    except Exception as e:
        logger.exception("API error while running automation")
        return jsonify({"status": "error", "reason": "exception", "message": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)