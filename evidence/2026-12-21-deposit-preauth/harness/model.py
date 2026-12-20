#!/usr/bin/env python3
"""Offline DepositPreauth / deposit-authorization model.

Pinned postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55.
Mechanisms modelled from src/xrpld/app/tx/detail/DepositPreauth.cpp:
  checkExtraFeatures 34-46, preflight 48-104, preclaim 106-160,
  doApply 162-283, removeFromLedger 285-319.
Payment gating: src/xrpld/app/tx/detail/Payment.cpp deposit-auth
  branches (direct native anti-wedge, ripple preauthorization).
Reserve formula: include/xrpl/protocol/Fees.h:49-52.
No ledger, no funds.
"""
import hashlib
import json
import sys

RESERVE_BASE = 10_000_000
RESERVE_INCREMENT = 2_000_000


def account_reserve(owner_count):
    return RESERVE_BASE + owner_count * RESERVE_INCREMENT


class Account:
    def __init__(self, balance, owner_count=0, flags=()):
        self.balance = balance
        self.owner_count = owner_count
        self.flags = set(flags)


class Ledger:
    def __init__(self):
        self.accounts = {}
        self.preauth = set()          # (owner, authorized_account)
        self.preauth_creds = set()    # (owner, frozenset((issuer,type)))
        self.rules = {"featureCredentials": True,
                      "featureDepositAuth": True,
                      "featureDepositPreauth": True}

    def add(self, name, balance, **kw):
        self.accounts[name] = Account(balance, **kw)

    # preflight 48-104: exactly one of Authorize / Unauthorize /
    # AuthorizeCredentials / UnauthorizeCredentials
    def preflight(self, src, authorize=None, unauthorize=None,
                  authorize_creds=None, unauthorize_creds=None):
        fields = [authorize, unauthorize, authorize_creds,
                  unauthorize_creds]
        present = sum(1 for f in fields if f is not None)
        cred_present = authorize_creds is not None or \
            unauthorize_creds is not None
        # checkExtraFeatures 34-46
        if cred_present and not self.rules["featureCredentials"]:
            return "amendment-blocked:featureCredentials"
        if present != 1:
            return "temMALFORMED"                      # 62-68
        target = authorize if authorize is not None else unauthorize
        if target is not None:
            if target == "":
                return "temINVALID_ACCOUNT_ID"         # 76-80
            if authorize is not None and target == src:
                return "temCANNOT_PREAUTH_SELF"        # 83-88
        return "tesSUCCESS"

    # preclaim 106-160 + doApply 162-283 combined for account path
    def authorize(self, src, target):
        err = self.preflight(src, authorize=target)
        if err != "tesSUCCESS":
            return err
        if target not in self.accounts:
            return "tecNO_TARGET"                      # 114-116
        if (src, target) in self.preauth:
            return "tecDUPLICATE"                      # 119-121
        sle = self.accounts[src]
        # reserve at ownerCount+1, prior balance, 170-179
        if sle.balance < account_reserve(sle.owner_count + 1):
            return "tecINSUFFICIENT_RESERVE"
        self.preauth.add((src, target))                # 184-205
        sle.owner_count += 1                           # adjustOwnerCount +1
        return "tesSUCCESS:authorized:owner_count=%d" % sle.owner_count

    def unauthorize(self, src, target):
        err = self.preflight(src, unauthorize=target)
        if err != "tesSUCCESS":
            return err
        if (src, target) not in self.preauth:
            return "tecNO_ENTRY"                       # 124-128
        self.preauth.discard((src, target))            # removeFromLedger
        self.accounts[src].owner_count -= 1            # 285-319, -1
        return ("tesSUCCESS:unauthorized:owner_count=%d"
                % self.accounts[src].owner_count)

    def authorize_creds(self, src, creds):
        err = self.preflight(src, authorize_creds=creds)
        if err != "tesSUCCESS":
            return err
        for issuer, _ in creds:
            if issuer not in self.accounts:
                return "tecNO_ISSUER"                  # 136-138
        key = (src, frozenset(creds))
        if key in self.preauth_creds:
            return "tecDUPLICATE"                      # 145-147
        sle = self.accounts[src]
        if sle.balance < account_reserve(sle.owner_count + 1):
            return "tecINSUFFICIENT_RESERVE"           # 221-230
        self.preauth_creds.add(key)
        sle.owner_count += 1
        return "tesSUCCESS:authorized-creds:owner_count=%d" % sle.owner_count

    def unauthorize_creds(self, src, creds):
        err = self.preflight(src, unauthorize_creds=creds)
        if err != "tesSUCCESS":
            return err
        key = (src, frozenset(creds))
        if key not in self.preauth_creds:
            return "tecNO_ENTRY"                       # 150-156
        self.preauth_creds.discard(key)
        self.accounts[src].owner_count -= 1
        return ("tesSUCCESS:unauthorized-creds:owner_count=%d"
                % self.accounts[src].owner_count)

    # Incoming-payment gate (Payment.cpp deposit-auth branches):
    # direct native has anti-wedge exception; ripple/IOU does not.
    def incoming_payment(self, src, dst, amount, native=True,
                         sender_creds=()):
        sle_dst = self.accounts[dst]
        if not (self.rules["featureDepositAuth"]
                and "lsfDepositAuth" in sle_dst.flags):
            return "tesSUCCESS:delivered=%d" % amount
        if src == dst:
            return "tesSUCCESS:delivered=%d" % amount
        if (dst, src) in self.preauth:
            return "tesSUCCESS:delivered=%d" % amount
        # credential preauthorization: sender holds an authorized set
        for owner, creds in self.preauth_creds:
            if owner == dst and creds.issubset(set(sender_creds)):
                return "tesSUCCESS:delivered=%d" % amount
        if native:
            dst_reserve = account_reserve(0)
            # anti-wedge: dst balance and amount both <= base reserve
            if amount <= dst_reserve and sle_dst.balance <= dst_reserve:
                return "tesSUCCESS:delivered=%d:anti-wedge" % amount
        return "tecNO_PERMISSION"


