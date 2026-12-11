# Held-out auto rate (#57)

Each check's 500 labelled rows, split at random into halves 1,000 times. The cut is fitted on one half with `precision_threshold` (α = 0.05), as `check` and `calibrate` fit it, and measured on the other. No model calls.

## check-k8s-sig: Which Kubernetes SIG (special interest group) should handle this issue?

| target | all 500: share · precision | held out: share, median [10th–90th] | held out: precision, median [10th–90th] | pooled precision | splits certified | splits below target | in-sample optimism | claim stands |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| 95.0 % | 55.8 % · 98.9 % | 56.0 % [53.2 %, 64.8 %] | 98.6 % [95.2 %, 99.3 %] | 98.2 % | 87.4 % | 6.3 % | +0.6 pts | yes |
| 90.0 % | 90.0 % · 92.4 % | 79.4 % [71.6 %, 89.6 %] | 94.2 % [90.9 %, 97.2 %] | 93.8 % | 100.0 % | 3.2 % | +0.4 pts | yes |
| 85.0 % | 100.0 % · 88.8 % | 95.6 % [91.2 %, 100.0 %] | 89.7 % [86.8 %, 93.7 %] | 89.8 % | 100.0 % | 0.2 % | +0.2 pts | yes |
| 80.0 % | 100.0 % · 88.8 % | 99.6 % [99.2 %, 100.0 %] | 88.8 % [86.8 %, 90.7 %] | 88.8 % | 100.0 % | 0.0 % | +0.0 pts | yes |

## check-k8s-feature: the issue asks for a new feature or enhancement, rather than reporting a problem

| target | all 500: share · precision | held out: share, median [10th–90th] | held out: precision, median [10th–90th] | pooled precision | splits certified | splits below target | in-sample optimism | claim stands |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| 95.0 % | none certified | – | – | – | 0.0 % | – | – | – |
| 90.0 % | none certified | – | – | – | 0.0 % | – | – | – |
| 85.0 % | 15.2 % · 93.4 % | 14.4 % [11.0 %, 19.6 %] · catches 64.7 % of yeses | 90.0 % [81.6 %, 93.5 %] | 88.0 % | 21.7 % | 18.4 % | +7.5 pts | yes |
| 80.0 % | 20.0 % · 88.0 % | 17.2 % [13.0 %, 20.8 %] · catches 72.9 % of yeses | 90.2 % [83.0 %, 96.7 %] | 88.9 % | 74.5 % | 4.2 % | +2.9 pts | yes |

## check-cfpb-product: Which financial product is this consumer complaint about?

| target | all 500: share · precision | held out: share, median [10th–90th] | held out: precision, median [10th–90th] | pooled precision | splits certified | splits below target | in-sample optimism | claim stands |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| 95.0 % | none certified | – | – | – | 0.0 % | – | – | – |
| 90.0 % | none certified | 51.6 % [48.8 %, 54.3 %] | 88.4 % [87.5 %, 88.9 %] | 88.2 % | 4.3 % | 100.0 % | +7.1 pts | no |
| 85.0 % | 70.2 % · 88.9 % | 54.0 % [48.8 %, 73.2 %] | 90.5 % [85.9 %, 92.6 %] | 89.1 % | 75.5 % | 5.7 % | +1.6 pts | yes |
| 80.0 % | 85.6 % · 83.6 % | 79.2 % [72.0 %, 88.4 %] | 85.8 % [80.9 %, 90.3 %] | 85.3 % | 99.9 % | 4.3 % | +0.2 pts | yes |
