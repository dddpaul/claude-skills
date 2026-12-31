"""Build the arch-pptx sample: an order platform in the studio preset.

It uses a zone of each tint, a fence, a group, a box of each kind, chips,
data stores, a person and all five edge kinds with the async and two-way
modifiers. Run it as a template for a new diagram::

    uv run python sample_diagram.py out.pptx
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from studio_pptx import Diagram  # noqa: E402


def build() -> Diagram:
    """Place the sample diagram on one slide and return the deck."""
    d = Diagram()
    d.title(40, 40, 600, "Order platform")

    customer = d.person(40, 350, 140, 50, "Customer", sub="web · mobile")
    platform = d.zone(240, 120, 740, 470, "Order platform", kind="internal")
    partners = d.zone(1060, 310, 200, 110, "Partners", kind="external")
    archive = d.zone(1060, 460, 200, 130, "Archive", kind="repo")

    edge_x, edge_y = platform.inner(0, 155)
    gateway = d.box(
        edge_x + 15, edge_y + 35, 180, 60, "API gateway", "auth · limits", kind="gate"
    )
    d.zone(edge_x, edge_y, 210, 130, "Public edge", kind="fence")
    service = d.box(
        *platform.inner(290, 190), 180, 60, "Orders service", code="orders-svc"
    )
    d.box(
        *platform.inner(0, 360), 210, 60, "Secrets", sub="signing keys", kind="secret"
    )
    partner = d.box(*partners.inner(), 170, 60, "Billing partner", sub="SaaS")
    d.store(*archive.inner(), 170, 80, "Cold storage", sub="S3")

    kafka = d.group(*platform.inner(290), 420, 80, "Kafka cluster")
    topic = d.chip(*kafka.inner(), 150, "orders.v1")
    dlq = d.chip(*kafka.inner(240), 150, "orders.dlq", kind="deny")
    orders = d.store(*platform.inner(550, 180), 160, 80, "orders", sub="PostgreSQL")
    replica = d.store(*platform.inner(550, 340), 160, 80, "replica", sub="PostgreSQL")

    d.edge(
        [customer.right(), gateway.left()],
        kind="path",
        label="HTTPS",
        label_at=(190, 357),
    )
    d.edge([gateway.right(), service.left()], kind="gate", label="checked")
    d.edge([service.right(), orders.left()], kind="ok", label="writes")
    d.edge([partner.left(), orders.right()], kind="deny", label="denied")
    d.edge([service.top(), topic.bottom()], is_async=True, label="publishes")
    d.edge([topic.right(), dlq.left()], kind="deny", is_async=True)
    d.edge([orders.bottom(), replica.top()], two_way=True, label="replication")
    return d


def main(argv: list[str]) -> int:
    """Build the sample, print QA issues and save it to ``argv[1]``."""
    out = Path(argv[1]) if len(argv) > 1 else Path("arch-pptx-sample.pptx")
    d = build()
    issues = d.qa()
    for issue in issues:
        print(issue)
    d.save(out)
    print(f"saved {out}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
