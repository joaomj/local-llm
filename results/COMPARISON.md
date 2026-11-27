# Model comparison

Suite v1, council of 2 judges, baseline DeepSeek V4.1 Flash (frozen).

| Model | Run | Rules passed | Score (baseline) | Win rate | Fabrication | Tool choice | Write tok/s | Warm TTFT | After-search TTFT | Peak RSS |
|---|---|---|---|---|---|---|---|---|---|---|
| gemma-4-e4b-ud-q4_k_xl | 20261126-220747 | 6/6 | 4.67 (7.49) | 10% | 0% | 100% | 26.6 | 0.21 s | 3.15 s | 6086 MB |
| lfm3-1.7b-qad-q4_0-think | 20261127-115912 | 6/6 | 5.02 (7.44) | 10% | 10% | 100% | 79.8 | 2.04 s | 7.49 s | 1687 MB |
