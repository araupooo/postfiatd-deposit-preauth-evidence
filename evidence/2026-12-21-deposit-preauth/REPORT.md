# Postfiatd deposit-preauthorization and deposit-auth evidence pack

Date: 2026-12-21. Pinned postfiatd commit
`0085a1ff885d6a446369cf73a4430f75af22be55`.
Labels: **verified** (pinned source text + runnable model case),
**documented-only** (pinned text read, no model case),
**modelled** (stand-in mechanism, not the wire/ledger implementation),
**unproven** (not established by this pack).

Citations are `src/xrpld/app/tx/detail/DepositPreauth.cpp` at the
pinned commit unless another path is given.
`scripts/verify-upstream-pin.sh` re-fetches that commit and greps
cited lines.

## Protocol map

| Area | Source | Rule | Label |
|---|---|---|---|
| credential amendment gate | DepositPreauth.cpp:34-46 | credential fields without `featureCredentials` -> amendment-blocked | verified |
| exactly one field | DepositPreauth.cpp:48-68 | exactly one of Authorize / Unauthorize / AuthorizeCredentials / UnauthorizeCredentials, else `temMALFORMED` | verified |
| zero account id | DepositPreauth.cpp:73-80 | zeroed authorize/unauthorize target -> `temINVALID_ACCOUNT_ID` | verified |
| self preauthorization | DepositPreauth.cpp:83-88 | Authorize == account -> `temCANNOT_PREAUTH_SELF` (unauthorize-self is not preflight-blocked; it fails later as no entry) | verified |
| authorize target exists | DepositPreauth.cpp:110-116 | target account missing -> `tecNO_TARGET` | verified |
| duplicate authorization | DepositPreauth.cpp:118-121, 145-147 | existing preauth entry (account or credential set) -> `tecDUPLICATE` | verified |
| unauthorize missing | DepositPreauth.cpp:124-128, 150-156 | no such entry -> `tecNO_ENTRY` | verified |
| credential issuer exists | DepositPreauth.cpp:132-138 | credential issuer account missing -> `tecNO_ISSUER` | verified |
| reserve on authorize | DepositPreauth.cpp:170-179, 221-230; Fees.h:49-52 | prior balance < reserve(ownerCount+1) -> `tecINSUFFICIENT_RESERVE`; each preauth entry costs 1 owner count | verified (amounts modelled) |
| owner-count release | DepositPreauth.cpp:285-319 | removal decrements owner count by 1 and erases the entry | verified |
| payment gate, account preauth | Payment.cpp deposit-auth branches | deposit-auth destination accepts native/issued payments only from preauthorized senders (or self) | verified |
| payment gate, credential preauth | DepositPreauth.cpp:213-283; Payment.cpp | sender holding an authorized credential set passes the gate | verified (credential validity modelled) |
| native anti-wedge exception | Payment.cpp direct-native branch | destination balance and amount both <= base reserve passes without preauthorization; issued-currency payments have no such exception | verified |

## Findings

- **F1 (verified): self-preauthorization is asymmetric.** Authorizing
  yourself fails preflight `temCANNOT_PREAUTH_SELF` (83-88), but
  unauthorizing yourself is not preflight-blocked — it reaches
  preclaim and fails `tecNO_ENTRY` because the entry can never have
  been created. Cases: `authorize_self`,
  `unauthorize_self_not_preflight_blocked`.
- **F2 (verified): exactly-one-field is the whole shape validation.**
  Any combination other than exactly one of the four fields is
  `temMALFORMED` before any ledger access (62-68), including mixing
  account and credential forms. Cases:
  `both_authorize_and_unauthorize`, `no_field_present`,
  `account_and_credential_fields_both`.
- **F3 (verified): every preauth entry costs reserve, account or
  credential.** Both authorize paths check reserve(ownerCount+1)
  against prior balance and increment owner count (170-179,
  221-230); removal releases exactly one (285-319). An allowlist of
  N senders therefore locks N reserve increments. Cases:
  `authorize_valid`, `authorize_insufficient_reserve`,
  `unauthorize_valid`.
- **F4 (verified): unauthorize takes effect immediately for the
  payment gate.** After removal, the same sender's payment to the
  deposit-auth account fails again; there is no grace period in the
  modelled gate. Cases: `payment_with_account_preauth`,
  `payment_after_unauthorize_blocked_again`.
- **F5 (verified): the anti-wedge exception is native-only.** A
  deposit-auth account spent down to <= base reserve can receive a
  small native payment without preauthorization, but the same amount
  as issued currency is blocked. Cases: `native_anti_wedge_exception`,
  `iou_no_anti_wedge_exception`.

## Negative cases covered by the harness

Authorize self, duplicate authorization (account and credential),
unauthorize nonexistent (account and credential), missing target,
zero account id, malformed field combinations, insufficient reserve,
missing credential issuer, credential path amendment-blocked, payment
to deposit-auth account without preauthorization (native and issued),
wrong credential, payment after unauthorize. Full expected/actual
list in `logs/harness.json`.

## What this does not prove

- Live ledger execution: no node was run, no transaction submitted, no
  funds moved. **Unproven.**
- Credential validity/expiry semantics: sender credential possession
  is modelled as a set; issuance, expiry, and revocation are not
  reproduced. **Modelled.**
- Exact reserve amounts: modelled drops; only the formula
  (Fees.h:49-52) and +1/-1 owner-count deltas are pinned. **Modelled.**
- `verifyDepositPreauth` internals in CredentialHelpers/View and
  escrow/paychan/account-delete deposit-auth branches: read,
  gate modelled at Payment level only. **Documented-only.**
- Amendment activation state on any live network. **Unproven.**

## Reproduction

```sh
python3 harness/model.py            # JSON on stdout, PASS line on stderr
bash scripts/verify-upstream-pin.sh # fetch postfiatd at the pinned commit,
                                    # print git rev-parse HEAD, grep cited lines
sha256sum -c MANIFEST.sha256        # from this evidence directory
```

The upstream pin check fetches
`https://github.com/postfiatorg/postfiatd.git` at depth 1 for commit
`0085a1ff885d6a446369cf73a4430f75af22be55`, checks out `FETCH_HEAD`,
prints `git rev-parse HEAD`, asserts it equals the pin, and greps the
cited error-code lines. CI runs it as the step
"Verify upstream postfiatd pin (fetch + rev-parse HEAD)".
CI (`.github/workflows/ci.yml`) also runs the harness, verifies the
manifest, checks one-byte tamper detection, and repeats both from a
clean clone at the exact commit. `.github/workflows/tamper-abort.yml`
is the separate expected-failure run.
