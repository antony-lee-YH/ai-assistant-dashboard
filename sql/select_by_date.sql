-- 取最新資料看是否漏跑
SELECT * FROM `customer-360-320303.eu_dev.aia_cosmos_data`
WHERE session_date >= DATETIME("2026-12-21 00:00:00")
  AND session_date < DATETIME("2026-12-30 00:00:00")

LIMIT 1000