"""Paper stock on the shelves and the sheets set aside for jobs."""

from __future__ import annotations

from printshop.catalog import JobSpec

OVERS_PERCENT = 3
MIN_OVERS = 10


class StockError(Exception):
    """Raised when there is not enough paper for a job."""


def sheets_for(spec: JobSpec) -> int:
    """Press sheets a job takes from the shelf, overs included."""
    per_copy = (spec.pages + 1) // 2 if spec.duplex else spec.pages
    net = -(-spec.copies * per_copy // spec.up)
    overs = max(MIN_OVERS, -(-net * OVERS_PERCENT // 100))
    return net + overs


class PaperStock:
    """Sheets on hand per paper code, and the sheets reserved for each job."""

    def __init__(self, on_hand: dict[str, int] | None = None) -> None:
        self.on_hand: dict[str, int] = dict(on_hand or {})
        self.reserved: dict[str, tuple[str, int]] = {}

    def receive(self, paper_code: str, sheets: int) -> None:
        """Book in a paper delivery."""
        if sheets <= 0:
            raise ValueError("a delivery must contain sheets")
        self.on_hand[paper_code] = self.on_hand.get(paper_code, 0) + sheets

    def available(self, paper_code: str) -> int:
        """Sheets on hand that are not reserved for a job."""
        held = sum(n for code, n in self.reserved.values() if code == paper_code)
        return self.on_hand.get(paper_code, 0) - held

    def reserve(self, job_id: str, spec: JobSpec) -> int:
        """Set aside the sheets for a job and return how many were reserved."""
        if job_id in self.reserved:
            raise StockError(f"job {job_id} already has paper reserved")
        needed = sheets_for(spec)
        if self.available(spec.paper_code) < needed:
            raise StockError(f"not enough {spec.paper_code} for job {job_id}")
        self.reserved[job_id] = (spec.paper_code, needed)
        return needed

    def release(self, job_id: str) -> None:
        """Give back the sheets of a cancelled job."""
        self.reserved.pop(job_id, None)

    def consume(self, job_id: str) -> None:
        """Take a printed job's reserved sheets off the shelf."""
        code, sheets = self.reserved.pop(job_id)
        self.on_hand[code] -= sheets

    def reorder_list(self, minimum: dict[str, int]) -> list[tuple[str, int]]:
        """Paper codes whose free stock is below ``minimum``, with the shortfall."""
        short = []
        for code in sorted(minimum):
            free = self.available(code)
            if free < minimum[code]:
                short.append((code, minimum[code] - free))
        return short
