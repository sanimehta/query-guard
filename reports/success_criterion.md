Success criterion (written before looking at results)

The model counts as a success if the 95% bootstrap interval for the paired AUROC difference
(LightGBM Tier B minus the best baseline) excludes zero. The same test is reported for Tier A.
Bootstrap resamples whole databases. Hyperparameters are fixed in advance; no tuning on held-out data.
