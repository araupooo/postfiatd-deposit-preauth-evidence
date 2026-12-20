# Index — 2026-12-21 deposit-preauth

Pinned postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`.
Every claim in REPORT.md maps to a pinned citation or a harness case
(`harness/model.py`, output in `logs/harness.json` / `logs/harness.log`).
DepositPreauth.cpp = `src/xrpld/app/tx/detail/DepositPreauth.cpp`;
Payment.cpp = `src/xrpld/app/tx/detail/Payment.cpp`.

| Claim | Source / case | Label |
|---|---|---|
| credential amendment gate | DepositPreauth.cpp:34-46; credential_path_amendment_blocked | verified |
| exactly one field (F2) | DepositPreauth.cpp:48-68; both_authorize_and_unauthorize, no_field_present, account_and_credential_fields_both | verified |
| zero account id | DepositPreauth.cpp:73-80; authorize_zero_account_id | verified |
| self preauth asymmetry (F1) | DepositPreauth.cpp:83-88; authorize_self, unauthorize_self_not_preflight_blocked | verified |
| authorize target exists | DepositPreauth.cpp:110-116; authorize_missing_target | verified |
| duplicate authorization | DepositPreauth.cpp:118-121, 145-147; authorize_duplicate, authorize_credentials_duplicate | verified |
| unauthorize missing | DepositPreauth.cpp:124-128, 150-156; unauthorize_nonexistent, unauthorize_credentials_nonexistent | verified |
| credential issuer exists | DepositPreauth.cpp:132-138; authorize_credentials_missing_issuer | verified |
| reserve + owner count (F3) | DepositPreauth.cpp:170-179, 221-230, 285-319; Fees.h:49-52; authorize_valid, authorize_insufficient_reserve, authorize_exact_reserve_boundary_ok, unauthorize_valid, authorize_credentials_valid, unauthorize_credentials_valid | verified (amounts modelled) |
| payment gate account preauth (F4) | Payment.cpp deposit-auth branches; payment_to_deposit_auth_without_preauth, iou_payment_to_deposit_auth_without_preauth, payment_with_account_preauth, payment_after_unauthorize_blocked_again | verified |
| payment gate credential preauth | DepositPreauth.cpp:213-283; payment_with_credential_preauth, payment_with_wrong_credential_blocked | verified (validity modelled) |
| anti-wedge native-only (F5) | Payment.cpp direct-native branch; native_anti_wedge_exception, iou_no_anti_wedge_exception, self_payment_always_allowed, payment_without_deposit_auth_flag | verified |
| verifyDepositPreauth internals | CredentialHelpers.cpp / View.cpp | documented-only |
| canonical digest | preauth_fields_canonical_sha256_full (full SHA-256 in logs/harness.json) | verified |
| upstream pin fetch + rev-parse | scripts/verify-upstream-pin.sh; CI step 'Verify upstream postfiatd pin (fetch + rev-parse HEAD)'; clean-clone-transcript.txt | verified |
| live execution, amendment state | — | unproven |

Files: REPORT.md, INDEX.md, harness/model.py,
scripts/verify-upstream-pin.sh, logs/harness.json, logs/harness.log,
clean-clone-transcript.txt, MANIFEST.sha256.
CI: ../../.github/workflows/ci.yml and tamper-abort.yml.
