-- Zippto Night Owl: cleaning + 12 answers (DuckDB). Run from the folder with the CSV files.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv_auto('orders.csv', types={'created_at':'VARCHAR'});

-- Costs are read from the cost sheet, not typed by hand
CREATE OR REPLACE TABLE cost AS SELECT * FROM read_json_auto('cost_sheet.json');

-- 1) One clock (IST = UTC + 5h30), one spelling per city, refund ids linked to their order
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE (city, created_at), created_at, city AS raw_city,
  replace(order_id,'-R','') AS base_id,
  CASE WHEN created_at LIKE '%Z'
       THEN strptime(created_at,'%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
       ELSE strptime(created_at,'%Y-%m-%d %H:%M:%S') END AS ts_ist,
  CASE lower(trim(city))
       WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
       WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
       WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
       WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city
FROM raw;

-- 2) Remove duplicates (keep the app copy)
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM std
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system, created_at, raw_city) = 1;  -- 'app' sorts before 'legacy_pos'

-- 3) Delivered, non-test orders, with their refund attached
CREATE OR REPLACE TABLE refunds AS
SELECT base_id, -sum(gmv) AS refund FROM dedup WHERE status='REFUNDED' AND NOT is_test GROUP BY 1;

CREATE OR REPLACE TABLE orders_clean AS
SELECT d.*, coalesce(r.refund,0) AS refund,
  hour(ts_ist) < 4 AS is_night,
  ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
  k.gross_margin_on_goods*(gmv-discount) + delivery_fee AS net_revenue,
  c.rider_cost_per_order AS rider_cost, k.packaging_cost_per_order AS packaging
FROM dedup d
CROSS JOIN cost k
LEFT JOIN refunds r USING (base_id)
JOIN read_csv_auto('cost_rider_by_hour.csv') c ON c.hour = hour(d.ts_ist)
WHERE d.status='DELIVERED' AND NOT d.is_test;

-- Night store cost: every night-enabled store, every night since launch, even with no orders
CREATE OR REPLACE TABLE store_cost AS
SELECT CASE left(store_id,4) WHEN 'SBEN' THEN 'Bengaluru' WHEN 'SMUM' THEN 'Mumbai'
              WHEN 'SGUR' THEN 'Gurugram' ELSE 'Hyderabad' END AS city,
  count(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost) * (SELECT date_diff('day', DATE '2026-09-28', max(ts_ist)::DATE)+1 FROM orders_clean) AS cost
FROM read_csv_auto('stores.csv') WHERE night_enabled GROUP BY 1;

-- Q1
SELECT count(*) AS q1_delivered_orders FROM orders_clean;
-- Q2
SELECT city, round(sum(gmv-refund),2) AS q2_net_gmv FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
-- Q3
SELECT round(100.0*avg(is_night::INT),2) AS q3_night_share_pct FROM orders_clean WHERE since_launch;
-- Q4, Q5, Q9
SELECT is_night, count(*) AS orders, round(avg(gmv),2) AS q4_aov,
  round(100.0*avg((delivered_minutes<=promised_minutes)::INT),2) AS q5_on_time_pct,
  round(100.0*sum(refund)/sum(gmv),2) AS q9_refund_pct
FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1;
-- Q6
SELECT is_night, round((sum(net_revenue-rider_cost-packaging)
    - CASE WHEN is_night THEN (SELECT sum(cost) FROM store_cost) ELSE 0 END)/count(*),2) AS q6_cm_per_order
FROM orders_clean WHERE since_launch GROUP BY is_night ORDER BY 1;
-- Q7
SELECT o.city, round((sum(net_revenue-rider_cost-packaging)-any_value(s.cost))/count(*),2) AS q7_night_cm_per_order
FROM orders_clean o JOIN store_cost s USING (city) WHERE since_launch AND is_night GROUP BY 1 ORDER BY 2;
-- Q8
SELECT round(100.0*avg((n>=2)::INT),2) AS q8_night_repeat_pct FROM
  (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1);
-- Q10
SELECT (SELECT count(*) FROM std) - (SELECT count(*) FROM dedup) AS q10_duplicates_removed;
-- Q11
SELECT count(*) AS q11_utc_raw_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH n AS (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1),
g AS (
  SELECT experiment_group, count(*) AS users, sum(coalesce(n,0)) AS night_orders,
         sum(coalesce(n,0))*1.0/count(*) AS per_user
  FROM read_csv_auto('experiment_assignment.csv') e LEFT JOIN n USING (customer_id) GROUP BY 1)
SELECT experiment_group, users, night_orders, round(per_user,4) AS q12_orders_per_user,
  round(100*(per_user / max(per_user) FILTER (WHERE experiment_group='control') OVER () - 1),2) AS q12_lift_pct
FROM g ORDER BY 1;
