# Zippto Night Owl

Are late-night (00:00-04:00 IST) orders making or losing money?

## Run
1. Unzip the dataset into this folder (raw data is not stored in the repo).
2. `pip install duckdb pandas numpy scipy`
3. `python run.py`
4. `python experiment.py`
5. `python prepare_data.py`, then `streamlit run app.py` (needs `pip install streamlit`)

## Files
- `zippto.sql`: cleaning steps and the 12 business questions
- `run.py`: runs the SQL and prints the answers
- `experiment.py`: free delivery vs control (randomisation, effects, confidence intervals, novelty)
- `prepare_data.py`: builds the cleaned dashboard file `dashboard_data.csv.gz`
- `app.py`: Streamlit dashboard

## Assumptions
- Net revenue follows the cost sheet: margin % x (GMV - discount) + delivery fee. Refunds are not subtracted from margin.
- Night store cost covers every night-enabled store for every night since launch, including nights with no orders.
- Refunds are attributed to the original order's time and city.
- Duplicates are rows sharing an order_id; the app copy is kept when there is one.
