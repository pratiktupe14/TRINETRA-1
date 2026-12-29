# Action-Conditioned World Model Architecture

Estimates `s_{t+h} = s_t + f(s_t, a_t, c, h)` over 15-D normalized operational state + 15-D one-hot controlled action vector (`30-D` input -> `15-D` residual state delta). Separate contracts enforced for `SYNTHETIC_SIMULATED`, `CONTROLLED_FIXTURE`, `PREDICTED`, `HUMAN_REVIEWED`, and `OPERATIONALLY_VERIFIED`.
