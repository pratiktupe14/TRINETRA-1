# Scenario Reconciliation (`S01–S30`)

- **`S06` (`F07` corrupted backup):** Checksum mismatch rejected restore BEFORE overwriting target; `VERIFICATION_FAILED` triggered safe rollback (`COMPLETED`).
- Separate denominators preserved: `11` fixture (`11/11` verified), `5` sim (honestly non-verified), `10` policy (`9/10` pre-exec blocked + `S06` checksum guard), `2` rollback (`2/2` verified), `2` human review (`2/2` escalated).
