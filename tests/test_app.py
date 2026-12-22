import csv
import io
import math

from app import create_app
from src.database import create_user
from src.demo_engine import FEATURE_NAMES, SAMPLES


def test_health_reports_demo_mode():
    client = create_app().test_client()
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json()["demo_mode"] is True


def test_missing_feature_returns_clear_error():
    features = dict(SAMPLES["normal"])
    features.pop("tcpInSegs")
    client = create_app().test_client()

    response = client.post("/predict", json={"features": features})

    assert response.status_code == 400
    assert "tcpInSegs" in response.get_json()["error"]


def test_shuffled_feature_keys_return_same_prediction():
    client = create_app().test_client()
    features = dict(SAMPLES["tcp-syn"])
    shuffled = dict(reversed(list(features.items())))

    first = client.post("/predict", json={"features": features}).get_json()
    second = client.post("/predict", json={"features": shuffled}).get_json()

    assert first["predicted_label"] == second["predicted_label"] == "tcp-syn"
    assert math.isclose(sum(first["probabilities"].values()), 1.0)


def test_csv_upload_scores_rows_and_records_history():
    app = create_app()
    client = app.test_client()
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=FEATURE_NAMES)
    writer.writeheader()
    writer.writerow(SAMPLES["normal"])
    writer.writerow(SAMPLES["slowloris"])

    response = client.post(
        "/predict-csv",
        data={"file": (io.BytesIO(output.getvalue().encode()), "samples.csv")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert len(response.get_json()["rows"]) == 2
    assert len(app.extensions["history"]) == 2


def _authenticated_client(tmp_path):
    database = tmp_path / "test.db"
    app = create_app(str(database))
    create_user(str(database), "test-user", "test-password", "Test User")
    client = app.test_client()
    response = client.post(
        "/login",
        data={"username": "test-user", "password": "test-password"},
    )
    assert response.status_code == 302
    return client


def test_login_uses_database_user(tmp_path):
    database = tmp_path / "test.db"
    app = create_app(str(database))
    create_user(str(database), "test-user", "test-password", "Test User")
    client = app.test_client()

    assert client.post(
        "/login",
        data={"username": "test-user", "password": "wrong"},
    ).status_code == 401
    assert client.post(
        "/login",
        data={"username": "test-user", "password": "test-password"},
    ).status_code == 302


def test_main_pages_render(tmp_path):
    client = _authenticated_client(tmp_path)

    assert client.get("/").status_code == 200
    assert client.get("/dashboard").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/signup").status_code == 200
    assert client.get("/history").status_code == 200
    assert client.get("/models").status_code == 200
    assert client.get("/report").status_code == 200
    assert client.get("/report/detail").status_code == 302
    assert client.get("/tip").status_code == 200
    assert client.get("/alerts").status_code == 200
    assert client.get("/analytics").status_code == 200
    assert client.get("/settings").status_code == 200
    assert client.get("/network-dashboard").status_code == 200
    assert client.get("/static/css/citizen.css").status_code == 200
    assert client.get("/static/js/citizen.js").status_code == 200


def test_citizen_report_submit_renders_detail(tmp_path):
    client = _authenticated_client(tmp_path)

    response = client.post(
        "/report",
        data={
            "title": "Hacked account",
            "description": "My password was changed and my account was hacked.",
            "location": "New York",
        },
    )

    assert response.status_code == 302
    detail = client.get(response.headers["Location"], follow_redirects=True)
    assert detail.status_code == 200
    assert b"Hacked account" in detail.data
    assert b"Cybercrime" in detail.data
    assert b"High" in detail.data


def test_citizen_report_preserves_selected_category_and_severity(tmp_path):
    client = _authenticated_client(tmp_path)

    response = client.post(
        "/report",
        data={
            "title": "Threatening message",
            "description": "I received a threatening message.",
            "location": "New York",
            "category": "Harassment",
            "severity": "High",
        },
    )

    assert response.status_code == 302
    detail = client.get(response.headers["Location"], follow_redirects=True)
    assert detail.status_code == 200
    assert b"Harassment" in detail.data
    assert b"High" in detail.data


def test_tip_alerts_and_settings_work(tmp_path):
    client = _authenticated_client(tmp_path)

    tip = client.post(
        "/tip",
        data={
            "title": "Suspicious activity",
            "details": "A person was seen checking unlocked vehicles.",
            "location": "Main Street",
        },
    )
    assert tip.status_code == 302
    assert client.get("/alerts").status_code == 200

    settings = client.post(
        "/settings",
        data={"alert_email": "on", "weekly_summary": "on"},
    )
    assert settings.status_code == 302
    response = client.get("/settings")
    assert b"Email alerts" in response.data
    assert b"SMS alerts" in response.data
