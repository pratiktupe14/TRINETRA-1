# Known Limitations

1. Synthetic dataset transitions follow bounded stochastic rules (not production incidents).
2. Controlled fixtures execute in isolated temporary directories, not guest VMs or physical hosts.
3. GPU remained `BLOCKED_RESOURCE` (`C: < 15 GB`, `RAM < 4 GB`); neural models trained compactly on CPU.
4. Phase 9.9E.1 calibration target (`ECE <= 0.10`) not robustly achieved on held-out `Wed_2ndHalf` (`0.2692`).
5. Unseen scenario (`F16`, `F19`) generalization gap remains for action-conditioned dynamics.
6. Deployment strictly `RESEARCH_ONLY`.
