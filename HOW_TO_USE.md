# Marec Insights Studio: how to use

1. **Add your data.** Drag in an Excel, CSV or PDF export (payroll, timekeeping, schedules, HRIS). No file? Sample data is already loaded.
2. **Pick a task.** The four analytics steps are built into the five engagement phases. Clean & mask data, Check an AI tool, 30-day diagnostic, AI safety checklist, Scope an engagement, or Developer code.
3. **Review the result.** Sensitive and private fields are masked while numeric values stay intact (0% noise by default).
4. **Export & download.** Download datasets as Excel (.xlsx); download validation reports, 5-phase diagnostics, AI checklists, and Scope + WBS + Gantt proposals as PDF (.pdf) or WBS/Gantt schedules as Excel (.xlsx).
5. **Public AI tip.** Use the Masked Data copy (sensitive/private data masked, numbers preserved) with public AI chat boxes, and keep unmasked real data restricted.

## Open-Source Stack
- **pandas + openpyxl:** Excel (.xlsx) exports
- **fpdf2:** Branded PDF reports, checklists & proposals
- **plotly:** Interactive Gantt timelines & analytical charts

## Run it
    python -m pip install -r requirements.txt
    python -m streamlit run streamlit_app.py