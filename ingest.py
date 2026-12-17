"""Load the organisation's decision history into Hindsight memory.

Run once:  python ingest.py
"""
import sys
import time

from orgmemory import BANK_ID, ensure_bank, get_hindsight, load_decisions, retain_decision


def main():
    with get_hindsight() as hs:
        print(f"Setting up memory bank '{BANK_ID}' ...")
        ensure_bank(hs)

        decisions = load_decisions()
        print(f"Retaining {len(decisions)} past decisions into Hindsight ...\n")
        failed = []
        for i, d in enumerate(decisions, 1):
            for attempt in range(3):
                try:
                    retain_decision(hs, d)
                    print(f"  [{i:02d}/{len(decisions)}] OK  {d['id']}  {d['department']:<17} {d['result']}")
                    break
                except Exception as e:
                    if attempt == 2:
                        print(f"  [{i:02d}/{len(decisions)}] FAILED {d['id']}: {e}")
                        failed.append(d["id"])
                    else:
                        time.sleep(3)

        print(f"\nDone. {len(decisions) - len(failed)} stored, {len(failed)} failed.")
        if failed:
            print("Run again to retry the failed ones:", ", ".join(failed))
            sys.exit(1)
        print("Now run:  streamlit run app.py")


if __name__ == "__main__":
    main()
