const sampleDataElement = document.querySelector("#sample-data");
const sampleData = sampleDataElement
  ? JSON.parse(sampleDataElement.textContent)
  : null;
const sampleNames = sampleData ? sampleData.names : {};

function createSample(label) {
  return { ...sampleData.features[label] };
}

function escapeHtml(value) {
  const element = document.createElement("div");
  element.textContent = value;
  return element.innerHTML;
}

function renderResult(result) {
  document.querySelector("#predicted-label").textContent = sampleNames[result.predicted_label];
  document.querySelector("#confidence").textContent = `${(result.confidence * 100).toFixed(1)}%`;
  document.querySelector("#result-title").textContent = "Analysis complete";
  document.querySelector("#result-status").textContent = "Demo result";
  document.querySelector("#result-status").className = "pill pill-warning";
  document.querySelector(".result-icon").textContent = "✓";

  const probabilities = document.querySelector("#probability-list");
  probabilities.innerHTML = Object.entries(result.probabilities)
    .map(([label, value]) => `
      <div class="probability-row">
        <span>${escapeHtml(sampleNames[label])}</span>
        <div class="probability-track"><div class="probability-fill" style="width:${value * 100}%"></div></div>
        <strong>${(value * 100).toFixed(1)}%</strong>
      </div>
    `).join("");

  document.querySelector("#feature-list").innerHTML = result.top_features
    .map(feature => `
      <div class="feature-item">
        <div><strong>${escapeHtml(feature.name)}</strong><small>${escapeHtml(feature.indicator)}</small></div>
        <strong>${feature.value}</strong>
      </div>
    `).join("");

  refreshHistory();
}

async function predictSample(label) {
  const button = document.querySelector("#predict-button");
  button.disabled = true;
  button.textContent = "Analyzing...";
  try {
    const response = await fetch("/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ features: createSample(label) }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Prediction failed.");
    renderResult(result);
  } catch (error) {
    showError(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Analyze selected sample";
  }
}

function showError(message) {
  let error = document.querySelector(".error-message");
  if (!error) {
    error = document.createElement("div");
    error.className = "error-message";
    document.querySelector(".control-card").append(error);
  }
  error.textContent = message;
}

async function refreshHistory() {
  const target = document.querySelector("#recent-history");
  if (!target) return;
  const response = await fetch("/api/history");
  const history = await response.json();
  target.innerHTML = history.slice(0, 5).map(item => `
    <div class="history-item">
      <div><strong>${escapeHtml(sampleNames[item.predicted_label])}</strong><small>${escapeHtml(item.created_at)}</small></div>
      <span class="label-chip">${(item.confidence * 100).toFixed(1)}%</span>
      <small>${escapeHtml(item.model_name)}</small>
    </div>
  `).join("") || '<p class="empty-state">No predictions yet.</p>';
}

document.addEventListener("DOMContentLoaded", () => {
  const sampleSelect = document.querySelector("#sample-select");
  const predictButton = document.querySelector("#predict-button");
  const csvForm = document.querySelector("#csv-form");

  if (sampleSelect) {
    sampleSelect.addEventListener("change", () => {
      document.querySelector("#sample-name").textContent = sampleNames[sampleSelect.value];
    });
  }

  if (predictButton) {
    predictButton.addEventListener("click", () => predictSample(sampleSelect.value));
  }

  if (csvForm) {
    csvForm.addEventListener("submit", async event => {
      event.preventDefault();
      const formData = new FormData(csvForm);
      const response = await fetch("/predict-csv", { method: "POST", body: formData });
      const result = await response.json();
      const card = document.querySelector("#csv-result");
      card.hidden = false;
      if (!response.ok) {
        document.querySelector("#csv-summary").innerHTML = `<p class="error-message">${escapeHtml(result.error)}</p>`;
        return;
      }
      document.querySelector("#csv-summary").innerHTML = `
        <p>${result.rows.length} rows scored.</p>
        <div class="probability-list">
          ${Object.entries(result.counts).map(([label, count]) => `
            <div class="probability-row"><span>${escapeHtml(sampleNames[label])}</span><strong>${count}</strong></div>
          `).join("")}
        </div>
      `;
      refreshHistory();
    });
  }

  refreshHistory();
});
