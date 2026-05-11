const el = (id) => document.getElementById(id);

const fileInput = el("fileInput");
const uploadedFileName = el("uploadedFileName");
const statusPill = el("statusPill");
const downloadReportBtn = el("downloadReportBtn");
const wordcloudImg = el("wordcloudImg");
const summaryBox = el("summaryBox");
const topTerms = el("topTerms");
const analysisSection = el("analysisSection");
const pdfPreview = el("pdfPreview");
const pdfPlaceholder = el("pdfPlaceholder");

let chart;

function setStatus(kind, text) {
  statusPill.classList.remove("ok", "err", "busy");
  if (kind) statusPill.classList.add(kind);
  statusPill.textContent = text;
}

function pct(part, total) {
  if (!total) return "0.0%";
  return `${((part / total) * 100).toFixed(1)}%`;
}

function fmtSigned(x, digits = 3) {
  if (x === null || x === undefined || Number.isNaN(Number(x))) return "—";
  const n = Number(x);
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toFixed(digits)}`;
}

function setKpis(kpis) {
  const total = kpis.total_comments || 0;
  const pos = kpis.positive || 0;
  const neg = kpis.negative || 0;
  const neu = kpis.neutral || 0;

  el("kpiTotal").textContent = total.toString();
  el("kpiPositive").textContent = pos.toString();
  el("kpiNegative").textContent = neg.toString();
  el("kpiNeutral").textContent = neu.toString();

  el("kpiPositivePct").textContent = pct(pos, total);
  el("kpiNegativePct").textContent = pct(neg, total);
  el("kpiNeutralPct").textContent = pct(neu, total);

  el("sentimentScore").textContent = fmtSigned(kpis.sentiment_score, 3);
}

function setSummary(text) {
  summaryBox.textContent = text || "No summary available.";
}

function setTerms(list) {
  topTerms.innerHTML = "";
  if (!list || !list.length) return;
  for (const t of list.slice(0, 15)) {
    const d = document.createElement("div");
    d.className = "term";
    d.textContent = `${t.term} (${t.count})`;
    topTerms.appendChild(d);
  }
}

function badge(sent) {
  const s = (sent || "").toLowerCase();
  if (s === "positive") return `<span class="badge pos">Positive</span>`;
  if (s === "negative") return `<span class="badge neg">Negative</span>`;
  return `<span class="badge neu">Neutral</span>`;
}

function setTable(rows) {
  const tbody = el("resultsTable").querySelector("tbody");
  tbody.innerHTML = "";
  (rows || []).forEach((r, i) => {
    const tr = document.createElement("tr");
    const comment = (r.comment ?? "").toString();
    const pol = Number(r.Polarity ?? r.polarity ?? 0);
    const sent = r.Sentiment ?? r.sentiment ?? "";
    tr.innerHTML = `
      <td class="subtle">${i + 1}</td>
      <td>${escapeHtml(comment)}</td>
      <td>${badge(sent)}</td>
      <td class="mono">${fmtSigned(pol, 3)}</td>
    `;
    tbody.appendChild(tr);
  });
}

function escapeHtml(s) {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function renderChart(distribution) {
  const ctx = el("distChart");
  const labels = ["Positive", "Negative", "Neutral"];
  const values = labels.map((k) => Number(distribution?.[k] ?? 0));

  const data = {
    labels,
    datasets: [
      {
        label: "Count",
        data: values,
        backgroundColor: ["rgba(34,197,94,0.65)", "rgba(239,68,68,0.65)", "rgba(96,165,250,0.65)"],
        borderColor: ["rgba(34,197,94,1)", "rgba(239,68,68,1)", "rgba(96,165,250,1)"],
        borderWidth: 1.2,
        borderRadius: 10,
      },
    ],
  };

  const options = {
    responsive: true,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx) => ` ${ctx.raw} comments`,
        },
      },
    },
    scales: {
      x: {
        grid: { color: "rgba(148,163,184,0.10)" },
        ticks: { color: "rgba(229,231,235,0.85)" },
      },
      y: {
        grid: { color: "rgba(148,163,184,0.10)" },
        ticks: { color: "rgba(229,231,235,0.65)" },
      },
    },
  };

  if (chart) chart.destroy();
  chart = new Chart(ctx, { type: "bar", data, options });
}

async function analyzeCsv(file) {
  setStatus("busy", "Analyzing…");
  downloadReportBtn.classList.add("disabled");
  downloadReportBtn.href = "#";

  const form = new FormData();
  form.append("file", file);

  const res = await fetch("/api/analyze", { method: "POST", body: form });
  const text = await res.text();
  let payload = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    if (!res.ok) {
      throw new Error("Server error while analyzing CSV.");
    }
    throw new Error("Unexpected response from server.");
  }
  if (!res.ok) {
    throw new Error(payload?.detail || "Analyze failed");
  }
  return payload;
}

fileInput.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;

  uploadedFileName.textContent = file.name;

  try {
    const data = await analyzeCsv(file);
    setStatus("ok", "Analysis complete");

    if (analysisSection) {
      analysisSection.classList.remove("hidden-before");
    }

    setKpis(data.kpis);
    setSummary(data.summary);
    renderChart(data.distribution);
    setTable(data.table);

    wordcloudImg.src = `${data.artifacts.wordcloud_url}?t=${Date.now()}`;
    wordcloudImg.onload = () => (wordcloudImg.style.display = "block");
    wordcloudImg.onerror = () => (wordcloudImg.style.display = "none");

    // Terms come from insights in stored run; quick show using returned kpis/dist isn't enough.
    // We include top terms via the PDF; for UI we extract from report payload if present later.
    // For now, show placeholders until we extend the API payload.
    setTerms((data.insights && data.insights.top_terms) || []);

    const pdfUrl = `/api/run/${data.run_id}/report.pdf`;
    downloadReportBtn.href = pdfUrl;
    downloadReportBtn.classList.remove("disabled");

    if (pdfPreview) {
      pdfPreview.src = `${pdfUrl}#toolbar=0`;
    }
    if (pdfPlaceholder) {
      pdfPlaceholder.style.display = "none";
    }
  } catch (err) {
    console.error(err);
    setStatus("err", err?.message || "Error");
    summaryBox.textContent = "Upload failed or the CSV format is invalid. Make sure you have a 'comment' column.";
  } finally {
    fileInput.value = "";
  }
});

