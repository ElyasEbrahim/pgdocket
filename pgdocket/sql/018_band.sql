-- 018: labels drawn within the top band of a yes/no decision's scores (#53).
--
-- With labels drawn at random, calibrate can certify a threshold only where at least 58 labelled rows are accepted,
-- which for an answer on a few percent of rows never happens (#51). Labels drawn at random within the band of the rows
-- the model scores highest are a random sample of every part of the band above a threshold, so the threshold's
-- guarantee holds there unchanged (#53). A label drawn in a band records the version whose scores set the band and the
-- band's cut; it counts for that version's threshold only. A row can be in a band and labelled another way as well: it
-- keeps its own kind of label (random, stratified, ...), and the band columns record that it is in the band too.

ALTER TABLE docket.label DROP CONSTRAINT label_sampling_check;
ALTER TABLE docket.label ADD CONSTRAINT label_sampling_check
    CHECK (sampling IN ('random', 'all', 'manual', 'audit', 'stratified', 'weighted', 'band'));
ALTER TABLE docket.label ADD COLUMN band_version int, ADD COLUMN band_cut float8;
ALTER TABLE docket.label ADD CONSTRAINT label_band_check
    CHECK ((band_version IS NULL) = (band_cut IS NULL) AND (sampling <> 'band' OR band_cut IS NOT NULL));

-- How a row was chosen, when it is labelled again (010): a band draw never changes the kind a row already has.
CREATE OR REPLACE FUNCTION docket.label_sampling(old_sampling text, old_strata text[], new_sampling text, new_strata text[],
                                                 OUT sampling text, OUT strata text[])
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN old_sampling = 'random' THEN 'random'
                WHEN new_sampling = 'band' AND old_sampling IS NOT NULL THEN old_sampling
                WHEN new_sampling = 'stratified' OR old_sampling = 'stratified' THEN 'stratified'
                ELSE new_sampling END,
           CASE WHEN old_sampling = 'random' THEN NULL
                WHEN new_sampling = 'band' AND old_sampling IS NOT NULL THEN old_strata
                WHEN new_sampling = 'stratified' OR old_sampling = 'stratified' THEN
                    ARRAY(SELECT DISTINCT x FROM unnest(coalesce(old_strata, '{}') || coalesce(new_strata, '{}')) x ORDER BY x)
                ELSE NULL END
$$;
