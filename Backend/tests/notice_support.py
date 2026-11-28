from tests.money_support import writes
from tests.report_support import OPS_REPORTS, review, submit


def notice_case(customer, ops, *, resolve=True):
    report = submit(customer)
    assert report.status_code == 201, report.text
    report_id = report.json()["id"]
    trace = ops.client.get(f"{OPS_REPORTS}/{report_id}/trace").json()
    batch_id = trace["references"][0]["batch_id"]
    if resolve:
        assert review(ops, report_id).status_code == 200
    return report_id, batch_id


def preview(ops, report_id, batch_id):
    return ops.client.get(
        f"{OPS_REPORTS}/{report_id}/notice-preview", params={"batch_id": batch_id}
    )


def publish(ops, report_id, batch_id, **copy):
    return ops.client.post(
        f"{OPS_REPORTS}/{report_id}/notices",
        json={
            "batch_id": batch_id,
            "title": "Synthetic safety precaution",
            "body": "Verify refund requests through official support. Do not share secrets.",
            **copy,
        },
        headers=writes(ops.csrf),
    )
