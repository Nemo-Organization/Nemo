from tests.money_support import actor_in, error_of, ledger_count, open_sandbox, stored_assessment


def baseline(engine, assessment):
    facts = stored_assessment(engine, assessment["id"]).facts
    return facts["sample_count"], facts["median_vnd"], facts["threshold_vnd"]


def test_seeded_profiles_and_thresholds(browser, pg_engine):
    linh = open_sandbox(browser())
    binh = actor_in(browser(), linh, "Binh")
    an = actor_in(browser(), linh, "An")
    cafe = actor_in(browser(), linh, "Corner Cafe (synthetic)")
    for customer, amount, decision, expected in [
        (linh, 2_500_000, "WARN", (5, 300_000, 2_000_000)),
        (binh, 2_500_000, "ALLOW", (7, 1_000_000, 3_000_000)),
        (binh, 2_999_999, "ALLOW", (7, 1_000_000, 3_000_000)),
        (binh, 3_000_000, "WARN", (7, 1_000_000, 3_000_000)),
        (an, 2_500_000, "ALLOW", (2, 200_000, None)),
        (cafe, 2_500_000, "ALLOW", (0, None, None)),
    ]:
        result = customer.assess(customer.draft("NEW_RECIPIENT", amount)["id"])
        assert result.status_code == 200, result.text
        assessment = result.json()
        assert assessment["decision"] == decision
        assert baseline(pg_engine, assessment) == expected


def test_real_payment_changes_same_draft_from_warn_to_allow(browser, pg_engine):
    binh = actor_in(browser(), open_sandbox(browser()), "Binh")
    draft = binh.draft("NEW_RECIPIENT", 3_200_000)
    before = binh.assess(draft["id"]).json()
    assert (before["decision"], baseline(pg_engine, before)) == ("WARN", (7, 1_000_000, 3_000_000))
    legs = ledger_count(pg_engine, binh.sandbox_id)
    payment = binh.confirm(binh.draft("PARCEL", 1_500_000)["id"])
    assert payment.status_code == 200 and payment.json()["status"] == "SUCCEEDED"
    after = binh.assess(draft["id"]).json()
    assert (after["decision"], baseline(pg_engine, after)) == ("ALLOW", (8, 1_100_000, 3_300_000))
    assert ledger_count(pg_engine, binh.sandbox_id) == legs + 2
    settled = binh.confirm(draft["id"])
    assert settled.status_code == 200 and settled.json()["status"] == "SUCCEEDED"
    assert binh.wallet()["balance_vnd"] == 300_000


def test_stale_allow_is_rechecked_after_another_payment(browser, pg_engine):
    binh = actor_in(browser(), open_sandbox(browser()), "Binh")
    payment = binh.confirm(binh.draft("PARCEL", 1_500_000)["id"])
    assert payment.status_code == 200 and payment.json()["status"] == "SUCCEEDED"
    draft = binh.draft("NEW_RECIPIENT", 3_200_000)
    allow = binh.assess(draft["id"]).json()
    assert (allow["decision"], baseline(pg_engine, allow)) == ("ALLOW", (8, 1_100_000, 3_300_000))
    payment = binh.confirm(binh.draft("PARCEL", 20_000)["id"])
    assert payment.status_code == 200 and payment.json()["status"] == "SUCCEEDED"
    legs = ledger_count(pg_engine, binh.sandbox_id)
    result = binh.confirm(draft["id"], allow["id"])
    assert result.status_code == 409
    error = error_of(result)
    assert error["code"] == "ACKNOWLEDGEMENT_REQUIRED"
    fresh = error["assessment"]
    assert (fresh["decision"], baseline(pg_engine, fresh)) == ("WARN", (9, 1_000_000, 3_000_000))
    assert binh.get(draft["id"])["status"] == "DRAFT"
    assert binh.wallet()["balance_vnd"] == 3_480_000
    assert ledger_count(pg_engine, binh.sandbox_id) == legs
