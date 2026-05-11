from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sumy.nlp.tokenizers import Tokenizer
from sumy.parsers.plaintext import PlaintextParser
from sumy.summarizers.lsa import LsaSummarizer
from textblob import TextBlob

from app.report import build_report_pdf
from app.viz import build_sentiment_distribution_png, build_wordcloud_png
from app.words import top_terms


def analyze_sentiment(comment: str) -> tuple[str, float]:
    blob = TextBlob(comment)
    polarity = float(blob.sentiment.polarity)
    if polarity > 0:
        return "Positive", polarity
    if polarity < 0:
        return "Negative", polarity
    return "Neutral", polarity


def generate_summary(text: str, sentence_count: int = 3) -> str:
    parser = PlaintextParser.from_string(text, Tokenizer("english"))
    summarizer = LsaSummarizer()
    summary = summarizer(parser.document, sentence_count)
    out = " ".join(str(sentence).strip() for sentence in summary).strip()
    return out or "No summary could be generated (not enough text)."


@dataclass(frozen=True)
class AnalysisResult:
    created_at_iso: str
    source_filename: str
    kpis: dict[str, Any]
    distribution: dict[str, int]
    polarity_stats: dict[str, float]
    summary: str
    table_preview: list[dict[str, Any]]
    full_table: list[dict[str, Any]]
    insights: dict[str, Any]
    artifacts: dict[str, bytes]
    report_pdf: bytes

    def to_json(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("artifacts", None)
        d.pop("report_pdf", None)
        return d


def analyze_dataframe(df: pd.DataFrame, source_filename: str = "uploaded.csv") -> AnalysisResult:
    df = df.copy()
    df["comment"] = df["comment"].astype(str).fillna("")
    df["comment"] = df["comment"].map(lambda s: s.strip())

    df["Sentiment"], df["Polarity"] = zip(*df["comment"].map(analyze_sentiment))

    dist = df["Sentiment"].value_counts().to_dict()
    for k in ("Positive", "Negative", "Neutral"):
        dist.setdefault(k, 0)

    total = int(len(df))
    pos = int(dist.get("Positive", 0))
    neg = int(dist.get("Negative", 0))
    neu = int(dist.get("Neutral", 0))

    polarity = pd.to_numeric(df["Polarity"], errors="coerce").fillna(0.0)
    polarity_stats = {
        "mean": float(polarity.mean()) if total else 0.0,
        "median": float(polarity.median()) if total else 0.0,
        "std": float(polarity.std(ddof=0)) if total else 0.0,
        "min": float(polarity.min()) if total else 0.0,
        "max": float(polarity.max()) if total else 0.0,
    }

    all_comments = " ".join(df["comment"].tolist()).strip()
    summary = generate_summary(all_comments, sentence_count=3)

    df_sorted_pos = df.sort_values("Polarity", ascending=False)
    df_sorted_neg = df.sort_values("Polarity", ascending=True)

    example_n = min(5, total)
    examples = {
        "most_positive": df_sorted_pos.head(example_n)[["comment", "Sentiment", "Polarity"]].to_dict("records"),
        "most_negative": df_sorted_neg.head(example_n)[["comment", "Sentiment", "Polarity"]].to_dict("records"),
        "random_sample": df.sample(n=min(8, total), random_state=7)[["comment", "Sentiment", "Polarity"]].to_dict(
            "records"
        )
        if total
        else [],
    }

    terms = top_terms(all_comments, top_k=15)
    sentiment_score = 0.0
    if total:
        sentiment_score = (pos - neg) / total
    sentiment_score = float(max(-1.0, min(1.0, sentiment_score)))

    kpis = {
        "total_comments": total,
        "positive": pos,
        "negative": neg,
        "neutral": neu,
        "sentiment_score": sentiment_score,
    }

    insights = {
        "examples": examples,
        "top_terms": terms,
        "notes": [
            "Sentiment is computed using TextBlob polarity in [-1, 1].",
            "Counts are based on polarity sign: >0 Positive, <0 Negative, 0 Neutral.",
        ],
    }

    wordcloud_png = build_wordcloud_png(all_comments)
    dist_png = build_sentiment_distribution_png(dist)

    created_at_iso = datetime.now(timezone.utc).isoformat()

    report_pdf = build_report_pdf(
        created_at_iso=created_at_iso,
        source_filename=source_filename,
        kpis=kpis,
        distribution=dist,
        polarity_stats=polarity_stats,
        summary=summary,
        examples=examples,
        top_terms=terms,
        wordcloud_png=wordcloud_png,
        dist_chart_png=dist_png,
    )

    full_table = df[["comment", "Sentiment", "Polarity"]].to_dict("records")
    table_preview = full_table[:100]

    return AnalysisResult(
        created_at_iso=created_at_iso,
        source_filename=source_filename,
        kpis=kpis,
        distribution={k: int(v) for k, v in dist.items()},
        polarity_stats={k: float(v) for k, v in polarity_stats.items()},
        summary=summary,
        table_preview=table_preview,
        full_table=full_table,
        insights=insights,
        artifacts={
            "wordcloud.png": wordcloud_png,
            "sentiment_distribution.png": dist_png,
        },
        report_pdf=report_pdf,
    )

