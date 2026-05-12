SELECT
  device_id,
  device_type,
  count(*) AS anomaly_count,
  round(avg(score), 4) AS average_score,
  round(max(score), 4) AS peak_score
FROM anomalies
GROUP BY 1, 2
ORDER BY anomaly_count DESC, average_score DESC
LIMIT 10;
