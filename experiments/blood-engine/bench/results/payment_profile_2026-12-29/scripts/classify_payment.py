"""classify_payment.py SAMPLE_DIR[,SAMPLE_DIR...] ENGINE_DIR: classify_ids2.py of ../../ids_profile_2026-12-29/ with
payment found in the functions of this source too. Its scripts look for a frame named `pay`; here `payable`, which
`castable` calls, stands beside `pay` and not inside it. ENGINE_DIR is engine-1b/ as it was built. Last, it
prints the share of the samples that stood anywhere inside payment, its copies, allocations and sorts included."""
import pathlib, runpy, statistics, sys
IDS = pathlib.Path(__file__).resolve().parents[2] / "ids_profile_2026-12-29" / "scripts"
sys.path[:0] = [str(IDS), str(IDS.parents[1] / "stage1_profile_2026-12-29" / "scripts")]
import classify2
PAYMENT = {"pay", "payable", "ManaEngine.pay", "ManaEngine.payable", "pay_symbols", "take", "sources"}
before = classify2.cause
def cause(fr):
    """A frame of payment is named `pay`, so that classify2.py's own test, where it stands in its order, finds it: a sample
    inside a library function that copies or allocates stays under that cause, as in the other profiles."""
    return before([("pay", *frame[1:]) if frame[0] in PAYMENT else frame for frame in fr])
classify2.cause = cause
sys.argv[0] = str(IDS / "classify_ids2.py")
classified = runpy.run_path(sys.argv[0], run_name="__main__")
print("\nINSIDE PAYMENT, whatever the cause: median over runs of the share of a run's samples (least to most)")
for deck in ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"):
    shares = []
    for path in classify2.files(deck):
        if samples := classify2.load(path):
            shares.append(sum(n for n, fr in samples if any(f[0] in PAYMENT for f in fr)) / sum(n for n, _ in samples))
    print(f"  {deck:32}{statistics.median(shares):6.1%} ({min(shares):5.1%} to {max(shares):5.1%})")
