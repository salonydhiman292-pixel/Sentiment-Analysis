from __future__ import annotations

import io
from datetime import datetime
from typing import Any

from fpdf import FPDF
from fpdf.errors import FPDFException


class _PDF(FPDF):
    def header(self) -> None:  # noqa: D401
        self.set_fill_color(17, 24, 39)  # slate-900
        self.rect(0, 0, 210, 18, "F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.set_xy(10, 6)
        self.cell(0, 6, "E-Consultation Sentiment Report", ln=False)
        self.ln(14)
        self.set_text_color(17, 24, 39)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 9)
        self.set_text_color(107, 114, 128)  # gray-500
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def _section_title(pdf: FPDF, title: str) -> None:
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(17, 24, 39)
    pdf.cell(0, 8, title, ln=True)
    pdf.set_draw_color(229, 231, 235)
    x1 = pdf.get_x()
    y = pdf.get_y()
    pdf.line(10, y, 200, y)
    pdf.ln(3)


def _kv(pdf: FPDF, key: str, value: str) -> None:
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(55, 65, 81)
    pdf.cell(45, 6, key)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(17, 24, 39)
    safe_value = str(value or "")
    if len(safe_value) > 120:
        safe_value = safe_value[:117] + "..."
    pdf.cell(0, 6, safe_value, ln=True)


def _bullets(pdf: FPDF, items: list[str]) -> None:
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(17, 24, 39)
    for s in items:
        safe = str(s or "").strip()
        if len(safe) > 160:
            safe = safe[:157] + "..."
        pdf.cell(4, 6, "-")
        pdf.cell(0, 6, safe, ln=True)


def _pct(part: int, total: int) -> str:
    if total <= 0:
        return "0.0%"
    return f"{(part / total) * 100:.1f}%"


def build_report_pdf(
    *,
    created_at_iso: str,
    source_filename: str,
    kpis: dict[str, Any],
    distribution: dict[str, int],
    polarity_stats: dict[str, float],
    summary: str,
    examples: dict[str, Any],
    top_terms: list[dict[str, Any]],
    wordcloud_png: bytes | None = None,
    dist_chart_png: bytes | None = None,
) -> bytes:
    pdf = _PDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    created_at = created_at_iso
    try:
        created_at = datetime.fromisoformat(created_at_iso.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:  # noqa: BLE001
        pass

    total = int(kpis.get("total_comments", 0))
    pos = int(distribution.get("Positive", 0))
    neg = int(distribution.get("Negative", 0))
    neu = int(distribution.get("Neutral", 0))

    score = float(kpis.get("sentiment_score", 0.0))
    score_label = "Balanced"
    if score >= 0.15:
        score_label = "Positive leaning"
    elif score <= -0.15:
        score_label = "Negative leaning"

    _section_title(pdf, "Overview")
    _kv(pdf, "Source file", source_filename)
    _kv(pdf, "Generated at", created_at)
    _kv(pdf, "Total comments", str(total))

    _section_title(pdf, "Key results")
    _kv(pdf, "Positive", f"{pos} ({_pct(pos, total)})")
    _kv(pdf, "Negative", f"{neg} ({_pct(neg, total)})")
    _kv(pdf, "Neutral", f"{neu} ({_pct(neu, total)})")
    _kv(pdf, "Sentiment score", f"{score:+.3f}  ({score_label})")

    _section_title(pdf, "Polarity statistics (TextBlob)")
    _kv(pdf, "Mean", f"{float(polarity_stats.get('mean', 0.0)):+.3f}")
    _kv(pdf, "Median", f"{float(polarity_stats.get('median', 0.0)):+.3f}")
    _kv(pdf, "Std dev", f"{float(polarity_stats.get('std', 0.0)):.3f}")
    _kv(pdf, "Min / Max", f"{float(polarity_stats.get('min', 0.0)):+.3f} / {float(polarity_stats.get('max', 0.0)):+.3f}")

    _section_title(pdf, "Executive summary")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(17, 24, 39)
    pdf.multi_cell(0, 6, summary.strip() or "No summary available.")

    _section_title(pdf, "Most frequent terms")
    if top_terms:
        pdf.set_font("Helvetica", "", 10)
        for t in top_terms[:15]:
            pdf.cell(0, 6, f"- {t.get('term')} ({t.get('count')})", ln=True)
    else:
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 6, "No terms available.")

    _section_title(pdf, "Representative examples")
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "Most positive", ln=True)
    _bullets(pdf, [str(r.get("comment", "")) for r in (examples.get("most_positive") or [])][:5])
    pdf.ln(1)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "Most negative", ln=True)
    _bullets(pdf, [str(r.get("comment", "")) for r in (examples.get("most_negative") or [])][:5])

    _section_title(pdf, "Methodology & notes")
    _bullets(
        pdf,
        [
            "Sentiment uses TextBlob polarity in range [-1, 1].",
            "Labels are assigned by polarity sign: > 0 Positive, < 0 Negative, and 0 Neutral.",
            "This is a lightweight lexical approach (not a domain-trained model); review examples for context.",
        ],
    )

    try:
        if dist_chart_png or wordcloud_png:
            pdf.add_page()
            _section_title(pdf, "Visuals")
            if dist_chart_png:
                pdf.set_font("Helvetica", "", 10)
                pdf.cell(0, 6, "Sentiment distribution", ln=True)
                pdf.image(io.BytesIO(dist_chart_png), x=18, w=174)
                pdf.ln(2)
            if wordcloud_png:
                pdf.set_font("Helvetica", "", 10)
                pdf.cell(0, 6, "Word cloud", ln=True)
                pdf.image(io.BytesIO(wordcloud_png), x=18, w=174)
    except FPDFException:
        # If image embedding fails, continue with text-only report.
        pass

    out = pdf.output(dest="S")
    # fpdf2 returns bytearray for dest='S'; older PyFPDF returns str.
    if isinstance(out, (bytes, bytearray)):
        return bytes(out)
    return out.encode("latin-1", errors="ignore")