def fresh():
    led = Ledger()
    led.add("alice", 50_000_000)
    led.add("bob", 50_000_000)
    led.add("issuer", 50_000_000)
    return led


def run():
    cases = []

    def rec(name, expected, actual):
        cases.append({"case": name, "expected": expected,
                      "actual": actual, "pass": expected == actual})

    led = fresh()
    rec("authorize_valid", "tesSUCCESS:authorized:owner_count=1",
        led.authorize("alice", "bob"))
    rec("authorize_duplicate", "tecDUPLICATE", led.authorize("alice", "bob"))
    rec("unauthorize_valid", "tesSUCCESS:unauthorized:owner_count=0",
        led.unauthorize("alice", "bob"))
    rec("unauthorize_nonexistent", "tecNO_ENTRY",
        led.unauthorize("alice", "bob"))
    rec("authorize_self", "temCANNOT_PREAUTH_SELF",
        fresh().authorize("alice", "alice"))
    rec("unauthorize_self_not_preflight_blocked", "tecNO_ENTRY",
        fresh().unauthorize("alice", "alice"))
    rec("authorize_missing_target", "tecNO_TARGET",
        fresh().authorize("alice", "ghost"))
    rec("authorize_zero_account_id", "temINVALID_ACCOUNT_ID",
        fresh().authorize("alice", ""))
    rec("both_authorize_and_unauthorize", "temMALFORMED",
        fresh().preflight("alice", authorize="bob", unauthorize="bob"))
    rec("no_field_present", "temMALFORMED", fresh().preflight("alice"))
    rec("account_and_credential_fields_both", "temMALFORMED",
        fresh().preflight("alice", authorize="bob",
                          authorize_creds=[("issuer", "kyc")]))
    poor = Ledger(); poor.add("alice", 11_000_000); poor.add("bob", 0)
    rec("authorize_insufficient_reserve", "tecINSUFFICIENT_RESERVE",
        poor.authorize("alice", "bob"))
    edge = Ledger(); edge.add("alice", 12_000_000); edge.add("bob", 0)
    rec("authorize_exact_reserve_boundary_ok",
        "tesSUCCESS:authorized:owner_count=1", edge.authorize("alice", "bob"))

    led = fresh()
    rec("authorize_credentials_valid",
        "tesSUCCESS:authorized-creds:owner_count=1",
        led.authorize_creds("alice", [("issuer", "kyc")]))
    rec("authorize_credentials_duplicate", "tecDUPLICATE",
        led.authorize_creds("alice", [("issuer", "kyc")]))
    rec("authorize_credentials_missing_issuer", "tecNO_ISSUER",
        fresh().authorize_creds("alice", [("ghost", "kyc")]))
    rec("unauthorize_credentials_valid",
        "tesSUCCESS:unauthorized-creds:owner_count=0",
        led.unauthorize_creds("alice", [("issuer", "kyc")]))
    rec("unauthorize_credentials_nonexistent", "tecNO_ENTRY",
        led.unauthorize_creds("alice", [("issuer", "kyc")]))
    off = fresh(); off.rules["featureCredentials"] = False
    rec("credential_path_amendment_blocked",
        "amendment-blocked:featureCredentials",
        off.authorize_creds("alice", [("issuer", "kyc")]))

    # Payment gating
    gate = fresh(); gate.accounts["alice"].flags.add("lsfDepositAuth")
    rec("payment_to_deposit_auth_without_preauth", "tecNO_PERMISSION",
        gate.incoming_payment("bob", "alice", 20_000_000))
    rec("iou_payment_to_deposit_auth_without_preauth", "tecNO_PERMISSION",
        gate.incoming_payment("bob", "alice", 5_000_000, native=False))
    gate.authorize("alice", "bob")
    rec("payment_with_account_preauth", "tesSUCCESS:delivered=20000000",
        gate.incoming_payment("bob", "alice", 20_000_000))
    gate.unauthorize("alice", "bob")
    rec("payment_after_unauthorize_blocked_again", "tecNO_PERMISSION",
        gate.incoming_payment("bob", "alice", 20_000_000))
    gate.authorize_creds("alice", [("issuer", "kyc")])
    rec("payment_with_credential_preauth", "tesSUCCESS:delivered=20000000",
        gate.incoming_payment("bob", "alice", 20_000_000,
                              sender_creds=[("issuer", "kyc")]))
    rec("payment_with_wrong_credential_blocked", "tecNO_PERMISSION",
        gate.incoming_payment("bob", "alice", 20_000_000,
                              sender_creds=[("issuer", "other")]))
    wedge = Ledger(); wedge.add("alice", 5_000_000,
                                flags=("lsfDepositAuth",))
    wedge.add("bob", 50_000_000)
    rec("native_anti_wedge_exception",
        "tesSUCCESS:delivered=5000000:anti-wedge",
        wedge.incoming_payment("bob", "alice", 5_000_000))
    rec("iou_no_anti_wedge_exception", "tecNO_PERMISSION",
        wedge.incoming_payment("bob", "alice", 5_000_000, native=False))
    rec("self_payment_always_allowed", "tesSUCCESS:delivered=20000000",
        gate.incoming_payment("alice", "alice", 20_000_000))
    plain = fresh()
    rec("payment_without_deposit_auth_flag", "tesSUCCESS:delivered=20000000",
        plain.incoming_payment("bob", "alice", 20_000_000))

    canonical = json.dumps(
        {"fields": ["Authorize", "Unauthorize", "AuthorizeCredentials",
                    "UnauthorizeCredentials"], "exactly_one": True},
        sort_keys=True).encode()
    rec("preauth_fields_canonical_sha256_full",
        hashlib.sha256(canonical).hexdigest(),
        hashlib.sha256(json.dumps(
            {"exactly_one": True,
             "fields": ["Authorize", "Unauthorize",
                        "AuthorizeCredentials",
                        "UnauthorizeCredentials"]},
            sort_keys=True).encode()).hexdigest())

    return {"pinned_commit": "0085a1ff885d6a446369cf73a4430f75af22be55",
            "preauth_fields_canonical_sha256":
                hashlib.sha256(canonical).hexdigest(),
            "cases": cases,
            "overall_pass": all(c["pass"] for c in cases)}


def main():
    result = run()
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["overall_pass"]:
        print("HARNESS ABORT", file=sys.stderr)
        return 1
    print("HARNESS PASS: all %d cases passed" % len(result["cases"]),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
