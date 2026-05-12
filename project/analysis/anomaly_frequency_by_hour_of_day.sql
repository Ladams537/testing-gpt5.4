SELECT
  EXTRACT(hour FROM timestamp) AS hour_of_day,
  anomaly_type,
  count(*) AS anomaly_count
FROM anomalies
GROUP BY 1, 2
ORDER BY 1, 2;
