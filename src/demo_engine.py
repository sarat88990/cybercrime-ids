"""Deterministic demo engine for the UI-first build.

This module intentionally does not perform intrusion detection. It provides
representative samples and stable demo responses until the trained model is
added.
"""

from __future__ import annotations

import math
from typing import Any


FEATURE_NAMES = [
    "ifInOctets11",
    "ifOutOctets11",
    "ifOutDiscards11",
    "ifInUcastPkts11",
    "ifInNUcastPkts11",
    "ifInDiscards11",
    "ifOutUcastPkts11",
    "ifOutNUcastPkts11",
    "tcpOutRsts",
    "tcpInSegs",
    "tcpOutSegs",
    "tcpPassiveOpens",
    "tcpRetransSegs",
    "tcpCurrEstab",
    "tcpEstabResets",
    "tcpActiveOpens",
    "udpInDatagrams",
    "udpOutDatagrams",
    "udpInErrors",
    "udpNoPorts",
    "ipInReceives",
    "ipInDelivers",
    "ipOutRequests",
    "ipOutDiscards",
    "ipInDiscards",
    "ipForwDatagrams",
    "ipOutNoRoutes",
    "ipInAddrErrors",
    "icmpInMsgs",
    "icmpInDestUnreachs",
    "icmpOutMsgs",
    "icmpOutDestUnreachs",
    "icmpInEchos",
    "icmpOutEchoReps",
]

LABELS = [
    "normal",
    "tcp-syn",
    "slowloris",
    "udp-flood",
    "icmp-echo",
    "httpFlood",
    "slowpost",
    "bruteForce",
]

DISPLAY_NAMES = {
    "normal": "Normal",
    "tcp-syn": "TCP SYN",
    "slowloris": "Slowloris",
    "udp-flood": "UDP Flood",
    "icmp-echo": "ICMP Echo",
    "httpFlood": "HTTP Flood",
    "slowpost": "Slowpost",
    "bruteForce": "Brute Force",
}


def _sample(label: str, overrides: dict[str, float]) -> dict[str, float]:
    values = {
        "ifInOctets11": 150000,
        "ifOutOctets11": 128000,
        "ifOutDiscards11": 3,
        "ifInUcastPkts11": 1200,
        "ifInNUcastPkts11": 80,
        "ifInDiscards11": 2,
        "ifOutUcastPkts11": 1150,
        "ifOutNUcastPkts11": 75,
        "tcpOutRsts": 5,
        "tcpInSegs": 900,
        "tcpOutSegs": 880,
        "tcpPassiveOpens": 20,
        "tcpRetransSegs": 8,
        "tcpCurrEstab": 35,
        "tcpEstabResets": 4,
        "tcpActiveOpens": 18,
        "udpInDatagrams": 300,
        "udpOutDatagrams": 290,
        "udpInErrors": 1,
        "udpNoPorts": 2,
        "ipInReceives": 1700,
        "ipInDelivers": 1650,
        "ipOutRequests": 1550,
        "ipOutDiscards": 3,
        "ipInDiscards": 2,
        "ipForwDatagrams": 120,
        "ipOutNoRoutes": 1,
        "ipInAddrErrors": 1,
        "icmpInMsgs": 20,
        "icmpInDestUnreachs": 2,
        "icmpOutMsgs": 19,
        "icmpOutDestUnreachs": 2,
        "icmpInEchos": 10,
        "icmpOutEchoReps": 10,
    }
    values.update(overrides)
    return values


