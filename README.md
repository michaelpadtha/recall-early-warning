# Recall early warning

**Can a language model reading vehicle complaints tell which complaint spikes come before a safety recall, better than counting them?**

Car owners file complaints with NHTSA, the US auto safety regulator. A sudden rise can mean a defect, but most rises lead nowhere. This project raises statistical alarms on historical complaints, has an AI model read the complaint text with vehicle names and outcomes hidden, and checks its scores against the recalls that followed.

![Power BI dashboard: ranked complaint spikes with a monthly heatmap and a vehicle drill-down](docs/power-bi-watchlist.png)

## Result

The AI ranked alarms better than complaint counts and the statistical alarm score. Its lead over two simple machine-learning models is **not proven**.

![ROC AUC by method with 95% intervals, all 180 alarms](docs/auc.png)

180 alarms, 60 of them followed by a recall. ROC AUC is the chance that a real alarm ranks above a false one; 0.5 is a coin flip.

| Method | ROC AUC [95% interval] | AI's lead [95% interval] |
|---|---|---|
| **AI reading the complaints** | **0.70 [0.61, 0.78]** | |
| Bag of words (TF-IDF + logistic regression) | 0.61 [0.52, 0.70] | +0.09 [-0.03, 0.20] |
| Structured model (counts, harm rates, age, part) | 0.60 [0.52, 0.68] | +0.10 [-0.02, 0.22] |
| Statistical alarm score (EB05) | 0.58 [0.50, 0.66] | +0.12 [0.02, 0.22] |
| Complaint count | 0.50 [0.41, 0.59] | +0.20 [0.07, 0.32] |

**How sure is this?** The alarms were scored in two batches, a pilot of 95 and a holdout of 85. In the holdout alone, AI's lead over EB05 was +0.11 with an interval of -0.05 to 0.28, which includes zero. The lead over EB05 is clear only with both batches combined. Under the rules in [PROTOCOL.md](PROTOCOL.md), that counts as **supported, not confirmed**.

## Method

1. **Model the data.** NHTSA complaint, recall and investigation files are loaded into DuckDB and cleaned with dbt (12 models, 27 data tests). That leaves about 1.1 million vehicle complaints received since 2009.
2. **Raise alarms.** An empirical Bayes gamma-Poisson score flags vehicle and part pairs with more complaints than their own history predicts. EB05 is a cautious lower estimate of how many times above expected the count is. An alarm needs EB05 of at least 2 and five complaints in six months.
3. **Replay history.** Each alarm uses only complaints NHTSA had received before that date. This gave 1,722 alarms from 2012 to 2025, and 7.6% had a matching recall within 12 months.
4. **Score blind.** The AI (Claude) read up to five masked complaints per alarm and gave a 0 to 100 recall score. The scores were saved and hashed before being compared with the answers.
5. **Compare.** The two learned models train only on alarms whose outcomes were already known at the time. Intervals come from a bootstrap that resamples whole vehicle families.

## Limits

- **Nobody checked the AI's labels by hand.**
- **The AI may have recognized famous defects.** Names were masked, but its background knowledge can't be removed, and that would flatter its score.
- **The holdout rules were set after seeing the pilot.** EB05 became the main comparison because it was the best numeric baseline in the pilot. In the holdout, the structured model scored higher than EB05.
- **The hashes are self-reported.** They show the files match what was logged, not independent proof of when each step happened.
- **EB05 did not beat a simple count threshold** at raising alarms, and most recalls never produced an alarm.
- **Matches are approximate.** Vehicle names differ across the federal files, and a recall on the same part may be for a different fault.
- **The watchlist shows unusual complaint activity, not confirmed defects.** The AI has not read those alarms.

## Run it

Needs Python 3.13 (the version tested), `bash`, `curl` and `unzip`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
bash refresh.sh               # about 1 minute: download, build, test, write the watchlist
python analysis/evaluate.py   # about 2 minutes: reproduce the results table
```

`refresh.sh` downloads the latest NHTSA files (about 400 MB), rebuilds and tests the models, and writes `data/out/watchlist.csv`. It is one command started by hand, and it makes no AI calls. `evaluate.py` uses the saved AI scores, so it needs no AI access either. Run `refresh.sh` first, because the complaint text comes from the download and is not stored here.

To explore the Power BI dashboard, open `powerbi/RecallAlarms.pbip` in Power BI Desktop and select **Refresh now**. Page 1 ranks current complaint spikes with statistics, not AI. Page 2 shows how the AI test came out. The data is a snapshot as of December 1, 2026, stored inside the file.

To see the case-study page, download the repo and open `dashboard/index.html` in a browser. It is a snapshot from December 28, 2026.

## What's here

| Path | Contents |
|---|---|
| `PROTOCOL.md` | Test rules and amendments |
| `ingest/`, `models/`, `macros/`, `tests/` | Download scripts and the dbt project |
| `analysis/alarms.py` | Backtest of the alarm methods |
| `analysis/sample.py` | Draws and masks the sample. **Do not rerun it:** it overwrites the frozen sample |
| `analysis/evaluate.py` | Accuracy, intervals and model comparisons |
| `analysis/watchlist.py` | Current alarms ranked by EB05 |
| `powerbi/` | Power BI project, and the script that generates it |
| `data/out/` | Frozen sample, AI scores, results and watchlist |

## Credits

Created by Michael Padtha. I defined the research question, designed the analytical methodology, and guided the technical implementation. Preliminary findings showed that complaint volume alone was an insufficient indicator, which informed my decision to evaluate AI-based complaint triage. Claude (Anthropic) was used for code implementation, analytical execution, and complaint scoring under my direction.

Data: [NHTSA](https://www.nhtsa.gov/nhtsa-datasets-and-apis) public complaint, recall and investigation files.
