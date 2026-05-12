WITH minute_counts AS (
  SELECT
    date_trunc('minute', timestamp) AS minute_bucket,
    device_type,
    count(*) AS anomaly_count
  FROM anomalies
  GROUP BY 1, 2
),
pairs AS (
  SELECT
    left_counts.device_type AS left_type,
    right_counts.device_type AS right_type,
    left_counts.minute_bucket,
    left_counts.anomaly_count AS left_count,
    right_counts.anomaly_count AS right_count
  FROM minute_counts AS left_counts
  JOIN minute_counts AS right_counts
    ON left_counts.minute_bucket = right_counts.minute_bucket
   AND left_counts.device_type < right_counts.device_type
)
SELECT
  left_type,
  right_type,
  round(corr(left_count, right_count), 4) AS anomaly_count_correlation
FROM pairs
GROUP BY 1, 2
ORDER BY anomaly_count_correlation DESC;
