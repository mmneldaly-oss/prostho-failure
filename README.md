# Prostho Failure Forensics — Root Cause Analysis System

An evidence-based dental restoration failure forensics application built with **Python + Streamlit + Pandas + NetworkX + Matplotlib + ReportLab**, backed by **56 peer-reviewed PubMed Central (PMC)** studies.

## Project Structure

```text
prostho_failure_forensics/
├── app.py                                      # Streamlit UI (English & Arabic toggle)
├── scoring_engine.py                           # Rule-Based Weighted Scoring Engine
├── failure_tree.py                             # NetworkX + Matplotlib Failure Tree renderer
├── pdf_report.py                               # ReportLab Root Cause Analysis PDF generator
├── requirements.txt                            # Python dependencies
├── README.md                                   # Setup & run instructions
└── data/
    ├── prostho_failure_knowledge_base.json     # Full structured Knowledge Base (10 restorations, 11 materials, 13 failure modes, 38 rules)
    └── prostho_failure_rules.csv               # Flat Pandas-ready rules table
```

## طريقة التشغيل (How to Run)

1. فك ضغط الملف `prostho_failure_forensics_app.zip` في أي فولدر على جهازك.
2. افتح الـ **Terminal** أو **Command Prompt (CMD)** جوه الفولدر ده.
3. ثبّت المكتبات المطلوبة مرة واحدة فقط:
   ```bash
   pip install -r requirements.txt
   ```
4. شغّل التطبيق:
   ```bash
   streamlit run app.py
   ```
5. المتصفح هيفتح تلقائياً على `http://localhost:8501` بواجهة تفاعلية كاملة وزرار لتحميل تقرير الـ PDF.
