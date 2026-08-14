/* ==========================================================================
   SILENT CO-DRIVER — dashboard logic
   Talks to /api/analyze only. All emotion/stress/analytics numbers come
   from the backend (which in turn calls ai_engine.py / analytics.py, or
   falls back to sample data) — nothing is computed client-side.
   ========================================================================== */

const els = {
  dropZone: document.getElementById("dropZone"),
  audioInput: document.getElementById("audioInput"),
  uploadPrompt: document.getElementById("uploadPrompt"),
  samplePrompt: document.getElementById("samplePrompt"),
  audioPlayer: document.getElementById("audioPlayer"),
  fileHint: document.getElementById("fileHint"),
  analyzeBtn: document.getElementById("analyzeBtn"),
  useSampleBtn: document.getElementById("useSampleBtn"),
  loadingState: document.getElementById("loadingState"),
  results: document.getElementById("results"),
  transcriptText: document.getElementById("transcriptText"),
  gaugeFill: document.getElementById("gaugeFill"),
  gaugeNeedle: document.getElementById("gaugeNeedle"),
  stressValue: document.getElementById("stressValue"),
  emotionValue: document.getElementById("emotionValue"),
  confidenceValue: document.getElementById("confidenceValue"),
  sourceValue: document.getElementById("sourceValue"),
  metricsGrid: document.getElementById("metricsGrid"),
  insightsList: document.getElementById("insightsList"),
  pillAI: document.getElementById("pillAI"),
  pillAnalytics: document.getElementById("pillAnalytics"),
  footerFallbackNote: document.getElementById("footerFallbackNote"),
};

let selectedFile = null;
let useSample = false;
let charts = {};

const GAUGE_CIRCUMFERENCE = 251.3;

/* ---------------- module status badges ---------------- */
fetch("/api/status")
  .then((r) => r.json())
  .then((data) => {
    setPill(els.pillAI, "AI ENGINE", data.ai_module_loaded);
    setPill(els.pillAnalytics, "ANALYTICS", data.analytics_module_loaded);
  })
  .catch(() => {
    setPill(els.pillAI, "AI ENGINE", false);
    setPill(els.pillAnalytics, "ANALYTICS", false);
  });

function setPill(el, label, live) {
  el.textContent = `${label} \u00b7 ${live ? "LIVE" : "DEMO MODE"}`;
  el.classList.remove("live", "demo");
  el.classList.add(live ? "live" : "demo");
}

/* ---------------- upload interactions ---------------- */
els.dropZone.addEventListener("click", () => els.audioInput.click());

els.dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  els.dropZone.classList.add("dragover");
});

els.dropZone.addEventListener("dragleave", () => {
  els.dropZone.classList.remove("dragover");
});

els.dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  els.dropZone.classList.remove("dragover");
  if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
});

els.audioInput.addEventListener("change", (e) => {
  if (e.target.files.length) handleFile(e.target.files[0]);
});

function handleFile(file) {
  selectedFile = file;
  useSample = false;
  els.audioPlayer.src = URL.createObjectURL(file);
  els.audioPlayer.hidden = false;
  els.uploadPrompt.hidden = true;
  els.samplePrompt.hidden = true;
  els.fileHint.textContent = `Selected: ${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`;
  els.analyzeBtn.disabled = false;
}

els.useSampleBtn.addEventListener("click", () => {
  selectedFile = null;
  useSample = true;
  els.audioPlayer.hidden = true;
  els.uploadPrompt.hidden = true;
  els.samplePrompt.hidden = false;
  els.fileHint.textContent = "Sample radio clip selected \u2014 click Analyze to run the demo pipeline.";
  els.analyzeBtn.disabled = false;
});

/* ---------------- analyze ---------------- */
els.analyzeBtn.addEventListener("click", async () => {
  els.results.hidden = true;
  els.loadingState.hidden = false;
  els.analyzeBtn.disabled = true;

  try {
    const formData = new FormData();
    if (selectedFile) formData.append("audio", selectedFile);

    const res = await fetch("/api/analyze", { method: "POST", body: formData });
    if (!res.ok) throw new Error(`Server responded ${res.status}`);
    const data = await res.json();
    renderResults(data);
  } catch (err) {
    console.error(err);
    alert("Analysis failed: " + err.message);
  } finally {
    els.loadingState.hidden = true;
    els.analyzeBtn.disabled = false;
  }
});

