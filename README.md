# Campus Placement Intelligence System

A Python and Streamlit web application built for a business school placement department to evaluate placement performance, recruitment funnel efficiency, student employability indicators, hypothetical scenario planning, and data-driven management insights.

## Project Structure

```text
.
├── .streamlit/
│   └── config.toml
├── data/
│   └── sample_campus_placement.csv
├── utils/
│   ├── __init__.py
│   ├── analytics.py
│   ├── charts.py
│   ├── data_loader.py
│   ├── insights.py
│   ├── metrics.py
│   ├── schema.py
│   └── what_if.py
├── .gitignore
├── app.py
├── requirements.txt
└── README.md
```

## Key Capabilities

1. **CSV Upload & Validation**: Validates schema coverage, duplicate rows/`Student_ID`s, missing values, numeric type errors, range anomalies, and funnel consistency while adapting gracefully when optional columns are omitted.
2. **Executive Dashboard**: Dynamic KPI cards for Total Students, Total Placed, Placement Percentage, Average Package (LPA), Highest Package (LPA), and Total Offers Received.
3. **Placement Analytics**: Interactive Plotly visualizations across department placement rates, company recruitment, compensation distribution, average package by department, status distribution, and stage-to-stage funnel conversion.
4. **Student Performance Analysis**: Evaluates statistical associations between placement outcomes and CGPA, internships, certifications, aptitude score, communication score, and training hours, while explicitly distinguishing correlation from causation.
5. **What-If Scenario Analysis**: Interactive simulation of hypothetical training budget, training hours, shortlisting rate, and interview conversion assumptions (explicitly labeled as estimates).
6. **Management Insights**: Automatically surfaces lagging departments, higher-paying recruiters, top funnel bottlenecks, associated indicators, and evidence-backed recommendations strictly from the active dataset.
7. **Filtering & Exports**: Sidebar filters (Department, Graduation Year, Placement Status, Company) with Reset Filters, plus CSV downloads for both filtered data and the sample dataset.

## Setup & Local Execution

1. Create and activate the virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. Run the application locally:
   ```powershell
   streamlit run app.py
   ```
