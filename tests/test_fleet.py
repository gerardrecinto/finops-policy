import pytest

from finops import fleet

OWNED = {"server_id": "o", "workload": "indexer", "vcpu": "64", "nvme_tb": "30", "capex": "14400", "amortize_months": "48", "watts": "650"}
RENTED = {"server_id": "r", "workload": "rpc", "vcpu": "32", "nvme_tb": "7", "rent_month": "420"}


def test_rented_server_costs_its_rent():
    assert fleet.monthly_cost(RENTED)["total"] == 420


def test_owned_server_is_amortized_capex_plus_colo_and_power():
    c = fleet.monthly_cost(OWNED, colo=100, kwh=0.10, pue=1.5)
    assert c["capex"] == 300
    assert c["power"] == pytest.approx(0.65 * 730 * 1.5 * 0.10)
    assert c["total"] == pytest.approx(300 + 100 + c["power"])


def test_row_with_no_price_is_an_error():
    with pytest.raises(ValueError, match="set rent_month"):
        fleet.monthly_cost({"server_id": "x"})


def test_by_workload_reports_cost_per_vcpu_and_tb():
    out = fleet.by_workload([RENTED, dict(RENTED, server_id="r2")])
    assert out["rpc"]["cost"] == 840
    assert out["rpc"]["per_vcpu"] == round(840 / 64, 2)
    assert out["rpc"]["per_tb"] == round(840 / 14, 2)


def test_cheapest_rounds_up_to_whole_servers_and_sorts():
    offers = [
        {"provider": "a", "vcpu": "32", "ram_gb": "256", "nvme_tb": "8", "rent_month": "400"},
        {"provider": "b", "vcpu": "64", "ram_gb": "512", "nvme_tb": "16", "rent_month": "700"},
    ]
    got = fleet.cheapest(offers, vcpu=70, ram_gb=300, nvme_tb=10)
    assert [g["provider"] for g in got] == ["a", "b"]
    assert got[0]["servers"] == 3 and got[0]["total"] == 1200


def test_refresh_ignores_sunk_capex_of_the_old_server():
    old = dict(OWNED, server_id="old", vcpu="16", capex="6000", watts="380")
    new = dict(OWNED, server_id="new")
    r = fleet.refresh(old, new, colo=120, kwh=0.11, pue=1.4)
    old_forward = 120 + 0.38 * 730 * 1.4 * 0.11
    new_forward = 120 + 0.65 * 730 * 1.4 * 0.11
    assert r["replaces"] == 4
    assert r["monthly_saving"] == pytest.approx(4 * old_forward - new_forward, abs=0.01)
    assert r["break_even_months"] == pytest.approx(14400 / (4 * old_forward - new_forward), abs=0.1)


def test_refresh_that_never_pays_back_says_so():
    old = dict(RENTED, server_id="old", vcpu="64", rent_month="100")
    r = fleet.refresh(old, OWNED)
    assert r["monthly_saving"] < 0 and r["break_even_months"] is None