SAMPLES = {
    "normal": _sample("normal", {}),
    "tcp-syn": _sample(
        "tcp-syn",
        {
            "tcpOutRsts": 260,
            "tcpInSegs": 4200,
            "tcpOutSegs": 3900,
            "tcpCurrEstab": 12,
            "tcpEstabResets": 220,
            "tcpActiveOpens": 1700,
        },
    ),
    "slowloris": _sample(
        "slowloris",
        {
            "tcpPassiveOpens": 700,
            "tcpCurrEstab": 1800,
            "tcpRetransSegs": 130,
            "tcpInSegs": 650,
            "tcpOutSegs": 620,
        },
    ),
    "udp-flood": _sample(
        "udp-flood",
        {
            "udpInDatagrams": 9800,
            "udpOutDatagrams": 9300,
            "udpInErrors": 420,
            "udpNoPorts": 380,
            "ipInReceives": 12000,
        },
    ),
    "icmp-echo": _sample(
        "icmp-echo",
        {
            "icmpInMsgs": 5600,
            "icmpInEchos": 5200,
            "icmpOutMsgs": 5400,
            "icmpOutEchoReps": 5100,
        },
    ),
    "httpFlood": _sample(
        "httpFlood",
        {
            "tcpInSegs": 12500,
            "tcpOutSegs": 11900,
            "tcpPassiveOpens": 2300,
            "tcpCurrEstab": 2400,
            "ifInOctets11": 2500000,
        },
    ),
    "slowpost": _sample(
        "slowpost",
        {
            "tcpPassiveOpens": 900,
            "tcpCurrEstab": 2100,
            "tcpRetransSegs": 290,
            "tcpInSegs": 800,
            "tcpOutSegs": 760,
        },
    ),
    "bruteForce": _sample(
        "bruteForce",
        {
            "tcpActiveOpens": 4200,
            "tcpInSegs": 7600,
            "tcpOutSegs": 7300,
            "tcpOutRsts": 780,
            "tcpEstabResets": 690,
        },
    ),
}


def validate_features(payload: Any) -> dict[str, float]:
    if not isinstance(payload, dict) or "features" not in payload:
        raise ValueError("Request must contain a 'features' object.")

    features = payload["features"]
    if not isinstance(features, dict):
        raise ValueError("'features' must be a JSON object.")

    expected = set(FEATURE_NAMES)
    received = set(features)
    missing = sorted(expected - received)
    extra = sorted(received - expected)
    if missing:
        raise ValueError(f"Missing features: {', '.join(missing)}")
    if extra:
        raise ValueError(f"Extra features: {', '.join(extra)}")

    ordered: dict[str, float] = {}
    for name in FEATURE_NAMES:
        value = features[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Feature '{name}' must be numeric.")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"Feature '{name}' must be finite.")
        ordered[name] = number
    return ordered


def predict(features: dict[str, float]) -> dict[str, Any]:
    matched_label = next(
        (
            label
            for label, sample in SAMPLES.items()
            if all(features[name] == sample[name] for name in FEATURE_NAMES)
        ),
        None,
    )

    if matched_label is None:
        matched_label = "normal"

    probabilities = {
        label: (0.03 if label != matched_label else 0.79)
        for label in LABELS
    }
    probabilities[matched_label] = 0.79
    remaining = 0.21
    other_labels = [label for label in LABELS if label != matched_label]
    for index, label in enumerate(other_labels):
        probabilities[label] = 0.03 if index < 6 else 0.03
    probabilities[matched_label] = 1.0 - sum(
        probabilities[label] for label in other_labels
    )

    top_names = {
        "normal": ["ifInOctets11", "tcpInSegs", "udpInDatagrams"],
        "tcp-syn": ["tcpOutRsts", "tcpEstabResets", "tcpActiveOpens"],
        "slowloris": ["tcpCurrEstab", "tcpPassiveOpens", "tcpRetransSegs"],
        "udp-flood": ["udpInDatagrams", "udpInErrors", "udpNoPorts"],
        "icmp-echo": ["icmpInEchos", "icmpOutEchoReps", "icmpInMsgs"],
        "httpFlood": ["tcpInSegs", "tcpCurrEstab", "ifInOctets11"],
        "slowpost": ["tcpCurrEstab", "tcpPassiveOpens", "tcpRetransSegs"],
        "bruteForce": ["tcpActiveOpens", "tcpOutRsts", "tcpEstabResets"],
    }[matched_label]

    return {
        "predicted_label": matched_label,
        "confidence": probabilities[matched_label],
        "probabilities": probabilities,
        "model_name": "Demo UI Engine",
        "model_version": "0.1.0-demo",
        "top_features": [
            {
                "name": name,
                "value": features[name],
                "indicator": "Representative demo counter",
            }
            for name in top_names
        ],
        "demo_mode": True,
    }


def get_model_comparison() -> list[dict[str, str]]:
    return [
        {"model": name, "macro_f1": "Pending", "latency": "Pending", "status": "Awaiting dataset"}
        for name in [
            "Logistic Regression",
            "SVM",
            "KNN",
            "Gaussian Naive Bayes",
            "Decision Tree",
            "Random Forest",
            "Gradient Boosting",
            "ANN",
            "CNN",
        ]
    ]
