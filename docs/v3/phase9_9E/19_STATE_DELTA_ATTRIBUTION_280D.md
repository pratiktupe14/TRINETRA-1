# Explainable 280-D State-Delta Attribution

- **Causality claimed:** `False`
- **MITRE mapping status:** `SPECULATIVE_STATISTICAL_ONLY_NOT_CONFIRMED_ATTACK`
- **Summary:** Largest projected state shift in bwd_pkt_len_min_last (delta=-0.772, 1.47% share); statistical forecast only, not root-cause proof.

## Group Contributions (150 + 48 + 66 + 6 + 10 = 280)
| Group | Dims | Mean |Delta| | Share % |
| --- | --- | --- | --- |
| CONTINUOUS_TRAFFIC | 150 | 0.19131 | 54.67 |
| TCP_FLAGS | 48 | 0.10589 | 9.68 |
| SHAPE_DISTRIBUTION | 66 | 0.22283 | 28.02 |
| ENDPOINT_DERIVED | 6 | 0.32218 | 3.68 |
| MACRO_INDICATORS | 10 | 0.20749 | 3.95 |

## Top-10 Projected Feature Deltas
| Index | Feature | Current | Forecast | Delta | Share % |
| --- | --- | --- | --- | --- | --- |
| 219 | bwd_pkt_len_min_last | 2.125 | 1.3526 | -0.7724 | 1.47 |
| 227 | flow_iat_min_last | 1.9829 | 1.393 | -0.5899 | 1.12 |
| 21 | bwd_pkt_len_max_std | -1.4795 | -0.9055 | 0.574 | 1.09 |
| 179 | fwd_urg_flags_max | 0.0 | 0.5716 | 0.5716 | 1.09 |
| 96 | pkt_len_max_std | -1.5481 | -1.0025 | 0.5456 | 1.04 |
| 106 | pkt_len_std_std | -1.8304 | -1.2968 | 0.5336 | 1.02 |
| 260 | pkt_len_skew_mean | 0.0 | 0.5319 | 0.5319 | 1.01 |
| 64 | flow_packets_per_s_trend | -0.152 | 0.3738 | 0.5258 | 1.0 |
| 224 | bwd_pkt_len_var_mean | -0.8307 | -0.306 | 0.5247 | 1.0 |
| 269 | endpoint_udp_ratio | 0.0 | -0.5157 | -0.5157 | 0.98 |