/* ---------------- render ---------------- */
function renderResults(data) {
  els.results.hidden = false;

  // Transcript
  els.transcriptText.textContent = data.transcript || "No transcript available.";

  // Driver state + gauge
  const stress = clamp01(data.stress_score);
  els.gaugeFill.style.strokeDashoffset = GAUGE_CIRCUMFERENCE * (1 - stress);
  els.gaugeNeedle.style.transform = `rotate(${-90 + stress * 180}deg)`;
  els.stressValue.textContent = stress.toFixed(2);
  els.emotionValue.textContent = data.emotion || "\u2014";
  els.confidenceValue.textContent = data.confidence != null ? `${Math.round(data.confidence * 100)}%` : "\u2014";
  els.sourceValue.textContent = data.fallback?.ai ? "Demo sample data" : "Live AI module";

  // Key metrics (🔴 DYNAMICALLY BOUND TO LIVE AI DATA)
  const m = data.metrics || {};
  const tiles = [
    ["CURRENT STRESS", data.stress_score != null ? `${(data.stress_score * 100).toFixed(1)}%` : "—"],
    ["EMOTION", m.driver_emotion || (data.emotion ? data.emotion.toUpperCase() : "—")],
    ["CONFIDENCE", data.confidence != null ? `${Math.round(data.confidence * 100)}%` : "—"],
    ["PEAK STRESS", fmt(m.peak_stress)],
    ["AVG LAP TIME", m.avg_lap_time != null ? `${m.avg_lap_time}s` : "—"],
    ["TOTAL LAPS", m.total_laps != null ? m.total_laps : "—"],
  ];
  els.metricsGrid.innerHTML = tiles
    .map(
      ([label, value]) => `
      <div class="metric-tile">
        <span class="m-label">${label}</span>
        <span class="m-value accent">${value}</span>
      </div>`
    )
    .join("");

  // Insights
  els.insightsList.innerHTML = (data.insights || [])
    .map((text) => `<li>${escapeHtml(text)}</li>`)
    .join("") || "<li>No insights available.</li>";

  // Fallback note
  const fb = data.fallback || {};
  if (fb.ai || fb.analytics) {
    const parts = [];
    if (fb.ai) parts.push("AI");
    if (fb.analytics) parts.push("Analytics");
    els.footerFallbackNote.textContent = `\u26A0 Running on demo/fallback data \u2014 ${parts.join(" & ")} module(s) not yet connected.`;
  } else {
    els.footerFallbackNote.textContent = "";
  }

  renderCharts(data);
  els.results.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function renderCharts(data) {
  const flagGreen = "#3fb65f";
  const flagYellow = "#f4b740";
  const flagRed = "#e23b3b";
  const accent = "#ff7a29";
  const gridColor = "rgba(255,255,255,0.06)";
  const tickColor = "#8b909b";

  Chart.defaults.font.family = "'JetBrains Mono', monospace";
  Chart.defaults.font.size = 11;
  Chart.defaults.color = tickColor;

  // 5. Stress timeline
  destroy("timeline");
  const t = data.stress_timeline || { labels: [], values: [] };
  charts.timeline = new Chart(document.getElementById("timelineChart"), {
    type: "line",
    data: {
      labels: t.labels,
      datasets: [
        {
          label: "Stress",
          data: t.values,
          borderColor: accent,
          backgroundColor: "rgba(255,122,41,0.12)",
          fill: true,
          tension: 0.35,
          pointRadius: 3,
          pointBackgroundColor: accent,
        },
      ],
    },
    options: chartOptions(gridColor, tickColor, 0, 1),
  });

  // 6. Stress vs lap time (dual axis)
  destroy("vsLap");
  const v = data.stress_vs_lap || { laps: [], lap_times: [], stress: [] };
  charts.vsLap = new Chart(document.getElementById("vsLapChart"), {
    type: "line",
    data: {
      labels: v.laps,
      datasets: [
        {
          label: "Lap Time (s)",
          data: v.lap_times,
          borderColor: "#7fb3ff",
          backgroundColor: "transparent",
          yAxisID: "y",
          tension: 0.3,
          pointRadius: 3,
        },
        {
          label: "Stress",
          data: v.stress,
          borderColor: flagRed,
          backgroundColor: "transparent",
          yAxisID: "y1",
          tension: 0.3,
          pointRadius: 3,
        },
      ],
    },
    options: {
      ...chartOptions(gridColor, tickColor),
      scales: {
        x: { grid: { color: gridColor }, ticks: { color: tickColor } },
        y: {
          position: "left",
          grid: { color: gridColor },
          ticks: { color: tickColor },
          title: { display: true, text: "Lap Time (s)", color: tickColor },
        },
        y1: {
          position: "right",
          min: 0,
          max: 1,
          grid: { drawOnChartArea: false },
          ticks: { color: tickColor },
          title: { display: true, text: "Stress", color: tickColor },
        },
      },
    },
  });

  // 7. Avg stress by lap (bar, flag-colored by threshold)
  destroy("avgLap");
  const a = data.avg_stress_by_lap || { laps: [], values: [] };
  charts.avgLap = new Chart(document.getElementById("avgLapChart"), {
    type: "bar",
    data: {
      labels: a.laps,
      datasets: [
        {
          label: "Avg Stress",
          data: a.values,
          backgroundColor: (a.values || []).map((val) =>
            val >= 0.7 ? flagRed : val >= 0.45 ? flagYellow : flagGreen
          ),
          borderRadius: 4,
        },
      ],
    },
    options: chartOptions(gridColor, tickColor, 0, 1),
  });
}

function chartOptions(gridColor, tickColor, min, max) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { labels: { color: tickColor } } },
    scales: {
      x: { grid: { color: gridColor }, ticks: { color: tickColor } },
      y: {
        min,
        max,
        grid: { color: gridColor },
        ticks: { color: tickColor },
      },
    },
  };
}

function destroy(key) {
  if (charts[key]) {
    charts[key].destroy();
    delete charts[key];
  }
}

function clamp01(v) {
  v = Number(v);
  if (isNaN(v)) return 0;
  return Math.max(0, Math.min(1, v));
}

function fmt(v) {
  return v != null ? Number(v).toFixed(2) : "\u2014";
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}