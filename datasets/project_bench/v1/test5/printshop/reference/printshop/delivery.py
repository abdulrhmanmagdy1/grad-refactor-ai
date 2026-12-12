"""Packing and delivery slips for finished orders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from printshop.catalog import SHEET_AREA_M2, JobSpec, paper
from printshop.orders import Order

BOX_MAX_KG = Decimal("12")
COURIER_MAX_BOXES = 6
HANDLE_FLAT = ("gloss-lam", "perfect")


@dataclass(frozen=True)
class DeliverySlip:
    """What goes in the plastic wallet on the first box."""

    slip_no: str
    order_id: str
    boxes: int
    per_box: int
    last_box: int
    weight_kg: Decimal
    method: str
    text: str


def copy_weight_kg(spec: JobSpec) -> Decimal:
    """Weight of one finished copy, from the paper weight and the trimmed sheet size."""
    stock = paper(spec.paper_code)
    leaf_area = SHEET_AREA_M2[stock.size] / spec.up
    return Decimal(stock.gsm) * leaf_area * spec.leaves / 1000


def copies_per_box(copy_weight: Decimal) -> int:
    """Copies that fit in one box without going over the box weight limit (at least one)."""
    return max(1, int(BOX_MAX_KG / copy_weight))


def boxes_needed(copies: int, per_box: int) -> int:
    """Boxes needed to pack ``copies`` copies; a part-filled box still takes a box."""
    return max(1, -(-copies // per_box))


def build_slip(
    order: Order, slip_no: str, address: str, shipped_on: date, instructions: str = ""
) -> DeliverySlip:
    """Make the delivery slip for a finished order.

    The address is taken as typed, with lines separated by commas or line breaks;
    the last line is the postcode. Jobs of more than ``COURIER_MAX_BOXES`` boxes
    go out on a pallet, smaller ones by courier.
    """
    if order.status not in ("ready", "delivered"):
        raise ValueError(f"order {order.order_id} is not ready to ship")
    raw_lines = address.replace(",", "\n").splitlines()
    address_lines = [line.strip() for line in raw_lines if line.strip()]
    if len(address_lines) < 2:
        raise ValueError("an address needs at least a street and a postcode")
    address_lines[-1] = address_lines[-1].upper()
    spec = order.spec
    weight_each = copy_weight_kg(spec)
    per_box = copies_per_box(weight_each)
    boxes = boxes_needed(spec.copies, per_box)
    last_box = spec.copies - per_box * (boxes - 1)
    weight = (weight_each * spec.copies).quantize(Decimal("0.1"))
    method = "pallet" if boxes > COURIER_MAX_BOXES else "courier"
    notes = []
    if instructions.strip():
        notes.append(instructions.strip())
    if any(code in HANDLE_FLAT for code in spec.finishing):
        notes.append("Keep flat and dry")
    if method == "pallet":
        notes.append("Tail-lift required")
    lines = [
        f"DELIVERY NOTE {slip_no}",
        f"Order: {order.order_id}    Shipped: {shipped_on.isoformat()}",
        "",
        order.customer,
        *address_lines,
        "",
        f"Contents: {spec.copies} copies on {paper(spec.paper_code).name}",
        f"Packed: {boxes} box(es), {per_box} per box, {last_box} in the last box",
        f"Weight: {weight} kg    Method: {method}",
    ]
    if notes:
        lines.append("")
        lines.extend(f"Note: {note}" for note in notes)
    lines.append("")
    lines.append("Received in good condition: ______________________")
    return DeliverySlip(
        slip_no=slip_no,
        order_id=order.order_id,
        boxes=boxes,
        per_box=per_box,
        last_box=last_box,
        weight_kg=weight,
        method=method,
        text="\n".join(lines),
    )
