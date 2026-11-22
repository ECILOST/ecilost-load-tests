"""Concilia el JTL con PostgreSQL y calcula TPS/TPM de pujas confirmadas."""

import argparse
import csv
import json
import math
from pathlib import Path


def accepted(row):
    return row["responseCode"] == "201" and row["success"] == "true" and bool(row["bidReceipt"])


def p95(values):
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * 0.95) - 1] if ordered else None


def read_run(folder):
    with (folder / "muestras.jtl").open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    if not rows:
        raise ValueError(f"{folder.name}: JMeter no produjo muestras.")
    confirmed = [row["bidReceipt"] for row in rows if accepted(row)]
    persisted = (folder / "recibos-postgresql.txt").read_text(encoding="utf-8-sig").split()
    if sorted(confirmed) != sorted(persisted) or len(confirmed) != len(set(confirmed)):
        raise ValueError(f"{folder.name}: los recibos no coinciden con PostgreSQL.")
    return rows, json.loads((folder / "run.json").read_text(encoding="utf-8-sig"))


def summarize(folder, mode):
    rows, run = read_run(folder)
    threads = len(run["students"])
    start = min(int(row["timeStamp"]) for row in rows)
    end = max(int(row["timeStamp"]) + int(row["elapsed"]) for row in rows)
    checks = (folder / "verify.txt").read_text(encoding="utf-8-sig")
    invariants = "Sin fallas; 0 aviso(s)." in checks
    result = {
        "runId": run["runId"],
        "threads": threads,
        "wholeRunConfirmed": sum(accepted(row) for row in rows),
        "invariantsPassed": invariants,
    }
    if mode == "nominal":
        confirmed = [row for row in rows if accepted(row)]
        seconds = (end - start) / 1000
        result.update({
            "windowSeconds": seconds,
            "attemptedBids": sum(row["label"] == "Puja manual" for row in rows),
            "businessConflicts": sum(row["label"] == "Puja manual" and row["responseCode"] == "409" for row in rows),
            "unexpectedSamples": sum(row["success"] != "true" for row in rows),
            "confirmedIterationP95Ms": p95(int(row["elapsed"]) for row in confirmed),
            "tps": len(confirmed) / seconds,
            "tpm": 60 * len(confirmed) / seconds,
        })
        return result

    start = min(int(row["timeStamp"]) for row in rows if int(row["allThreads"]) == threads) + 5000
    if end < start + 90_000:
        raise ValueError(f"{folder.name}: la ventana estable de 90 s está incompleta.")
    blocks = []
    for offset in range(0, 90_000, 30_000):
        lower = start + offset
        samples = [row for row in rows if lower <= int(row["timeStamp"]) < lower + 30_000]
        if not samples:
            raise ValueError(f"{folder.name}: bloque sin muestras.")
        blocks.append({
            "accepted": sum(accepted(row) for row in samples),
            "p95PostMs": p95(int(row["bidMs"]) for row in samples if row["bidMs"]),
            "errorFraction": sum(row["success"] != "true" for row in samples) / len(samples),
            "threads": min(int(row["allThreads"]) for row in samples),
        })
    total = sum(block["accepted"] for block in blocks)
    first, last = blocks[0]["accepted"], blocks[-1]["accepted"]
    result.update({
        "windowSeconds": 90,
        "confirmed": total,
        "tps": total / 90,
        "tpm": total / 1.5,
        "blocks": blocks,
        "passed": bool(invariants and first and last >= 0.85 * first and all(
            block["p95PostMs"] is not None and block["p95PostMs"] < 1000
            and block["errorFraction"] < 0.01 and block["threads"] == threads
            for block in blocks
        )),
    })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["nominal", "capacidad"])
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    folders = [folder for folder in args.results.iterdir() if (folder / "muestras.jtl").is_file()]
    if not folders:
        raise ValueError("No hay corridas JMeter en el directorio indicado.")
    levels = sorted((summarize(folder, args.mode) for folder in folders), key=lambda item: item["threads"])
    best = max((item for item in levels if item.get("passed")), key=lambda item: item["tps"], default=None)
    report = json.dumps({"mode": args.mode, "levels": levels, "best": best}, indent=2)
    (args.results / "resumen.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
