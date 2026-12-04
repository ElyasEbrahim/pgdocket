-- 017: a floor on disagreements for estimate's usual interval (#52).
--
-- docket.estimate() trusted the usual interval (PPI++, estimate +- z*se) once the labels held 10 rows with the answer
-- and 10 without. That floor counts labels, not the model's errors, and the correction is made of the labelled rows
-- where the model and the label disagree: with few of them it is the mean of a rare, skewed variable, and its error
-- bar is too short (#51: 91 % in one cell of DecideSQL's decisions). The usual interval now also needs 5 labelled
-- rows where the model's answer and the label disagree; below either floor the betting interval of migration 012 is
-- used, as below the first. The function gains a column, `disagreements`, so it is dropped and created again.

DROP FUNCTION docket.estimate(text, text, text, float8, text[]);
CREATE FUNCTION docket.estimate(
    p_name text, p_answer text DEFAULT NULL, p_where text DEFAULT NULL, p_level float8 DEFAULT 0.95,
    p_sampling text[] DEFAULT ARRAY['random']
) RETURNS TABLE (
    answer text, rows_in_scope bigint, judged bigint, labels bigint, labels_with bigint, disagreements bigint,
    model_count float8, estimate float8, ci_low float8, ci_high float8,
    labels_only_low float8, labels_only_high float8, lambda float8, reliable boolean, method text, note text
)
LANGUAGE plpgsql STABLE AS $$
DECLARE
    d       docket.decision;
    spec    jsonb;
    answers text[];
    ans     text;
    z       float8 := docket.norm_ppf(0.5 + p_level / 2);
    cond    text := CASE WHEN p_where IS NULL OR btrim(p_where) = '' THEN 'true' ELSE p_where END;
    s       record;
    lam     float8;
    theta   float8;
    se      float8;
    se_l    float8;
    n_tot   float8;
    ys      float8[];
    fs      float8[];
    ci      float8[];
BEGIN
    SELECT * INTO d FROM docket.decision WHERE name = p_name;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'docket: no decision named %', p_name;
    END IF;
    SELECT v.spec INTO spec FROM docket.version v WHERE v.decision_id = d.id AND v.version = d.active_version;
    IF p_answer IS NOT NULL THEN
        answers := ARRAY[p_answer];
    ELSIF spec->>'kind' = 'noul' THEN
        answers := ARRAY['yes'];
    ELSE
        SELECT array_agg(o->>'name' ORDER BY ord) INTO answers FROM jsonb_array_elements(spec->'options') WITH ORDINALITY AS t(o, ord);
    END IF;

    FOREACH ans IN ARRAY answers LOOP
        -- One pass over the scope: f = the model said `ans` (0/1); y = the label says `ans` (0/1, labelled rows only).
        EXECUTE format($q$
            WITH scope AS (
                SELECT v.status, v.answer, s.%1$I::text AS k
                FROM %2$s s JOIN docket.%3$I v ON v.key = s.%1$I
                WHERE %4$s
            ), rows AS (
                SELECT sc.status, (sc.answer = %5$L)::int AS f, l.label IS NOT NULL AS labelled, (l.label = %5$L)::int AS y
                FROM scope sc
                LEFT JOIN docket.label l ON l.decision_id = %6$s AND l.row_key = sc.k AND l.sampling = ANY(%7$L::text[])
            )
            SELECT count(*) AS in_scope,
                   count(*) FILTER (WHERE status = 'judged') AS judged,
                   count(*) FILTER (WHERE status = 'judged' AND labelled) AS n,
                   count(*) FILTER (WHERE status = 'judged' AND NOT labelled) AS nu,
                   coalesce(sum(y) FILTER (WHERE status = 'judged' AND labelled), 0) AS k,
                   count(*) FILTER (WHERE status = 'judged' AND labelled AND f <> y) AS dis,
                   avg(f) FILTER (WHERE status = 'judged') AS f_all,
                   var_samp(f) FILTER (WHERE status = 'judged') AS var_f,
                   avg(f) FILTER (WHERE status = 'judged' AND NOT labelled) AS fu,
                   var_samp(f) FILTER (WHERE status = 'judged' AND NOT labelled) AS var_fu,
                   avg(f) FILTER (WHERE status = 'judged' AND labelled) AS fl,
                   var_samp(f) FILTER (WHERE status = 'judged' AND labelled) AS var_fl,
                   avg(y) FILTER (WHERE status = 'judged' AND labelled) AS ybar,
                   var_samp(y) FILTER (WHERE status = 'judged' AND labelled) AS var_y,
                   covar_samp(y, f) FILTER (WHERE status = 'judged' AND labelled) AS cov_yf
            FROM rows
        $q$, d.key_column, d.source, 'v_' || p_name, cond, ans, d.id, p_sampling) INTO s;

        answer := ans; rows_in_scope := s.in_scope; judged := s.judged; labels := s.n; labels_with := s.k;
        disagreements := s.dis;
        model_count := coalesce(s.f_all, 0) * s.judged;
        estimate := NULL; ci_low := NULL; ci_high := NULL; labels_only_low := NULL; labels_only_high := NULL;
        lambda := NULL; reliable := false; method := NULL; note := NULL;
        n_tot := s.judged;

        IF s.n < 2 THEN
            note := 'no random-sample labels in scope: import some with pgdocket label --sample N';
        ELSIF s.k = 0 OR s.k = s.n THEN
            note := format('no labelled rows %s this answer among %s: cannot estimate; label more rows',
                           CASE WHEN s.k = 0 THEN 'with' ELSE 'without' END, s.n);
        ELSE
            se_l := sqrt(s.var_y / s.n);
            labels_only_low := greatest(0, s.ybar - z * se_l) * n_tot;
            labels_only_high := least(1, s.ybar + z * se_l) * n_tot;
            IF s.nu < 2 THEN
                lam := 0; theta := s.ybar; se := se_l;
            ELSE
                lam := CASE WHEN coalesce(s.var_f, 0) <= 0 THEN 0
                            ELSE least(1, greatest(0, s.cov_yf / ((1 + s.n::float8 / s.nu) * s.var_f))) END;
                theta := s.ybar + lam * (s.fu - s.fl);
                se := sqrt(greatest(0, (s.var_y + lam * lam * s.var_fl - 2 * lam * s.cov_yf) / s.n
                                        + lam * lam * s.var_fu / s.nu));
            END IF;
            estimate := theta * n_tot;
            ci_low := greatest(0, theta - z * se) * n_tot;
            ci_high := least(1, theta + z * se) * n_tot;
            lambda := lam;
            method := 'normal';
            reliable := least(s.k, s.n - s.k) >= 10 AND s.dis >= 5;
            IF least(s.k, s.n - s.k) >= 10 AND s.dis < 5 THEN
                note := format('only %s labelled rows where the model''s answer and the label disagree; the usual interval needs 5', s.dis);
            ELSIF NOT reliable THEN
                note := format('only %s labelled rows with and %s without this answer; the interval may be too narrow (need 10 each)',
                               s.k, s.n - s.k);
            END IF;
        END IF;
        -- Below the floor, from labels drawn at random only: the betting interval, valid at any number of labels.
        IF NOT reliable AND s.n >= 1 AND p_sampling <@ ARRAY['random']::text[] THEN
            EXECUTE format($q$
                SELECT array_agg((l.label = %5$L)::int::float8 ORDER BY l.labeled_at, md5(l.row_key)),
                       array_agg(coalesce((v.answer = %5$L)::int, 0)::float8 ORDER BY l.labeled_at, md5(l.row_key))
                FROM %2$s s JOIN docket.%3$I v ON v.key = s.%1$I
                JOIN docket.label l ON l.decision_id = %6$s AND l.row_key = s.%1$I::text AND l.sampling = ANY(%7$L::text[])
                WHERE v.status = 'judged' AND (%4$s)
            $q$, d.key_column, d.source, 'v_' || p_name, cond, ans, d.id, p_sampling) INTO ys, fs;
            ci := docket.betting_interval(ys, fs, model_count, s.judged, 1 - p_level);
            IF ci IS NOT NULL THEN
                ci_low := ci[1] * n_tot;
                ci_high := ci[2] * n_tot;
                estimate := least(greatest(coalesce(estimate, s.k::float8 / s.n * n_tot), ci_low), ci_high);
                reliable := true;
                method := 'betting';
                note := NULL;
            END IF;
        END IF;
        IF s.in_scope > s.judged THEN
            note := concat_ws('; ', note, format('%s rows in scope are not judged yet and are not counted', s.in_scope - s.judged));
        END IF;
        RETURN NEXT;
    END LOOP;
END $$;

