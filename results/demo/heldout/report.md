# Held-out auto rate

Each check's 500 labelled rows, split at random into halves 1,000 times. The cut is fitted on one half with `precision_threshold` (α = 0.05), as `check` and `calibrate` fit it, and measured on the other. No model calls.

## demo/check: Which Kubernetes SIG (special interest group) should handle this issue?

| target | all 500: share · precision | held out: share, median [10th–90th] | held out: precision, median [10th–90th] | pooled precision | splits certified | splits below target | in-sample optimism | claim stands |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| 90.0 % | 90.2 % · 92.5 % | 77.6 % [71.2 %, 89.6 %] | 94.3 % [91.3 %, 97.3 %] | 94.0 % | 100.0 % | 4.4 % | +0.3 pts | yes |
