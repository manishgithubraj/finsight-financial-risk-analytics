# Getting started on Windows (about 20 minutes)

Everything is already generated and tested. The CSVs are in `data/raw/`, so you do **not** have to regenerate anything.
Your job is only to run it on your machine, in this order.

## Step 1. Unzip and open in VS Code
Unzip `finsight.zip` to e.g. `C:\Users\I142\finsight`, then in VS Code: **File > Open Folder** > choose `finsight`.
Open a terminal: **Terminal > New Terminal**.

## Step 2. Install the Python libraries
```
python -m pip install -r requirements.txt
```
(`cryptography` in that list is required; MySQL 8 logs in with a method that needs it.)

## Step 3. Create the tables in MySQL
1. Open **MySQL Workbench** and connect to your local instance.
2. **File > Open SQL Script** > `sql/01_schema.sql`.
3. Click the lightning bolt (run all).
Expected: 7 tables created in database `finsight`, no red errors.

## Step 4. Load the data
In the VS Code terminal:
```
python python/02_load_to_mysql.py
```
Type your MySQL root password when asked (it does not show while typing).
Expected final lines:
```
  customers                10,000
  payment_methods               5
  merchants                   300
  accounts                 10,000
  transactions            120,150
  transaction_details     120,150
  repayments               96,672
```
Passwords with special characters like `@` or `#` are handled. If you still get a connection error, paste it to me.

## Step 5. Remove duplicates with a view
In Workbench open and run `sql/02_clean_view.sql`.
Expected: `raw_rows = 120150`, `clean_rows = 120000`.

## Step 6. Learn SQL (the most valuable part)
Open `sql/PRACTICE_QUESTIONS.md`, write each query yourself in Workbench, and then compare with
`sql/03_analysis_queries.sql`. Send me your attempts and I will review them the way your brief asks
(what is right, what is wrong, the corrected version, what the output means for the business).

Quick self-check, Q1 should return `113774 | 468341083.09 | 4116.42`.

## Step 7. Python analysis
In VS Code open `notebooks/03_eda_risk_anomaly.ipynb`, click **Select Kernel** (top right) > your Python, then **Run All**.
It prints the same numbers shown in the notebook, saves charts to `docs/`, and writes Power BI tables to `data/processed/powerbi/`.

## Step 8. Power BI
Follow `powerbi/POWERBI_GUIDE.md`.

## Step 9. Databricks
Follow the instructions at the top of `databricks/04_medallion_pipeline.py`.

## Step 10. GitHub
```
git init
git add .
git commit -m "FinSight: fintech risk and customer analytics project"
```
Create an empty repo on github.com, then run the two commands it shows (`git remote add origin ...` and `git push -u origin main`).
Do read `README.md` first and edit the "My results" section after you have run everything.
