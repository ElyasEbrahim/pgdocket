# Held-out auto rate (#57)

Each check's 500 labelled rows, split at random into halves 1,000 times. The cut is fitted on one half with `precision_threshold` (α = 0.05), as `check` and `calibrate` fit it, and measured on the other. No model calls.

## check-k8s-fresh: Which Kubernetes SIG (special interest group) should handle this issue?

| target | all 500: share · precision | held out: share, median [10th–90th] | held out: precision, median [10th–90th] | pooled precision | splits certified | splits below target | in-sample optimism | claim stands |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| 95.0 % | 90.4 % · 97.9 % | 92.4 % [88.2 %, 97.1 %] | 95.9 % [93.8 %, 96.6 %] | 95.4 % | 6.7 % | 28.4 % | +3.6 pts | yes |
| 90.0 % | 100.0 % · 94.6 % | 98.5 % [93.9 %, 100.0 %] | 94.7 % [93.1 %, 98.4 %] | 95.5 % | 100.0 % | 0.0 % | +0.2 pts | yes |
| 85.0 % | 100.0 % · 94.6 % | 99.2 % [98.5 %, 100.0 %] | 94.7 % [93.1 %, 96.9 %] | 94.9 % | 100.0 % | 0.0 % | -0.4 pts | yes |
| 80.0 % | 100.0 % · 94.6 % | 99.2 % [98.5 %, 100.0 %] | 94.7 % [93.1 %, 96.9 %] | 94.9 % | 100.0 % | 0.0 % | -0.4 pts | yes |
