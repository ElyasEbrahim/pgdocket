# Guarantees with imperfect labels (#56)

The 130 pairs of question and model whose rows carry both of DecideSQL's references. 500 draws per pair and set, 200 rows at random; the careful labels are the strict text reference, the free ones the data's own. 90 % precision at α = 0.05. No model calls. 5.0 minutes.

## The rule

| arm | selection: misses (pairs significantly above 5 %) | confirmation | passes | rows accepted |
| --- | --- | --- | --- | ---: |
| P | 0.12 % (0) | 0.11 % (0) | yes | 12.46 % |
| F | 15.81 % (34) | 15.67 % (34) | no | 17.75 % |
| PP200 | 0.19 % (0) | 0.16 % (0) | yes | 11.68 % |
| PP100 | 0.08 % (0) | 0.09 % (0) | yes | 7.51 % |

**F's guarantee against the careful labels:** does not hold.
**Decision:** examined, not built: PP200 accepts 0.94 times what P does.

## Both sets

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.11 % | 0.37 % | 20.4 % | 12.46 % | 12.0 % |
| F | 15.74 % | 0.03 % | 25.2 % | 17.75 % | 8.2 % |
| PP200 | 0.17 % | – | 19.5 % | 11.68 % | – |
| PP100 | 0.08 % | – | 10.6 % | 7.51 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 97.4 % | 6.90 % |
| free labels as careful | 64.1 % | 6.90 % |
| careful labels, the free labels as answers | 96.7 % | 7.01 % |

Any threshold could accept 20.24 % of rows; the two references agree on 95.0 % of rows.

## vehicles: crash

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| F | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| PP200 | 0.00 % | – | 0.0 % | 0.00 % | – |
| PP100 | 0.00 % | – | 0.0 % | 0.00 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 98.8 % | 7.54 % |
| free labels as careful | 98.7 % | 7.48 % |
| careful labels, the free labels as answers | 99.1 % | 7.81 % |

Any threshold could accept 2.92 % of rows; the two references agree on 98.7 % of rows.

## vehicles: fire

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| F | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| PP200 | 0.00 % | – | 0.0 % | 0.00 % | – |
| PP100 | 0.00 % | – | 0.0 % | 0.00 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 99.9 % | 5.34 % |
| free labels as careful | 99.7 % | 5.91 % |
| careful labels, the free labels as answers | 100.0 % | 5.40 % |

Any threshold could accept 1.15 % of rows; the two references agree on 99.6 % of rows.

## vehicles: injury

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| F | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| PP200 | 0.00 % | – | 0.0 % | 0.00 % | – |
| PP100 | 0.00 % | – | 0.0 % | 0.00 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 99.9 % | 6.37 % |
| free labels as careful | 99.2 % | 6.88 % |
| careful labels, the free labels as answers | 99.9 % | 6.50 % |

Any threshold could accept 1.30 % of rows; the two references agree on 98.9 % of rows.

## vehicles: medical

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| F | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| PP200 | 0.00 % | – | 0.0 % | 0.00 % | – |
| PP100 | 0.00 % | – | 0.0 % | 0.00 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 99.9 % | 4.70 % |
| free labels as careful | 99.0 % | 6.04 % |
| careful labels, the free labels as answers | 100.0 % | 4.62 % |

Any threshold could accept 1.02 % of rows; the two references agree on 99.0 % of rows.

## vehicles: police

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| F | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| PP200 | 0.00 % | – | 0.0 % | 0.00 % | – |
| PP100 | 0.00 % | – | 0.0 % | 0.00 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 100.0 % | 6.09 % |
| free labels as careful | 97.2 % | 7.22 % |
| careful labels, the free labels as answers | 100.0 % | 5.86 % |

Any threshold could accept 2.07 % of rows; the two references agree on 98.0 % of rows.

## vehicles: towed

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.00 % | 0.08 % | 0.0 % | 0.00 % | 3.7 % |
| F | 0.00 % | 0.00 % | 0.0 % | 0.00 % | 0.0 % |
| PP200 | 0.00 % | – | 0.0 % | 0.00 % | – |
| PP100 | 0.00 % | – | 0.0 % | 0.00 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 96.8 % | 7.50 % |
| free labels as careful | 37.7 % | 6.29 % |
| careful labels, the free labels as answers | 93.7 % | 6.91 % |

Any threshold could accept 9.08 % of rows; the two references agree on 93.2 % of rows.

## movies: positive

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.54 % | 1.68 % | 57.5 % | 23.48 % | 42.4 % |
| F | 84.31 % | 0.00 % | 89.5 % | 53.54 % | 27.4 % |
| PP200 | 0.62 % | – | 51.7 % | 20.33 % | – |
| PP100 | 0.26 % | – | 0.7 % | 0.35 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 94.9 % | 8.86 % |
| free labels as careful | 0.0 % | 8.75 % |
| careful labels, the free labels as answers | 94.6 % | 9.80 % |

Any threshold could accept 45.78 % of rows; the two references agree on 84.1 % of rows.

## products: negative

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.00 % | 0.65 % | 0.0 % | 0.00 % | 19.0 % |
| F | 0.00 % | 0.21 % | 0.0 % | 0.00 % | 15.1 % |
| PP200 | 0.00 % | – | 0.0 % | 0.00 % | – |
| PP100 | 0.00 % | – | 0.0 % | 0.00 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 95.3 % | 6.22 % |
| free labels as careful | 94.0 % | 6.20 % |
| careful labels, the free labels as answers | 94.5 % | 5.99 % |

Any threshold could accept 9.50 % of rows; the two references agree on 96.1 % of rows.

## products: positive

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.30 % | 0.32 % | 95.4 % | 70.45 % | 23.8 % |
| F | 31.08 % | 0.00 % | 98.1 % | 79.06 % | 18.4 % |
| PP200 | 0.68 % | – | 94.3 % | 67.76 % | – |
| PP100 | 0.37 % | – | 80.0 % | 57.04 % | – |

| count | coverage of the careful count | width (share of rows) |
| --- | ---: | ---: |
| careful labels, the model's answers | 95.4 % | 6.94 % |
| free labels as careful | 6.4 % | 6.81 % |
| careful labels, the free labels as answers | 93.5 % | 7.17 % |

Any threshold could accept 80.94 % of rows; the two references agree on 93.0 % of rows.

## The other direction (the data's labels careful, the text reference free), selection

| arm | precision misses | recall misses | draws certified | rows accepted | rows dismissed |
| --- | ---: | ---: | ---: | ---: | ---: |
| P | 0.12 % | 0.32 % | 25.2 % | 17.76 % | 8.2 % |
| F | 0.00 % | 15.12 % | 20.6 % | 12.52 % | 12.0 % |
| PP200 | 0.10 % | – | 24.5 % | 16.92 % | – |
| PP100 | 0.15 % | – | 16.3 % | 11.73 % | – |

Any threshold could accept 21.78 % of rows; the two references agree on 95.0 % of rows.
