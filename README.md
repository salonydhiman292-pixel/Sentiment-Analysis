## E‑Consultation Sentiment Analysis Dashboard 

This project provides a dark-themed web dashboard to:
- Upload a CSV containing a `comment` column
- Run sentiment analysis (TextBlob polarity)
- View KPIs, charts, word cloud, and sample table
- Download an enhanced PDF report (stats, summary, examples, visuals)

### Run (Windows / PowerShell)

Create/activate your environment, then:

```bash
pip install -r requirements.txt
python -m uvicorn run_dashboard:app --reload
```

Open `http://127.0.0.1:8000`

### CSV format

Your CSV must include a column named:
- `comment`
