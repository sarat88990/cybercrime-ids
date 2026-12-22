"""Flask UI for the Citizen Crime Reporter and network IDS demo."""

from __future__ import annotations

import csv
import io
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from functools import wraps
from typing import Any

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from src.database import (
    authenticate,
    connect,
    create_user,
    get_user,
    get_user_settings,
    initialize,
    update_settings,
)
from src.demo_engine import (
    DISPLAY_NAMES,
    FEATURE_NAMES,
    LABELS,
    SAMPLES,
    get_model_comparison,
    predict,
    validate_features,
)


def create_app(database: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
    app.config["DATABASE"] = database or os.path.join(app.instance_path, "cybercrime.db")
    app.config.update(
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        JSON_SORT_KEYS=False,
    )
    initialize(app.config["DATABASE"])
    app.extensions["history"] = []

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            return view(*args, **kwargs)

        return wrapped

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
    @login_required
    def dashboard() -> str:
        return render_template("dashboard.html")

    @app.get("/login")
    def login() -> str:
        return render_template("login.html")

    @app.post("/login")
    def login_submit():
        user = authenticate(
            app.config["DATABASE"],
            request.form.get("username", ""),
            request.form.get("password", ""),
        )
        if user is None:
            return render_template(
                "login.html",
                error="Invalid username or password.",
            ), 401
        session.clear()
        session["user_id"] = user["id"]
        return redirect(url_for("dashboard"))

    @app.get("/signup")
    def signup() -> str:
        return render_template("signup.html")

    @app.post("/signup")
    def signup_submit():
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        full_name = request.form.get("full_name", "").strip()
        if not username or not password or password != confirm_password:
            return render_template(
                "signup.html",
                error="Use a username and matching passwords.",
            ), 400
        try:
            user_id = create_user(
                app.config["DATABASE"],
                username,
                password,
                full_name,
            )
        except sqlite3.IntegrityError:
            return render_template(
                "signup.html",
                error="That username is already in use.",
            ), 409
        session.clear()
        session["user_id"] = user_id
        return redirect(url_for("dashboard"))

    @app.get("/logout")
    def logout():
        session.clear()
        return redirect(url_for("index"))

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
    @login_required
    def history() -> str:
        return render_template("history.html", history=app.extensions["history"])

    @app.get("/api/history")
    def history_api():
        return jsonify(app.extensions["history"])

    @app.get("/models")
    @login_required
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
    @login_required
    def report() -> str:
        return render_template("report.html")

    @app.post("/report")
    @login_required
    def report_submit() -> str:
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        suggested_category, suggested_severity = _suggest_report(description)
        category = request.form.get("category", "").strip() or suggested_category
        severity = request.form.get("severity", "").strip() or suggested_severity
        with connect(app.config["DATABASE"]) as connection:
            cursor = connection.execute(
                """
                INSERT INTO reports (
                    user_id, title, description, location, category, severity
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session["user_id"],
                    title or "Cyber crime",
                    description or "No description provided.",
                    location or "Location not provided",
                    category,
                    severity,
                ),
            )
            report_id = cursor.lastrowid
        return redirect(url_for("report_detail", report_id=report_id))

    @app.get("/report/<int:report_id>")
    @login_required
    def report_detail(report_id: int) -> str:
        with connect(app.config["DATABASE"]) as connection:
            report_row = connection.execute(
                "SELECT * FROM reports WHERE id = ? AND user_id = ?",
                (report_id, session["user_id"]),
            ).fetchone()
        if report_row is None:
            return "Report not found.", 404
        return render_template(
            "report_detail.html",
            report=report_row,
            title=report_row["title"],
            description=report_row["description"],
            location=report_row["location"],
            category=report_row["category"],
            severity=report_row["severity"],
        )

    @app.get("/report/detail")
    @login_required
    def report_detail_latest() -> str:
        with connect(app.config["DATABASE"]) as connection:
            report_row = connection.execute(
                "SELECT * FROM reports WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                (session["user_id"],),
            ).fetchone()
        if report_row is None:
            return redirect(url_for("report"))
        return redirect(url_for("report_detail", report_id=report_row["id"]))

    @app.get("/reports")
    @login_required
    def reports() -> str:
        with connect(app.config["DATABASE"]) as connection:
            rows = connection.execute(
                "SELECT * FROM reports WHERE user_id = ? ORDER BY id DESC",
                (session["user_id"],),
            ).fetchall()
        return render_template("reports.html", reports=rows)

    @app.get("/tip")
    @login_required
    def tip() -> str:
        return render_template("tip.html")

    @app.post("/tip")
    @login_required
    def tip_submit():
        title = request.form.get("title", "").strip()
        details = request.form.get("details", "").strip()
        location = request.form.get("location", "").strip()
        if not title or not details:
            return render_template(
                "tip.html",
                error="Title and tip details are required.",
            ), 400
        with connect(app.config["DATABASE"]) as connection:
            connection.execute(
                """
                INSERT INTO tips (user_id, title, details, location)
                VALUES (?, ?, ?, ?)
                """,
                (session["user_id"], title, details, location),
            )
        return redirect(url_for("alerts"))

    @app.get("/alerts")
    @login_required
    def alerts() -> str:
        with connect(app.config["DATABASE"]) as connection:
            alert_rows = connection.execute(
                "SELECT * FROM alerts WHERE user_id = ? ORDER BY id DESC",
                (session["user_id"],),
            ).fetchall()
            tip_rows = connection.execute(
                "SELECT * FROM tips WHERE user_id = ? ORDER BY id DESC",
                (session["user_id"],),
            ).fetchall()
        return render_template(
            "alerts.html",
            alerts=alert_rows,
            tips=tip_rows,
        )

    @app.post("/report/<int:report_id>/alert")
    @login_required
    def create_alert(report_id: int):
        with connect(app.config["DATABASE"]) as connection:
            report_row = connection.execute(
                "SELECT * FROM reports WHERE id = ? AND user_id = ?",
                (report_id, session["user_id"]),
            ).fetchone()
            if report_row is None:
                return "Report not found.", 404
            connection.execute(
                """
                INSERT INTO alerts (user_id, report_id, title, message, severity)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session["user_id"],
                    report_id,
                    f"Safety alert: {report_row['title']}",
                    report_row["description"],
                    report_row["severity"],
                ),
            )
        return redirect(url_for("alerts"))

    @app.post("/report/<int:report_id>/status")
    @login_required
    def update_report_status(report_id: int):
        status = request.form.get("status", "")
        if status not in {"Pending", "Under Review", "Resolved"}:
            return "Invalid status.", 400
        with connect(app.config["DATABASE"]) as connection:
            cursor = connection.execute(
                """
                UPDATE reports SET status = ?
                WHERE id = ? AND user_id = ?
                """,
                (status, report_id, session["user_id"]),
            )
            if cursor.rowcount == 0:
                return "Report not found.", 404
        return redirect(url_for("report_detail", report_id=report_id))

    @app.get("/analytics")
    @login_required
    def analytics() -> str:
        with connect(app.config["DATABASE"]) as connection:
            report_count = connection.execute(
                "SELECT COUNT(*) FROM reports WHERE user_id = ?",
                (session["user_id"],),
            ).fetchone()[0]
            tip_count = connection.execute(
                "SELECT COUNT(*) FROM tips WHERE user_id = ?",
                (session["user_id"],),
            ).fetchone()[0]
            alert_count = connection.execute(
                "SELECT COUNT(*) FROM alerts WHERE user_id = ?",
                (session["user_id"],),
            ).fetchone()[0]
            categories = connection.execute(
                """
                SELECT category, COUNT(*) AS count
                FROM reports WHERE user_id = ? GROUP BY category ORDER BY count DESC
                """,
                (session["user_id"],),
            ).fetchall()
        return render_template(
            "analytics.html",
            report_count=report_count,
            tip_count=tip_count,
            alert_count=alert_count,
            categories=categories,
        )

    @app.get("/settings")
    @login_required
    def settings() -> str:
        user = get_user(app.config["DATABASE"], session["user_id"])
        preferences = get_user_settings(app.config["DATABASE"], session["user_id"])
        return render_template(
            "settings.html",
            user=user,
            preferences=preferences,
        )

    @app.post("/settings")
    @login_required
    def settings_submit():
        update_settings(
            app.config["DATABASE"],
            session["user_id"],
            alert_email="alert_email" in request.form,
            alert_sms="alert_sms" in request.form,
            weekly_summary="weekly_summary" in request.form,
        )
        return redirect(url_for("settings"))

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
