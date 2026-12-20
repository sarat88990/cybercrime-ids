"""Flask UI for the Citizen Crime Reporter and network IDS demo."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from flask import Flask, jsonify, redirect, render_template, request, url_for

from src.demo_engine import (
    DISPLAY_NAMES,
    FEATURE_NAMES,
    LABELS,
    SAMPLES,
    get_model_comparison,
    predict,
    validate_features,
)


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        JSON_SORT_KEYS=False,
    )
    app.extensions["history"] = []

    @app.get("/")
    def index() -> str:
        return render_template("landing.html")

    @app.get("/network-dashboard")
    def network_dashboard() -> str:
        return render_template(
            "index.html",
            samples=DISPLAY_NAMES,
            feature_names=FEATURE_NAMES,
            sample_data={"names": DISPLAY_NAMES, "features": SAMPLES},
        )

    @app.get("/dashboard")
    def dashboard() -> str:
        return render_template("dashboard.html")

    @app.get("/login")
    def login() -> str:
        return render_template("login.html")

    @app.post("/login")
    def login_submit():
        return redirect(url_for("dashboard"))

    @app.get("/signup")
    def signup() -> str:
        return render_template("signup.html")

    @app.post("/signup")
    def signup_submit():
        return redirect(url_for("dashboard"))

    @app.post("/predict")
    def predict_route():
        payload = request.get_json(silent=True)
        try:
            features = validate_features(payload)
            result = predict(features)
        except ValueError as error:
            return jsonify({"error": str(error)}), 400

        _record_history(app, result, features)
        return jsonify(result)

    @app.post("/predict-csv")
    def predict_csv_route():
        uploaded = request.files.get("file")
        if uploaded is None or uploaded.filename == "":
            return jsonify({"error": "Choose a CSV file."}), 400

        try:
            text = uploaded.stream.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            fieldnames = reader.fieldnames or []
        except UnicodeDecodeError:
            return jsonify({"error": "CSV must use UTF-8 encoding."}), 400

        expected = set(FEATURE_NAMES)
        received = set(fieldnames)
        missing = sorted(expected - received)
        extra = sorted(received - expected - {"class"})
        if missing:
            return jsonify({"error": f"Missing columns: {', '.join(missing)}"}), 400
        if extra:
            return jsonify({"error": f"Extra columns: {', '.join(extra)}"}), 400

        rows = []
        try:
            for row_number, row in enumerate(reader, start=2):
                features = {
                    name: float(row[name])
                    for name in FEATURE_NAMES
                }
                result = predict(features)
                rows.append(
                    {
                        "row": row_number,
                        "predicted_label": result["predicted_label"],
                        "confidence": result["confidence"],
                    }
                )
                _record_history(app, result, features)
        except (TypeError, ValueError):
            return jsonify(
                {"error": f"Row {row_number} contains a non-numeric feature."}
            ), 400

        if not rows:
            return jsonify({"error": "CSV contains no data rows."}), 400

        counts = {label: 0 for label in LABELS}
        for row in rows:
            counts[row["predicted_label"]] += 1
        return jsonify({"counts": counts, "rows": rows})

    @app.get("/history")
    def history() -> str:
        return render_template("history.html", history=app.extensions["history"])

    @app.get("/api/history")
    def history_api():
        return jsonify(app.extensions["history"])

    @app.get("/models")
    def models() -> str:
        return render_template("models.html", models=get_model_comparison())

    @app.get("/api/models")
    def models_api():
        return jsonify(get_model_comparison())

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "demo_mode": True,
                "model": "Demo UI Engine",
                "model_version": "0.1.0-demo",
                "message": "UI demo is running; trained detection model is pending.",
            }
        )

    @app.get("/report")
    def report() -> str:
        return render_template("report.html")

    @app.post("/report")
    def report_submit() -> str:
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        suggested_category, suggested_severity = _suggest_report(description)
        category = request.form.get("category", "").strip() or suggested_category
        severity = request.form.get("severity", "").strip() or suggested_severity
        return render_template(
            "report_detail.html",
            title=title or "Cyber crime",
            description=description or "No description provided.",
            location=location or "Location not provided",
            category=category,
            severity=severity,
        )

    @app.get("/report/detail")
    def report_detail() -> str:
        return render_template(
            "report_detail.html",
            title="Cyber crime",
            description="My account is hacked and getting late calls and threatening me.",
            location="New York",
            category="Cybercrime",
            severity="Medium",
        )

    return app


def _record_history(app: Flask, result: dict[str, Any], features: dict[str, float]) -> None:
    app.extensions["history"].insert(
        0,
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "predicted_label": result["predicted_label"],
            "confidence": result["confidence"],
            "model_name": result["model_name"],
            "model_version": result["model_version"],
            "features": features,
            "probabilities": result["probabilities"],
        },
    )
    app.extensions["history"][:] = app.extensions["history"][:50]


def _suggest_report(description: str) -> tuple[str, str]:
    text = description.lower()
    if any(word in text for word in ["password", "account", "hacked"]):
        return "Cybercrime", "High"
    if any(word in text for word in ["money", "upi", "bank", "payment"]):
        return "Financial fraud", "High"
    if any(word in text for word in ["threat", "blackmail", "extortion"]):
        return "Harassment", "High"
    if any(word in text for word in ["spam", "phishing", "link"]):
        return "Cybercrime", "Medium"
    return "Cybercrime", "Medium"


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
