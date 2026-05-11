from __future__ import annotations

import io
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from wordcloud import WordCloud  # noqa: E402


def build_wordcloud_png(text: str) -> bytes:
    text = (text or "").strip()
    if not text:
        text = "no data"
    wc = WordCloud(width=1400, height=700, background_color="white").generate(text)
    img = wc.to_image()
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_sentiment_distribution_png(distribution: dict[str, int]) -> bytes:
    labels = ["Positive", "Negative", "Neutral"]
    values = [int(distribution.get(k, 0)) for k in labels]
    colors = ["#22c55e", "#ef4444", "#60a5fa"]

    fig = plt.figure(figsize=(8, 4.2), dpi=150)
    ax = fig.add_subplot(111)
    ax.bar(labels, values, color=colors, edgecolor="#111827", linewidth=0.8)
    ax.set_title("Sentiment Distribution", fontsize=14)
    ax.set_ylabel("Count")
    ax.grid(axis="y", alpha=0.25)
    for i, v in enumerate(values):
        ax.text(i, v + (max(values) * 0.02 if max(values) else 0.2), str(v), ha="center", va="bottom", fontsize=10)

    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()

