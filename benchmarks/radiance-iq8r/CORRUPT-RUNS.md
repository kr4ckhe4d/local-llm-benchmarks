The runs in `run-20261211-0007-sata/`, `run-20261211-0012-nvme/`, `run-fit/` and the logs `run.log`, `speed.log`,
`kld-nodraft.log`, `gen.log`, `repro*.log` (except `repro-fixed.log`) used a copy of the .rad with one corrupt 4 MiB
block (sha256 34b96ad4..., layer 18 experts 36-37 with scales up to 5e29). Their quality numbers are the corruption's,
not the model's. The verified file (sha256 0d1e5635..., as published) is measured in `run-20261211-0516-nvme/`,
`run-fixed.log`, `speed-fixed.log`, `gen-fixed.log` and `repro-fixed.log`. `oracle/` holds the op-oracle logs that
found it (`RADIANCE_OP_ORACLE`, on the R9700 alone).
