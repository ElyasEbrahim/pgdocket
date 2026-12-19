# References

Every source pgdocket builds on, applies or measures itself against, grouped by the feature it shaped. Each entry says where it is used. Titles and authors of arXiv papers were checked against arXiv's metadata when they were added (most on 2026-10-27); venues are given where the paper or its arXiv record states one.

[At a glance](#at-a-glance) · [Built on](#built-on) · [Data](#data) · [Thresholds and calibration](#thresholds-and-calibration) · [Counts](#counts-with-error-bars) · [Shares by group](#shares-by-group) · [Weighted shares](#weighted-shares) · [Several models](#several-models) · [Review planning](#review-planning) · [Recall targets](#recall-targets) · [Comparing versions](#comparing-versions) · [Drift checks](#drift-checks) · [Audits](#audits) · [Rows that steer the model](#rows-that-steer-the-model) · [Other backends](#other-backends) · [Other deciders](#other-deciders) · [Clustered rows](#clustered-rows) · [The review queue](#the-review-queue) · [Imperfect labels](#imperfect-labels) · [Jev in applied studies](#jev-in-applied-studies) · [Landscape](#landscape)

## At a glance

The work behind each feature; details and links in the sections below.

| Feature | What it applies |
| --- | --- |
| [Thresholds with guarantees](#thresholds-and-calibration) (`check`, `calibrate`) | One-sided Clopper–Pearson bounds with fixed-sequence testing (Learn then Test: Angelopoulos, Bates, Candès, Jordan & Lei, 2021). Per-answer guarantees after class-conditional conformal prediction (Ding et al., 2023). Temperature scaling (Guo et al., 2017) and Platt scaling. |
| [Counts with error bars](#counts-with-error-bars) (`estimate`) | Prediction-powered inference (Angelopoulos, Bates, Fannjiang, Jordan & Zrnic, 2023) and PPI++ (Angelopoulos, Duchi & Zrnic, 2023). Below the floor of 10 labelled rows each way, or of 5 labelled disagreements with the model (#52; the normal interval and few events: Brown, Cai & DasGupta, 2001), betting intervals (Waudby-Smith & Ramdas, 2024), as in PPI's nonasymptotic variant. Related: anytime-valid PPI (Kilian, Cortinovis & Caron, 2025), prediction-powered e-values (Csillag, Struchiner & Goedert, 2025). |
| [Shares by group](#shares-by-group) (`estimate --by`) | PPI++ within each group, with labels allocated across groups as in stratified PPI (Fisch et al., 2024) and in allocating human oversight across segments (Ye, Lyu & Tao, 2026); subgroups need their own correction (Mozer, 2026). Related: Multiple-PPI (Cowen-Breen et al., 2026), ABae (Kang et al., 2021). |
| [Weighted shares](#weighted-shares) (`estimate --weight`) | Sampling in proportion to size (Hansen & Hurwitz, 1943) by sequential Poisson sampling (Ohlsson, 1998), since a sample of a join's input is not one of its output (Chaudhuri, Motwani & Narasayya, 1999); Kish's effective sample size. Below the floor, betting intervals for weighted sampling without replacement (Shekhar, Xu, Lipton, Liang & Ramdas, 2023). Related: PPI with nonuniform samples (Kluger et al., 2025), BaS (Zhu et al., 2026). |
| [Several models](#several-models) (`estimate --with`, also `--by`, `--weight`) | Multiple-PPI's estimator (Cowen-Breen et al., 2026), with the cheapest mix from multifidelity Monte Carlo (Peherstorfer, Willcox & Gunzburger, 2016), whose one-model case is double sampling (Neyman, 1938). By group, each group's own multifidelity plan. With weights, two-phase sampling in proportion to weight and its regression estimator (Särndal, Swensson & Wretman, 1992). Below the floor, betting intervals from the labels and a version that judged every row (Waudby-Smith & Ramdas, 2024). Related: stratified multifidelity Monte Carlo (Geraci, Schiavazzi & Zanoni, 2025), OPAL (Ma & Candès, 2026), two-phase multiwave PPI (Kluger & Bates, 2026). |
| [Review planning](#review-planning) (`plan`) | Probably approximately correct labels (Candès, Ilyas & Zrnic, 2025). |
| [Recall targets](#recall-targets) (`calibrate --recall-target`) | SUPG (Kang et al., 2020) and BARGAIN (Zeighami, Shankar & Parameswaran, 2026). |
| [Comparing versions](#comparing-versions) (`compare`) | An exact sign test on the disagreements (Dixon & Mood, 1946) and the bootstrap (Efron, 1979). |
| [Drift checks](#drift-checks) (`drift`) | Two-sample tests on a model's own outputs (Failing Loudly: Rabanser, Günnemann & Lipton, 2019), with evidence that never expires by universal inference (Wasserman, Ramdas & Balakrishnan, 2020) over Krichevsky–Trofimov mixtures. Labelled rows asked again (Li, 2026) in a rotating panel, whose first re-asks in a series add to evidence that never expires by betting (Waudby-Smith & Ramdas, 2024); conformal test martingales (Vovk, 2021) were tried and set aside. |
| [Audits](#audits) (`audit`) | Harmful-shift tracking (Podkopaev & Ramdas, 2022) with betting e-processes (Waudby-Smith & Ramdas, 2024) and Ville's inequality. Prediction-powered audits (Zhang et al., 2026; Csillag et al., 2025) examined and not built (#41). |
| [Rows that steer the model](#rows-that-steer-the-model) (`check --steer`, `--untrusted`, `--harden`) | The attacks reported by Datadog Security Labs, Check Point and HiddenLayer (2026) and by Wu & Lim (2026). Erase-and-check (Kumar et al., 2024), the vote of structured ablation for keep-one (Levine & Feizi, 2020), and spotlighting (Hines et al., 2024). Adaptive attacks (Nasr et al., 2025), the reason #49 let an author try again; bias-aware prompting (Yin et al., 2026), the basis of #50's sentence against claims. |
| [Other backends](#other-backends) (`check --backend URL`, `jevbench backends`) | Laya (Convai Innovations, 2026), open weights, run locally and measured against Jev on the same labels. Earlier comparisons of the two reviewed their published specifications (dos Santos Barbosa, 2026). |
| [Other deciders](#other-deciders) (`jevbench decidesql`) | DecideSQL's 1.0 million recorded decisions from 18 deciders (Hassanzadeh, Vu & Subramanian, 2026). pgdocket's thresholds and counts were replayed on them, and compared with the numbers DecideSQL shows from its own calibration: Platt scaling on labels stratified by score. |
| [Clustered rows](#clustered-rows) (`jevbench clusters`) | Whether guarantees hold when a table grows by new clusters, the failure Certified Selective Automation (Gan et al., 2026) and Cluster-Robust PPI (Broska & Howes, 2026) found elsewhere. Cluster-aware arms: TaskBoot, Cluster-Robust PPI++, and Korn & Graubard's (1998) effective sample size. |
| [The review queue](#the-review-queue) (`label --review-queue`, `calibrate --with-review`) | Thresholds from the labels a decision in use produces: the review band, labelled in full, and an audit of the accepted rows. An exact stratified bound, where auditing LLM judges from positive and unlabelled outputs (Zhang et al., 2026) and adaptive human auditing (Gao et al., 2026) give estimates. |
| [Imperfect labels](#imperfect-labels) (`jevbench imperfect`) | What a guarantee certified against free labels is worth against careful ones, and whether a free label on every row can stand in for the model, as noisy-label corrections do for estimates (PA-DSL: Chew & Williams, 2026). Related: robust conformalized selection (Yu, Wei & Jing, 2026). |
| [Design](#built-on) | pg-jev (realZachi) and TypeSafe's Jev, which pgdocket builds on. winkrun's list of pg-jev caveats (4 October 2026) shaped the design. |

## Built on

- **pg-jev.** [realZachi/pg-jev](https://github.com/realZachi/pg-jev), the Postgres extension pgdocket starts from (PostgreSQL License): its README, CHANGELOG, AGENTS.md, `sql/jev--0.2.1.sql`, `test/mock_api.py` and skill references. pgdocket speaks the same `/v1/systemone` API and borrows its request wording. Used throughout; teardown in [REPORT.md](REPORT.md).
- **pg-jev documentation.** [pgjev.com docs](https://pgjev.com/docs.md) · [Where it runs](https://pgjev.com/docs/getting-started/where-it-runs.md). Used in [REPORT.md](REPORT.md) and [ADR 0001](docs/adr/0001-external-worker-not-extension.md).
- **winkrun.** *不用向量索引，Postgres 也能做语义过滤：pg-jev 上手* (WeChat article, 4 October 2026; not redistributed here). Its list of pg-jev caveats shaped the design ([REPORT.md](REPORT.md)).
- **TypeSafe.** [Documentation](https://docs.typesafe.ai) · [Models](https://docs.typesafe.ai/models) (jev-1.13.0, jev-1.14.0) · [Jev 1.13 model jaggedness](https://docs.typesafe.ai/model-jaggedness/jev-1.13). The decision model behind almost every measurement here; [Laya](#other-backends) is the other.

## Data

- **CFPB Consumer Complaint Database.** [consumerfinance.gov](https://www.consumerfinance.gov/data-research/consumer-complaints/). The bureau stopped publishing narratives in August 2026 ([American Banker](https://americanbanker.com/news/cfpb-will-no-longer-publish-consumer-complaint-narratives), [Sheppard Mullin](https://www.sheppard.com/insights/blogs/cfpb-stops-publishing-consumer-complaint-narratives-and-visualizations)). The 2,000 narratives used here come from a [CC0 mirror on Hugging Face](https://huggingface.co/datasets/BEE-spoke-data/consumer-finance-complaints). Used in Phase 0 ([findings](docs/phase0/FINDINGS-jev-1.13.md)), `check`, recall targets, drift and audits; the consumer's state, from the same source shard, groups them by region for [shares by group](docs/phase1/groups.md), and the complaints in that shard that carry each narrative word for word give the join for [weighted shares](docs/phase1/weights.md). Three stored sets of answers to the same complaints (Jev one row and 20 rows per request, Laya) compare models for [several models](docs/phase1/models.md), by region for [several models by group](docs/phase1/models.md#by-group), and over the complaints that carry the texts for [several models, weighted](docs/phase1/models.md#weighted-shares).
- **Kubernetes issues.** Public issues of [kubernetes/kubernetes](https://github.com/kubernetes/kubernetes), with the SIG and kind labels its maintainers applied, fetched with the GitHub CLI (`jevbench.ghissues`). Used in the [triage study](docs/phase1/kubernetes-triage.md) and every Phase 1 evaluation.
- **DecideBench**, DecideSQL's three datasets, through [decidesql/decide-sql](https://github.com/decidesql/decide-sql) at commit `96aaac7`. Not redistributed here. Used in [guarantees on 18 other deciders](docs/phase1/deciders.md) (#51). The data's own labels come from three sources:
  - *Vehicles.* NHTSA Office of Defects Investigation, consumer complaints received 2020–2024 ([static.nhtsa.gov/odi/ffdd/cmpl](https://static.nhtsa.gov/odi/ffdd/cmpl/)), public data. The labels are the complaint form and the component codes.
  - *Movies.* Rotten Tomatoes critic reviews: the Kaggle dataset [andrezaza/clapper-massive-rotten-tomatoes-movies-and-reviews](https://www.kaggle.com/datasets/andrezaza/clapper-massive-rotten-tomatoes-movies-and-reviews), version 4 (Andrea Villa). Kaggle lists it as CC0, but the reviews belong to their critics. It is used as in SemBench's Movie scenario: Lao, J., Zimmerer, A., Ovcharenko, O., Cong, T., Russo, M., Vitagliano, G., Cochez, M., Özcan, F., Gupta, G., Hottelier, T., Jagadish, H. V., Kissel, K., Schelter, S., Kipf, A. & Trummer, I. (2025). *SemBench: A Benchmark for Semantic Query Processing Engines.* VLDB 2026. [arXiv:2511.01716](https://arxiv.org/abs/2511.01716). The label is the critic's verdict.
  - *Products.* Amazon Reviews 2023 (McAuley Lab), Electronics, the first 250,000 lines: Hou, Y., Li, J., Fu, X., He, Z., Yan, A., Chen, X. & McAuley, J. (2024). *Bridging Language and Items for Retrieval and Recommendation: Benchmarking LLMs as Semantic Encoders.* ACL 2026. [arXiv:2403.03952](https://arxiv.org/abs/2403.03952). The label is the star rating.

## Thresholds and calibration

*`check`, `calibrate`, per-answer guarantees ([ADR 0003](docs/adr/0003-human-labels-are-the-oracle.md), [versions](docs/phase1/versions.md)).*

- Clopper, C. J. & Pearson, E. S. (1934). *The use of confidence or fiducial limits illustrated in the case of the binomial.* Biometrika 26(4), 404–413. [doi:10.1093/biomet/26.4.404](https://doi.org/10.1093/biomet/26.4.404). One-sided exact bounds behind every precision and recall guarantee, and the review plan.
- Angelopoulos, A. N., Bates, S., Candès, E. J., Jordan, M. I. & Lei, L. (2021). *Learn then Test: Calibrating Predictive Algorithms to Achieve Risk Control.* [arXiv:2110.01052](https://arxiv.org/abs/2110.01052). Fixed-sequence testing of candidate thresholds without a multiple-testing correction.
- Guo, C., Pleiss, G., Sun, Y. & Weinberger, K. Q. (2017). *On Calibration of Modern Neural Networks.* ICML 2017. [arXiv:1706.04599](https://arxiv.org/abs/1706.04599). Temperature scaling, the calibrator for choice decisions.
- Platt, J. (1999). *Probabilistic Outputs for Support Vector Machines and Comparisons to Regularized Likelihood Methods.* In *Advances in Large Margin Classifiers*, MIT Press. The calibrator for yes/no decisions.
- Zadrozny, B. & Elkan, C. (2002). *Transforming classifier scores into accurate multiclass probability estimates.* KDD 2002, 694–699. Isotonic calibration, compared in Phase 0 and not the default.
- Naeini, M. P., Cooper, G. F. & Hauskrecht, M. (2015). *Obtaining Well Calibrated Probabilities Using Bayesian Binning.* AAAI 2015. [doi:10.1609/aaai.v29i1.9602](https://doi.org/10.1609/aaai.v29i1.9602). Expected calibration error, as reported by `check` and `calibrate`.
- Mattei, P.-A. & Loureiro, B. (2026). *The Well-Tempered Classifier: Some Elementary Properties of Temperature Scaling.* [arXiv:2602.14862](https://arxiv.org/abs/2602.14862). Why temperature scaling stays the default ([research review](docs/research/2026-10-frontier-review.md)).
- Ding, T., Angelopoulos, A. N., Bates, S., Jordan, M. I. & Tibshirani, R. J. (2023). *Class-Conditional Conformal Prediction with Many Classes.* NeurIPS 2023. [arXiv:2306.09335](https://arxiv.org/abs/2306.09335). The basis of per-answer guarantees (`calibrate --per-answer`).
- Xu, Z., Karampatziakis, N. & Mineiro, P. (2024). *Active, anytime-valid risk controlling prediction sets.* NeurIPS 2024. [arXiv:2406.10490](https://arxiv.org/abs/2406.10490). Why re-running `calibrate` as labels arrive needed no change.
- Bista, B., Jadhav, D. H., Choudhary, V., Saxena, G., Perumal, A. P., Subedi, A. & Ammineni, J. (2026). *ConformalGuard: False-Positive-Controlled Action Gating for LM Classifiers.* COLM 2026. [arXiv:2610.14365](https://arxiv.org/abs/2610.14365). Its observation that zero-shot LLM scores take few distinct values supports thresholds on raw scores.

## Counts with error bars

*`estimate` ([counts](docs/phase1/counts.md); below the floor, [rare answers](docs/phase1/rare-answers.md)). Waudby-Smith & Ramdas (2024), whose betting intervals rare answers use below the floor (#30), is listed under [Audits](#audits).*

- Angelopoulos, A. N., Bates, S., Fannjiang, C., Jordan, M. I. & Zrnic, T. (2023). *Prediction-Powered Inference.* Science 382(6671), 669–674. [arXiv:2301.09633](https://arxiv.org/abs/2301.09633). Its nonasymptotic variant (App. C.2), betting intervals on the rectifier, is what `estimate` gives below the floor (#30).
- Angelopoulos, A. N., Duchi, J. C. & Zrnic, T. (2023). *PPI++: Efficient Prediction-Powered Inference.* [arXiv:2311.01453](https://arxiv.org/abs/2311.01453). The estimator `docket.estimate()` implements.
- Brown, L. D., Cai, T. T. & DasGupta, A. (2001). *Interval Estimation for a Binomial Proportion.* Statistical Science 16(2), 101–133. [doi:10.1214/ss/1009213286](https://doi.org/10.1214/ss/1009213286). The normal (Wald) interval covers poorly when the expected count is small. PPI++'s correction behaves like it when the model's disagreements are rare, which is why the usual interval also needs 5 of them (#52, [rare answers](docs/phase1/rare-answers.md#a-second-floor-disagreements-52)).
- Fisch, A. et al. (2024). *Stratified Prediction-Powered Inference for Hybrid Language Model Evaluation.* NeurIPS 2024. [paper](https://proceedings.neurips.cc/paper_files/paper/2024/file/c9fcd02e6445c7dfbad6986abee53d0d-Paper-Conference.pdf). A candidate for rare answers.
- Zrnic, T. & Candès, E. J. (2024). *Active Statistical Inference.* ICML 2024. [arXiv:2403.03208](https://arxiv.org/abs/2403.03208). Tested; not adopted (coverage fell for rare answers).
- Li, P., Zrnic, T. & Candès, E. J. (2025). *Robust Sampling for Active Statistical Inference.* NeurIPS 2025. [arXiv:2511.08991](https://arxiv.org/abs/2511.08991). Tested with the above; not adopted.
- Gligorić, K., Zrnic, T., Lee, C., Candès, E. & Jurafsky, D. (2025). *Can Unconfident LLM Annotations Be Used for Confident Conclusions?* NAACL 2025. [ACL Anthology](https://aclanthology.org/2025.naacl-long.179). Tested with the above; not adopted.
- Mozer, R. (2026). *PPI is the Difference Estimator: Recognizing the Survey Sampling Roots of Prediction-Powered Inference.* [arXiv:2603.19160](https://arxiv.org/abs/2603.19160).
- Kilian, V., Cortinovis, S. & Caron, F. (2025). *Anytime-valid, Bayes-assisted, Prediction-Powered Inference.* NeurIPS 2025. [arXiv:2505.18000](https://arxiv.org/abs/2505.18000). Prediction-powered confidence sequences, valid over time asymptotically; pgdocket's betting intervals hold at any sample size (#30).
- Csillag, D., Struchiner, C. J. & Goedert, G. T. (2025). *Prediction-Powered E-Values.* ICML 2025. [arXiv:2502.04294](https://arxiv.org/abs/2502.04294). Any inference written with e-values, made prediction-powered. Examined for audits (#41) with the above; not built.
- Emmenegger, N., Stahler, E. & Podimata, C. (2026). *Prediction-Powered Inference Across Many Tasks for AI Evaluation & Social Science Research.* [arXiv:2605.29249](https://arxiv.org/abs/2605.29249).
- Kawano, S., Li, Z. R. & Parker, P. A. (2026). *Prediction-Powered Smoothing and Validation for Disaggregated AI Evaluation.* [arXiv:2609.20758](https://arxiv.org/abs/2609.20758). A candidate for accuracy per segment.
- *Reducing Human Effort to Validate LLM Relevance Judgements via Stratified Sampling* (book chapter). [Springer](https://www.springerprofessional.de/en/reducing-human-effort-to-validate-llm-relevance-judgements-via-s/52210330). Prompted the stratified-labels experiment, which was not adopted ([results](results/stratified-labels/report.md)).

## Shares by group

*`estimate --by`, `--target`, `--draw` ([shares by group](docs/phase1/groups.md)). Stratified PPI (Fisch et al., 2024) and the subgroup caveat (Mozer, 2026) are listed under [Counts](#counts-with-error-bars).*

- Ye, Z., Lyu, J. & Tao, R. (2026). *Allocating Human Oversight in AI-Enabled Analytics.* [arXiv:2604.12497](https://arxiv.org/abs/2604.12497). Labels allocated across segments by each one's rectification difficulty (a Neyman square-root rule), with tuned PPI: the allocation `--target` plans.
- Cowen-Breen, C., Agarwal, A., Bates, S., Cohen, W. W., Eisenstein, J., Globerson, A. & Fisch, A. (2026). *Multiple-Prediction-Powered Inference.* ICLR 2026. [arXiv:2603.27414](https://arxiv.org/abs/2603.27414). A budget split across predictors of different cost and gold labels; its estimator is `estimate --with`'s ([several models](#several-models)).
- Brawand, N., Leclerc, N., Ngo, A., Peterson, M., Vishwanath, S., Alhussein, L. & Wellner, B. (2026). *Active Multiple-Prediction-Powered Inference.* [arXiv:2605.08429](https://arxiv.org/abs/2605.08429). Routing each row to a predictor by difficulty; not built.
- Angelopoulos, A. N., Eisenstein, J., Berant, J., Agarwal, A. & Fisch, A. (2025). *Cost-Optimal Active AI Model Evaluation.* [arXiv:2506.07949](https://arxiv.org/abs/2506.07949). Splitting a budget between a weak and a strong rater.
- Ma, V. L. & Candès, E. J. (2026). *Optimized Labeling Resource Allocation for Prediction-Assisted Inference via OPAL.* [arXiv:2606.03211](https://arxiv.org/abs/2606.03211). Learned labelling policies for active inference; not tested.
- Kang, D., Guibas, J., Bailis, P., Hashimoto, T., Sun, Y. & Zaharia, M. (2021). *Accelerating Approximate Aggregation Queries with Expensive Predicates* (ABae). PVLDB 14(11), 2341–2354. [arXiv:2108.06313](https://arxiv.org/abs/2108.06313). Proxy-stratified sampling for aggregates, GROUP BY included.
- Russo, M., Liu, C., Sudhir, S., Vitagliano, G., Cafarella, M., Kraska, T. & Madden, S. (2026). *Abacus: A Cost-Based Optimizer for Semantic Operator Systems.* PVLDB 19(5), 1060–1073. [arXiv:2505.14661](https://arxiv.org/abs/2505.14661). Model choice per operator in Palimpzest, for cost and quality.
- Hui, C., Lu, W., Gao, Y., Xiong, L., Wang, Y. & Chen, Y. (2026). *LLM-Driven Online Aggregation for Unstructured Text Analytics* (OLLA). DASFAA 2026. [arXiv:2603.08443](https://arxiv.org/abs/2603.08443). Stratified sampling for semantic aggregates.

## Weighted shares

*`estimate --weight`, `--target`, `--draw` ([weighted shares](docs/phase1/weights.md)). Classic papers without an arXiv record were checked against Crossref; Ohlsson (1998) against the journal's PDF.*

- Hansen, M. H. & Hurwitz, W. N. (1943). *On the Theory of Sampling from Finite Populations.* The Annals of Mathematical Statistics 14(4), 333–362. [doi:10.1214/aoms/1177731356](https://doi.org/10.1214/aoms/1177731356). Sampling with probability in proportion to size: what drawing by weight does.
- Ohlsson, E. (1998). *Sequential Poisson Sampling.* Journal of Official Statistics 14(2), 149–162. [PDF](https://www.scb.se/contentassets/ca21efb41fee47d293bbee5bf7be7fb3/sequential-poisson-sampling.pdf) (Statistics Sweden). The design `--draw` uses with `--weight`: rows ranked by a permanent random number over their size, so rounds nest and the sample can be read back from the labels. Below the floor (#31), the betting interval takes the rows in rank order: the row drawn at rank t is row i with probability in proportion to w / (1 − t·w), since a row not yet drawn has its rank uniform between t and 1 / w.
- Shekhar, S., Xu, Z., Lipton, Z. C., Liang, P. J. & Ramdas, A. (2023). *Risk-limiting Financial Audits via Weighted Sampling without Replacement.* UAI 2023. [arXiv:2305.06884](https://arxiv.org/abs/2305.06884). Confidence sequences by betting for a weighted mean under any design that draws without replacement, from importance-weighted test martingales, with side information as a control variate: the betting intervals weighted shares get below their floors (#31), with the model's answers as the control variate and each design's own draw probabilities.
- Chaudhuri, S., Motwani, R. & Narasayya, V. (1999). *On Random Sampling over Joins.* SIGMOD 1999, 263–274. [doi:10.1145/304182.304206](https://doi.org/10.1145/304182.304206). A uniform sample of a join's input is not one of its output: why the rows a query counts, not the table's, set the weights.
- Kim, K. (2026). *When Plans Change Answers: Formalizing Cost-Accuracy Optimization for Semantic Queries.* [arXiv:2610.08089](https://arxiv.org/abs/2610.08089). Contribution-weighted PPI (its §7): gold labels drawn in proportion to each decision's contribution to a query's output, with a prediction-powered estimate, tested in simulation. `--weight` with `--draw` is this design on real tables, and #26 measures it. Checked against arXiv on 2026-12-19.
- Kish, L. (1965). *Survey Sampling.* Wiley. The effective sample size of weighted rows, (Σw)² / Σw²: the floor of 10 labelled rows each way, counted by weight.
- Hidiroglou, M. A. (1986). *The Construction of a Self-Representing Stratum of Large Units in Survey Design.* The American Statistician 40(1), 27–31. [doi:10.1080/00031305.1986.10475350](https://doi.org/10.1080/00031305.1986.10475350). Labelling the largest units outright and sampling the rest at random: tested first, not adopted (it needed more labels than drawing by weight and fell short of 95 % on these weights).
- Kluger, D. M., Lu, K., Zrnic, T., Wang, S. & Bates, S. (2025). *Prediction-Powered Inference with Imputed Covariates and Nonuniform Sampling.* [arXiv:2501.18577](https://arxiv.org/abs/2501.18577). PPI when the labelled sample is weighted, stratified or clustered, with bootstrap intervals.
- Egami, N., Hinck, M., Stewart, B. M. & Wei, H. (2023). *Using Imperfect Surrogates for Downstream Inference: Design-based Supervised Learning for Social Science Applications of Large Language Models.* NeurIPS 2023. [arXiv:2306.04746](https://arxiv.org/abs/2306.04746). LLM labels corrected by expert labels drawn with known, possibly unequal, probabilities.
- Zhu, Y., Jin, T., Mo, C. & Kang, D. (2026). *Accelerating Approximate Analytical Join Queries over Unstructured Data with Statistical Guarantees* (BaS). [arXiv:2603.16153](https://arxiv.org/abs/2603.16153). Joins whose predicate is the model, with blocking, importance sampling and guarantees; in pgdocket the join is on keys and the model labels one side.
- Zeighami, S., Shankar, S. & Parameswaran, A. (2025). *Featurized-Decomposition Join: Low-Cost Semantic Joins with Guarantees.* [arXiv:2512.05399](https://arxiv.org/abs/2512.05399). Semantic joins with precision and recall targets.

## Several models

*`estimate --with`, `--label-cost`, `backfill --sample`, by group `--with --by --queue`, and weighted `--with --weight` ([several models](docs/phase1/models.md)). Multiple-PPI, its active version and cost-optimal evaluation are listed under [Shares by group](#shares-by-group).*

- Peherstorfer, B., Willcox, K. & Gunzburger, M. (2016). *Optimal Model Management for Multifidelity Monte Carlo Estimation.* SIAM Journal on Scientific Computing 38(5), A3163–A3194. [doi:10.1137/15M1046472](https://doi.org/10.1137/15M1046472). The plan: nested sample sizes in closed form from each model's correlation and cost, and the rule for which models are worth keeping.
- Neyman, J. (1938). *Contribution to the Theory of Sampling Human Populations.* Journal of the American Statistical Association 33(201), 101–116. [doi:10.1080/01621459.1938.10503378](https://doi.org/10.1080/01621459.1938.10503378). Double sampling, a cheap measurement on a large sample and a dear one on a sub-sample: the plan's one-model case, and why a model needn't judge every row.
- Geraci, G., Schiavazzi, D. E. & Zanoni, A. (2025). *Enabling Stratified Sampling in High Dimensions via Nonlinear Dimensionality Reduction.* [arXiv:2506.08921](https://arxiv.org/abs/2506.08921). Strata built to reduce the variance of multifidelity Monte Carlo estimates of one overall mean. With `--by` each group has its own target, so each group gets its own plan (#28).
- Ma, V. L. & Candès, E. J. (2026). *Optimized Labeling Resource Allocation for Prediction-Assisted Inference via OPAL.* [arXiv:2606.03211](https://arxiv.org/abs/2606.03211). A labelling policy learned from a model's uncertainty, with intervals for groups such as demographic ones. pgdocket keeps each group's labels drawn at random instead (#28).
- Särndal, C.-E., Swensson, B. & Wretman, J. (1992). *Model Assisted Survey Sampling.* Springer. [doi:10.1007/978-1-4612-4378-6](https://doi.org/10.1007/978-1-4612-4378-6). Two-phase sampling and its regression estimator (ch. 9): with `--weight`, the second version's run of the ranking by weight is the first phase and the labels inside it the second (#29).
- Kluger, D. M. & Bates, S. (2026). *M-estimation under Two-Phase Multiwave Sampling with Applications to Prediction-Powered Inference.* [arXiv:2602.16933](https://arxiv.org/abs/2602.16933). Two-phase sampling with cheap predictions in the first phase and labels in waves, each wave's probabilities chosen from the data. pgdocket's phases are drawn in proportion to the query's weights instead (#29).

## Review planning

*`plan` ([review planning](docs/phase1/review-planning.md)).*

- Candès, E. J., Ilyas, A. & Zrnic, T. (2025). *Probably Approximately Correct Labels.* [arXiv:2506.10908](https://arxiv.org/abs/2506.10908).

## Recall targets

*`calibrate --recall-target` ([recall](docs/phase1/recall.md)).*

- Kang, D., Gan, E., Bailis, P., Hashimoto, T. & Zaharia, M. (2020). *Approximate Selection with Guarantees using Proxies* (SUPG). PVLDB 13(11), 1990–2003. [arXiv:2004.00827](https://arxiv.org/abs/2004.00827). Its importance sampling by the proxy's score is the weighted counterpart of #53's labels drawn within the top band, which need no weights ([rare thresholds](docs/phase1/rare-thresholds.md)).
- Zeighami, S., Shankar, S. & Parameswaran, A. (2026). *Cut Costs, Not Accuracy: LLM-Powered Data Processing with Guarantees* (BARGAIN). SIGMOD 2026. [arXiv:2509.02896](https://arxiv.org/abs/2509.02896) · [code](https://github.com/ucbepic/BARGAIN).

## Comparing versions

*`compare` ([versions](docs/phase1/versions.md)).*

- Dixon, W. J. & Mood, A. M. (1946). *The Statistical Sign Test.* Journal of the American Statistical Association 41, 557–566. [doi:10.1080/01621459.1946.10501898](https://doi.org/10.1080/01621459.1946.10501898). The exact test on disagreements; also the drift model check.
- Efron, B. (1979). *Bootstrap Methods: Another Look at the Jackknife.* The Annals of Statistics 7(1), 1–26. [doi:10.1214/aos/1176344552](https://doi.org/10.1214/aos/1176344552). Paired bootstrap intervals in `compare` and `check`.

## Drift checks

*`drift` ([drift](docs/phase1/drift.md)).*

- Rabanser, S., Günnemann, S. & Lipton, Z. C. (2019). *Failing Loudly: An Empirical Study of Methods for Detecting Dataset Shift.* NeurIPS 2019. [arXiv:1810.11953](https://arxiv.org/abs/1810.11953). Two-sample tests on a model's own outputs.
- Smirnov, N. (1948). *Table for Estimating the Goodness of Fit of Empirical Distributions.* The Annals of Mathematical Statistics 19(2), 279–281. [doi:10.1214/aoms/1177730256](https://doi.org/10.1214/aoms/1177730256). The two-sample Kolmogorov–Smirnov test on scores.
- Li, Y. (2026). *Who Drifted: the System or the Judge? Anytime-Valid Attribution in LLM Evaluation Pipelines.* [arXiv:2606.15474](https://arxiv.org/abs/2606.15474). Re-asking human-labelled rows, the model check; since #35 the panel rotates, so that every check adds fresh comparisons.
- Richter, L., He, X., Minervini, P. & Kusner, M. J. (2025). *An Auditing Test To Detect Behavioral Shift in Language Models.* ICLR 2025. [arXiv:2410.19406](https://arxiv.org/abs/2410.19406).
- Chauvin, T., Le Merrer, E., Taïani, F. & Tredan, G. (2026). *Log Probability Tracking of LLM APIs.* ICLR 2026. [arXiv:2512.03816](https://arxiv.org/abs/2512.03816).
- Dima, A., Foulds, J., Pan, S. & Feldman, P. (2025). *You've Changed: Detecting Modification of Black-Box Large Language Models.* [arXiv:2504.12335](https://arxiv.org/abs/2504.12335).
- Podkopaev, A. & Ramdas, A. (2022). *Tracking the risk of a deployed model and detecting harmful distribution shifts.* ICLR 2022. [arXiv:2110.06177](https://arxiv.org/abs/2110.06177). Also the basis of audits.
- Zhang, G., Cai, Y., Yu, G. & Simeone, O. (2026). *Prediction-Powered Risk Monitoring of Deployed Models for Detecting Harmful Distribution Shifts.* ICML 2026. [arXiv:2602.02229](https://arxiv.org/abs/2602.02229). Examined for audits with fewer labels (#41): on Jev's decisions the scores of the accepted rows bound the saving at 1.00–1.14×, so not built.
- Kuang, Q. & Xia, Y. (2026). *Anytime-Valid Distribution Shift Detection via Predictive Rank Martingales.* [arXiv:2609.00536](https://arxiv.org/abs/2609.00536).
- Khan, B. & Syed, T. Q. (2025). *Technical note on Sequential Test-Time Adaptation via Martingale-Driven Fisher Prompting.* [arXiv:2510.03839](https://arxiv.org/abs/2510.03839). Anytime-valid shift detection with an exponential martingale and Ville's inequality.
- Wasserman, L., Ramdas, A. & Balakrishnan, S. (2020). *Universal Inference.* Proceedings of the National Academy of Sciences 117(29). [arXiv:1912.11436](https://arxiv.org/abs/1912.11436), [doi:10.1073/pnas.1922664117](https://doi.org/10.1073/pnas.1922664117). A likelihood ratio against the null's maximum likelihood is an e-value: the evidence the rows check keeps over every row since the series began (#33), one per answer and per score decile, against a change that began in any window.
- Krichevsky, R. & Trofimov, V. (1981). *The performance of universal encoding.* IEEE Transactions on Information Theory 27(2), 199–207. [doi:10.1109/tit.1981.1056331](https://doi.org/10.1109/tit.1981.1056331). The mixture over a share (Jeffreys' prior) used for the share before and after a change (#33).
- Shin, J., Ramdas, A. & Rinaldo, A. (2022). *E-detectors: a nonparametric framework for sequential change detection.* [arXiv:2203.03532](https://arxiv.org/abs/2203.03532). Change detection from e-processes that control the average time to a false alarm. Not adopted: the rows check keeps its guarantee on any false alarm over the whole series (#33).
- Vovk, V. (2021). *Testing Randomness Online.* Statistical Science 36(4), 595–611. [doi:10.1214/20-sts817](https://doi.org/10.1214/20-sts817). Conformal test martingales, tried for the model check (#35) and set aside: a mostly deterministic model's asks of each anchor nearly all tie, so the conformal p-values are randomised and the bets mostly pay noise. They caught almost none of the changes the rotating panel's evidence caught by the twelfth check.
- Vovk, V., Petej, I., Nouretdinov, I., Ahlberg, E., Carlsson, L. & Gammerman, A. (2021). *Retrain or not retrain: Conformal test martingales for change-point detection.* [arXiv:2102.10439](https://arxiv.org/abs/2102.10439). Conformal test martingales for detecting a change point, the use #35 tried them for.
- Shekhar, S. & Ramdas, A. (2021). *Nonparametric Two-Sample Testing by Betting.* [arXiv:2112.09162](https://arxiv.org/abs/2112.09162). Tried for the rows check's evidence (#33): betting against a confidence band for the reference's share was valid and close to universal inference, but behind it in every comparison (93 % against 97 % for a 15-point shift over 52 weekly checks), and its bets depend on the order rows arrive in.

## Audits

*`audit` ([audit](docs/phase1/audit.md)).*

- Ville, J. (1939). *Étude critique de la notion de collectif.* Gauthier-Villars, Paris. Ville's inequality, which makes the audit valid however often it is read.
- Waudby-Smith, I. & Ramdas, A. (2024). *Estimating means of bounded random variables by betting.* Journal of the Royal Statistical Society Series B. [arXiv:2010.09686](https://arxiv.org/abs/2010.09686). The aGRAPA bets. Also the betting intervals rare answers get below the floor (#30): the hedged capital process for sampling without replacement (§5), with predictable plug-in bets for confidence sequences.
- Ramdas, A., Grünwald, P., Vovk, V. & Shafer, G. (2023). *Game-theoretic statistics and safe anytime-valid inference.* Statistical Science. [arXiv:2210.01948](https://arxiv.org/abs/2210.01948).
- Berzak, Y., Huang, Y., Barbu, A., Korhonen, A. & Katz, B. (2016). *Anchoring and Agreement in Syntactic Annotations.* EMNLP 2016. [paper](https://people.csail.mit.edu/berzak/papers/D16-1239.pdf). Why audit files leave the AI's answer out.
- Schroeder, H., Roy, D. & Kabbara, J. (2025). *Just Put a Human in the Loop? Investigating LLM-Assisted Annotation for Subjective Tasks.* [arXiv:2507.15821](https://arxiv.org/abs/2507.15821). The same, for LLM suggestions.

## Rows that steer the model

*`check --steer`, `--untrusted`, `calibrate --harden` ([steering](docs/phase1/steering.md), [ADR 0005](docs/adr/0005-row-text-is-untrusted.md)).*

- Frichette, N. & Al-Kassar, F. (2026-10-15). *Jev as a judge: how counterfeit policy steers Jev.* Datadog Security Labs. [article](https://securitylabs.datadoghq.com/articles/jev-as-a-judge-how-counterfeit-policy-steers-jev/). The counterfeit-policy attack.
- Check Point (2026-09-24). *A Decision Model Breaks Like Any Other Language Model: A First Look at Jev.* [blog](https://blog.checkpoint.com/ai-security/jev-is-not-a-language-model-but-it-breaks-like-one-prompt-injection-against-a-typed-decision-model/). Adaptive attackers; distrust instructions did not help.
- HiddenLayer research on Jev, as reported by InfoWorld (2026-10-15). [article](https://www.infoworld.com/article/4236103/typesafes-jev-even-more-susceptible-to-attack-than-llms-says-security-vendor.html).
- Wu, T. & Lim, W. Y. B. (2026). *Decision Hijacking: Prompt Injection Attacks on Jev's Typed Probabilistic Decisions.* [arXiv:2609.28613](https://arxiv.org/abs/2609.28613). Override markers; the decision-margin link.
- Kumar, A., Agarwal, C., Srinivas, S., Li, A. J., Feizi, S. & Lakkaraju, H. (2024). *Certifying LLM Safety against Adversarial Prompting.* COLM 2024. [arXiv:2309.02705](https://arxiv.org/abs/2309.02705). Erase-and-check, the basis of `--harden`; #43 also tried erasing each pair of pieces, in the spirit of its erasing up to *d* tokens, and set it aside. Its rule that a prompt is harmful if any text cut from it is detected as harmful is the model for #44's check of a yes/no row answered "no": the row is flagged if any piece alone is answered "yes".
- Levine, A. & Feizi, S. (2020). *(De)Randomized Smoothing for Certifiable Defense against Patch Attacks.* NeurIPS 2020. [arXiv:2002.10733](https://arxiv.org/abs/2002.10733). Structured ablation: classify each column or block of an image alone and take the vote, which a patch touching few of them can't swing. The idea behind keep-one in `--harden`, over a row's pieces (#43).
- Hines, K., Lopez, G., Hall, M., Zarfati, F., Zunger, Y. & Kiciman, E. (2024). *Defending Against Indirect Prompt Injection Attacks With Spotlighting.* [arXiv:2403.14720](https://arxiv.org/abs/2403.14720). Marking text as data, the idea behind `--untrusted`.
- Nasr, M., Carlini, N., Sitawarin, C., Schulhoff, S. V., Hayes, J., Ilie, M., Pluto, J., Song, S., Chaudhari, H., Shumailov, I., Thakurta, A., Xiao, K. Y., Terzis, A. & Tramèr, F. (2025). *The Attacker Moves Second: Stronger Adaptive Attacks Bypass Defenses against LLM Jailbreaks and Prompt Injections.* [arXiv:2510.09023](https://arxiv.org/abs/2510.09023). Twelve defences that reported near-zero attack success fell to adaptive attacks. The reason #49 measured an author who tries again rather than one more fixed template.
- Yin, Y., Wu, J., Kumar, A., Novotney, S., Liu, D. & Babinsky, E. (2026). *The Judge Can Debias Itself: Awareness and Self-Debiasing for Reliable LLM-as-a-Judge.* [arXiv:2610.24320](https://arxiv.org/abs/2610.24320). Warning an LLM judge about a bias before it judges (bias-aware prompting) was the most effective training-free fix for authority bias, such as fabricated citations: 11.6–23.8 points of accuracy across three models, more than a self-critique pass or an external critic. The basis of #50's sentence telling the model to doubt the author's own conclusions.
- Baxi, P., Xu, J., Jiang, J. Y. & Jasin, S. (2026). *Prompt Injection in Automated Résumé Screening with Large Language Models: Single and Multi-Injection Settings.* Findings of ACL 2026. [arXiv:2606.27287](https://arxiv.org/abs/2606.27287). Injection against classification-style decisions.

## Other backends

*`check --backend URL`, `jevbench backends` ([Laya against Jev](docs/phase1/backends.md)).*

- Convai Innovations (2026). *Laya*, version 0.4.16: a decision model with open weights that serves `/v1/systemone`. [convaiinnovations/laya](https://huggingface.co/convaiinnovations/laya) on Hugging Face (Apache-2.0) · [NandhaKishorM/laya](https://github.com/NandhaKishorM/laya) · [laya on PyPI](https://pypi.org/project/laya/0.4.16/) · [documentation](https://nandhakishorm.github.io/laya/). The second backend measured; the comparison tests its README's statements on zero-shot accuracy and checkpoint routing.
- dos Santos Barbosa, J. A. (2026), listed under [Jev in applied studies](#jev-in-applied-studies), reviews the published specifications of Jev and Laya; the comparison measures both on the same labelled rows.
- Ratner, N., Levine, Y., Belinkov, Y., Ram, O., Magar, I., Abend, O., Karpas, E., Shashua, A., Leyton-Brown, K. & Shoham, Y. (2023). *Parallel Context Windows for Large Language Models.* ACL 2023. [arXiv:2212.10947](https://arxiv.org/abs/2212.10947). The idea behind the order-free option layout Laya describes for checkpoints trained with it; its published checkpoints don't use it, and the comparison measures their order sensitivity.

## Other deciders

*`jevbench decidesql` ([guarantees on 18 other deciders](docs/phase1/deciders.md), #51).*

- Hassanzadeh, O., Vu, L. & Subramanian, D. (2026). *DecideSQL: Probabilistic Semantic Query Processing with Decision Models.* [arXiv:2612.00962](https://arxiv.org/abs/2612.00962) · [decidesql/decide-sql](https://github.com/decidesql/decide-sql) (Apache-2.0), commit `96aaac7`. #51 replays and compares several of its parts:
  - its recorded decisions and references;
  - its stratified label draw and Platt map, reimplemented from its source;
  - the numbers it shows next to answers: expected precision, recall estimate and count intervals. Its §8.3 calls these optimistic.
- Hassanzadeh, O., Vu, L. & Subramanian, D. (2026). *Do Semantic Query Engines Need LLMs? An Experimental Study of Decision Models.* [arXiv:2612.00949](https://arxiv.org/abs/2612.00949). The study behind the recorded decisions: 18 deciders, with 200 calibration labels per predicate.

## Clustered rows

*`jevbench clusters` ([new clusters](docs/phase1/clusters.md), #54).*

- Gan, C., Liang, Y., Zhang, Q. & Ni, S. (2026). *Certified Selective Automation of LLM Agent Evaluation.* [arXiv:2609.34320](https://arxiv.org/abs/2609.34320). Certificates that treat clustered trajectories as independent can fail when tasks are resampled. Its task-level bootstrap, TaskBoot, is #54's arm CB, tested in `calibrate`'s fixed sequence.
- Broska, D. & Howes, M. (2026). *Cluster-Robust Prediction-Powered Inference.* [arXiv:2610.09601](https://arxiv.org/abs/2610.09601). PPI++ with closed-form standard errors for partly labelled clusters: #54's arm CR for counts.
- Korn, E. L. & Graubard, B. I. (1998). *Confidence intervals for proportions with small expected number of positive counts estimated from survey data.* Survey Methodology 24(2), 193–201. Clopper–Pearson on an effective sample size, with a degrees-of-freedom adjustment: #54's arm DE.

## The review queue

*`jevbench reviewqueue` ([review labels](docs/phase1/review-queue.md), #55).*

- Zhang, Z., Hung, Y.-T., Ding, L. & Yeh, C.-K. (2026). *Quantifying and Auditing LLM Evaluation via Positive–Unlabeled Learning.* [arXiv:2606.19057](https://arxiv.org/abs/2606.19057). Audits an LLM judge from human-verified positives and unlabelled outputs. It estimates quality and certifies no threshold.
- Gao, H., Hu, J., Liu, P. & Zhou, W. (2026). *Anytime-Valid Empirical Likelihood Inference from LLM Annotations with Adaptive Human Auditing.* [arXiv:2611.15197](https://arxiv.org/abs/2611.15197). Estimates a mean of human labels from audits chosen adaptively, under a floor on the audit probability. #55 bounds a threshold's precision instead, from strata whose probabilities are known.

## Imperfect labels

*`jevbench imperfect` ([imperfect labels](docs/phase1/imperfect-labels.md), #56).*

- Chew, R. & Williams, M. R. (2026). *Design-Based Supervised Learning with Noisy Human Labels.* [arXiv:2607.15455](https://arxiv.org/abs/2607.15455). Corrects estimates for noisy human labels with an adjudicated subset drawn with known probabilities (PA-DSL). #56 asks the same of thresholds, with a free label on every row and careful labels on a random few.
- Yu, C., Wei, H. & Jing, B. (2026). *Robust Conformalized Selection with Noisy Responses.* [arXiv:2607.22985](https://arxiv.org/abs/2607.22985). Controls the error of a selected set when calibration labels are contaminated, asymptotically. pgdocket's thresholds are exact against the labels they are given; #56 measures what that means against better ones.

## Jev in applied studies

*Phase 0 ([REPORT.md](REPORT.md), [ADR 0003](docs/adr/0003-human-labels-are-the-oracle.md)).*

- Rafe, A. & Das, S. (2026). *Calibrated Decisions at Scale: Converting Police Crash Narratives into Probabilistic Crash Variables with a System One Model (Jev).* [arXiv:2609.24052](https://arxiv.org/abs/2609.24052). Recalibrating on task labels cut calibration error 3.3×.
- Huang, J. et al. (2026). *Can Jev Judge Radiology Reports? Evaluating a System One Model for Clinical Factuality.* [arXiv:2609.27607](https://arxiv.org/abs/2609.27607).
- dos Santos Barbosa, J. A. (2026). *Calibrated Decision Models for Autonomous Penetration-Testing Harnesses: JEV and Laya as System One Decision Layers for LLM-Driven Pentest Agents.* [arXiv:2609.28940](https://arxiv.org/abs/2609.28940).

## Landscape

*Surveyed in Phase 0 ([REPORT.md](REPORT.md)) and in the [research review](docs/research/2026-10-frontier-review.md). Vendor and secondary sources are marked; Phase 0 exists to replace their claims with measurements.*

**Semantic query processing**
- Patel, L. et al. (2025). *Semantic Operators and Their Optimization: Enabling LLM-Based Data Processing with Accuracy Guarantees in LOTUS.* PVLDB 18. [paper](https://www.vldb.org/pvldb/vol18/p4171-patel.pdf) · [lotus-data/lotus](https://github.com/lotus-data/lotus).
- Liskowski, P. et al. (2026). *Cortex AISQL: A Production SQL Engine for Unstructured Data.* SIGMOD Companion '26 (Industry Track). [arXiv:2511.07663](https://arxiv.org/abs/2511.07663).
- Liskowski, P. & Schmaus, K. (2026). *Streaming Model Cascades for Semantic SQL.* [arXiv:2604.00660](https://arxiv.org/abs/2604.00660).
- Kim, K., Catheland, M. & Ailamaki, A. (2026). *Fast LLM-Based Semantic Filtering: From a Unified Framework to an Adaptive Two-Phase Method.* [arXiv:2606.08090](https://arxiv.org/abs/2606.08090).
- Hou, N., Zhao, K., Xie, J. & Yu, J. X. (2026). *Beyond Linear LLM Invocation: An Efficient and Effective Semantic Filter Paradigm.* [arXiv:2603.04799](https://arxiv.org/abs/2603.04799).
- Mang, Q. et al. (2026). *PLOP: Cost-Based Placement of Semantic Operators in Hybrid Query Plans.* [arXiv:2604.09944](https://arxiv.org/abs/2604.09944).
- Zimmerer, A. et al. (2026). *SemCEB: A Cardinality Estimation Benchmark for Semantic Operators.* [arXiv:2606.23081](https://arxiv.org/abs/2606.23081).
- Lin, Y. et al. (2026). *SEMA-SQL: Beyond Traditional Relational Querying with Large Language Models.* [arXiv:2604.23477](https://arxiv.org/abs/2604.23477).
- Ha, J., Park, Y. & Han, W.-S. (2026). *CADENZA: Compiling Natural-Language Intent into Task-Specific Operator DAGs for Semantic Query Processing.* SIGMOD 2027. [arXiv:2606.29151](https://arxiv.org/abs/2606.29151).
- Sanmartino, G., Urban, M., Papotti, P. & Binnig, C. (2026). *The Stretto Execution Engine for Semantic Data Systems.* [arXiv:2602.04430](https://arxiv.org/abs/2602.04430).

**Warehouse AI functions**
- Snowflake [Cortex AI functions](https://docs.snowflake.com/en/release-notes/2025/other/2025-06-02-cortex-aisql-public-preview), [`AI_CLASSIFY`](https://docs.snowflake.com/en/sql-reference/functions/ai_classify) · Databricks [`ai_classify`](https://docs.databricks.com/gcp/sql/language-manual/functions/ai_classify) · Google Cloud, [BigQuery AI functions](https://cloud.google.com/blog/products/data-analytics/sql-reimagined-for-the-ai-era-with-bigquery-ai-functions), [AlloyDB AI operators](https://docs.cloud.google.com/alloydb/docs/ai/evaluate-semantic-queries-ai-operators).

**Postgres ecosystem**
- [pgai](https://github.com/timescale/pgai), [pgai Vectorizer on any Postgres](https://www.tigerdata.com/blog/pgai-vectorizer-now-works-with-any-postgres-database) · [InterfazeAI/postgres-llm](https://github.com/JigsawStack/postgres-llm) · [pgEdge Vectorizer](https://github.com/pgEdge/pgedge-vectorizer) · Supabase [pg_net](https://supabase.com/docs/guides/database/extensions/pg_net) and [http](https://supabase.com/docs/guides/database/extensions/http) · [PostgreSQL 19 release notes (draft)](https://www.postgresql.org/docs/release/19/) · [Snowflake on PostgreSQL 19](https://www.snowflake.com/en/blog/engineering/postgresql-19-release-delay-feature-reverts/).

**Decision models and backends** (secondary and vendor sources)
- [DataCamp: Jev, TypeSafe's System One Model Explained](https://www.datacamp.com/blog/system-one-models-jev) · [TrueFoundry on Jev](https://www.truefoundry.com/blog/typesafe-ai-jev) · [Kuware: Jev, RLCD & Laya](https://kuware.com/blog/typesafe-jev-rlcd-laya-calibrated-decision-models/) · [Medium: Laya vs Jev](https://medium.com/data-science-in-your-pocket/laya-vs-typesafe-jev-ai-8b5dd9ce0176) · [Zeli: "Jev's calibrated probabilities are a myth"](https://zeli.app/story/49816899) (unverified).
- [Firecrawl: OpenAI Decisions API vs Jev](https://www.firecrawl.dev/blog/openai-decisions-api-vs-jev) · [AI Weekly: Decisions API public beta](https://aiweekly.co/alerts/openai-launches-decisions-api-public-beta-on-gpt-6-luna) · [eesel: OpenAI Decisions API](https://www.eesel.ai/blog/openai-decisions-api).
- [OrcaRouter: Laya explained](https://www.orcarouter.ai/blog/laya-decision-model-explained) · [OrcaRouter: Laya vs Decider](https://www.orcarouter.ai/blog/laya-vs-decider) · [ai-tldr: Laya](https://ai-tldr.dev/models/laya/) · [Laya model card mirror](https://huggingface.co/tt-hous/laya-p150) · [bladedevoff/stuntd](https://github.com/bladedevoff/stuntd), a `/v1/systemone`-compatible server.

**Regulation**
- [Gibson Dunn: EU AI Act omnibus agreement](https://www.gibsondunn.com/wp-content/uploads/2026/05/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes.pdf) · [Sidley: provisional agreement to delay AI Act obligations](https://datamatters.sidley.com/?p=8999).
