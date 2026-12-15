"""Build the B1 wheel inventory before any readback or model preparation."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "l02_b1"))
from evidence import save, verify_product

if __name__ == "__main__":
    data = Path(sys.argv[1])
    verified = verify_product(data, full=True)
    save(data / "inventory.json", verified)
    print(verified["product_members"], "installed product members")
