-- nightly_claims_extract.sql
-- Owner: Data Engineering (claims warehouse)          Schedule: 01:30 IST daily
-- Produces the claims extract the data-science team trains on
-- (data/claims/claims.parquet is the 31 Dec 2025 run).
--
-- Change log
--   2023-11-02  initial version
--   2024-06-18  added claims_in_last_90d for the fraud team ("recent claim
--               activity on the policy"); reviewed, merged same day

SELECT
    c.claim_id,
    c.policy_id,
    c.claim_date,
    -- ... policy, diagnosis and billing columns omitted for brevity ...
    COUNT(*) OVER (
        PARTITION BY c.policy_id
        ORDER BY c.claim_date
        RANGE BETWEEN INTERVAL '90' DAY PRECEDING
                  AND INTERVAL '90' DAY FOLLOWING
    )                                            AS claims_in_last_90d,
    LENGTH(a.case_note)                          AS assessor_note_length,
    a.decision = 'REJECT'                        AS rejected
FROM claims c
LEFT JOIN assessments a USING (claim_id)
WHERE c.claim_date < DATE '2026-01-01';
