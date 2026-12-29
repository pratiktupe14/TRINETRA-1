# Recovery Status Distribution

- Synthetic: `{"RecoveryStatus.INCONCLUSIVE": 347, "RecoveryStatus.NOT_RECOVERED": 7262, "RecoveryStatus.PARTIALLY_RECOVERED": 1118, "RecoveryStatus.RECOVERY_FAILED": 27, "RecoveryStatus.ROLLED_BACK": 114, "RecoveryStatus.SIMULATED_RECOVERY": 1132}`
- Fixture: `{"RecoveryStatus.INCONCLUSIVE": 210, "RecoveryStatus.NOT_RECOVERED": 780, "RecoveryStatus.PARTIALLY_RECOVERED": 300, "RecoveryStatus.RECOVERED_VERIFIED_FIXTURE": 300, "RecoveryStatus.ROLLED_BACK": 60, "RecoveryStatus.SIMULATED_RECOVERY": 180, "RecoveryStatus.VERIFICATION_FAILED": 30}`

Failed, partial, inconclusive, and rollback outcomes are strictly retained (never filtered out).
