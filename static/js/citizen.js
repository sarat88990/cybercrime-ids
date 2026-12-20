document.addEventListener("DOMContentLoaded", () => {
  const classifyButton = document.querySelector("#ai-classify");
  const description = document.querySelector("#description");
  const category = document.querySelector("#category");
  const severity = document.querySelector("#severity");
  const summary = document.querySelector("#ai-summary");
  const summaryText = document.querySelector("#ai-summary-text");

  if (classifyButton && description) {
    classifyButton.addEventListener("click", () => {
      const text = description.value.trim();
      if (!text) {
        description.focus();
        return;
      }

      const lower = text.toLowerCase();
      let suggestedCategory = "Cybercrime";
      let suggestedSeverity = "Medium";

      if (lower.includes("money") || lower.includes("bank") || lower.includes("upi")) {
        suggestedCategory = "Financial fraud";
        suggestedSeverity = "High";
      } else if (lower.includes("password") || lower.includes("account") || lower.includes("hacked")) {
        suggestedCategory = "Cybercrime";
        suggestedSeverity = "High";
      } else if (lower.includes("threat") || lower.includes("blackmail")) {
        suggestedCategory = "Harassment";
        suggestedSeverity = "High";
      }

      category.value = suggestedCategory;
      severity.value = suggestedSeverity;
      summaryText.textContent = `${suggestedCategory} report with ${suggestedSeverity.toLowerCase()} severity.`;
      summary.hidden = false;
    });
  }

  const map = document.querySelector("#location-map");
  const locationInput = document.querySelector("#location");

  if (map && locationInput) {
    const selectLocation = () => {
      locationInput.value = "Selected map location";
      locationInput.focus();
    };
    map.addEventListener("click", selectLocation);
    map.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectLocation();
      }
    });
  }

  const statusSelect = document.querySelector("#status-select");
  const statusBadge = document.querySelector("#report-status");
  if (statusSelect && statusBadge) {
    statusSelect.addEventListener("change", () => {
      statusBadge.textContent = statusSelect.value;
    });
  }

  const alertButton = document.querySelector("#create-alert");
  if (alertButton) {
    alertButton.addEventListener("click", () => {
      alertButton.textContent = "✓ Alert Created";
      alertButton.disabled = true;
    });
  }
});
