-- 019: thresholds from the review queue: review and audit labels (#55).
--
-- A decision in use produces labels that calibrate otherwise leaves out: people review the rows between the recall
-- threshold and the precision threshold, and an audit labels rows `auto` accepted. Drawn as one queue under one
-- calibration, they are a stratified sample with known probabilities: every row of the review band, and a simple
-- random sample of the accepted rows. `calibrate --with-review` bounds precision from them exactly (#55).
--
-- A queue records what the bound needs: the band's edges, the candidate thresholds, and how many accepted rows are at
-- or above each. Its rows are those of the band and those drawn for the audit. Rows labelled before the queue was
-- drawn are left out: their labels set the bands. One queue per version; drawing again replaces it.

CREATE TABLE docket.review_queue (
    decision_id     bigint NOT NULL REFERENCES docket.decision ON DELETE CASCADE,
    version         int NOT NULL,
    fitted_at       text NOT NULL,             -- the calibration whose bands the queue was drawn under
    threshold       float8,                    -- its precision threshold (NULL: it accepted no row)
    lo              float8,                    -- the band's lower edge, its recall threshold (NULL: from the bottom)
    candidates      float8[] NOT NULL,         -- score quantiles accepting 1 %, 2 %, ... of the queue's table
    accepted_above  int[] NOT NULL,            -- accepted rows at or above each candidate
    accepted        int NOT NULL,              -- accepted rows
    drawn_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (decision_id, version)
);

CREATE TABLE docket.review (
    decision_id  bigint NOT NULL,
    version      int NOT NULL,
    row_key      text NOT NULL,
    part         text NOT NULL CHECK (part IN ('band', 'audit')),
    score        float8 NOT NULL,
    PRIMARY KEY (decision_id, version, row_key),
    FOREIGN KEY (decision_id, version) REFERENCES docket.review_queue ON DELETE CASCADE
);

ALTER TABLE docket.label DROP CONSTRAINT label_sampling_check;
ALTER TABLE docket.label ADD CONSTRAINT label_sampling_check
    CHECK (sampling IN ('random', 'all', 'manual', 'audit', 'stratified', 'weighted', 'band', 'review'));

-- How a row was chosen, when it is labelled again (010, 018): a band or review draw never changes the kind a row
-- already has.
CREATE OR REPLACE FUNCTION docket.label_sampling(old_sampling text, old_strata text[], new_sampling text, new_strata text[],
                                                 OUT sampling text, OUT strata text[])
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN old_sampling = 'random' THEN 'random'
                WHEN new_sampling IN ('band', 'review') AND old_sampling IS NOT NULL THEN old_sampling
                WHEN new_sampling = 'stratified' OR old_sampling = 'stratified' THEN 'stratified'
                ELSE new_sampling END,
           CASE WHEN old_sampling = 'random' THEN NULL
                WHEN new_sampling IN ('band', 'review') AND old_sampling IS NOT NULL THEN old_strata
                WHEN new_sampling = 'stratified' OR old_sampling = 'stratified' THEN
                    ARRAY(SELECT DISTINCT x FROM unnest(coalesce(old_strata, '{}') || coalesce(new_strata, '{}')) x ORDER BY x)
                ELSE NULL END
$$;
