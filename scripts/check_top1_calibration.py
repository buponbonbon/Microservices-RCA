"""Validate a calibrated artifact before real replay/runner integration."""
import argparse
import json
from pathlib import Path
from src.policies.top1_calibration import Top1Calibrator

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--context",required=True,type=Path)
    p.add_argument("--artifact",required=True,type=Path)
    args=p.parse_args(argv)
    try:
        context=json.loads(args.context.read_text(encoding="utf-8"))
        model=Top1Calibrator.load(args.artifact,context)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        p.error(f"Calibrated mode refused: {exc}")
    print(json.dumps({"status":"artifact_validated","target":"top1_correct","context_sha256":model.context_sha256,"model_sha256":model.artifact_sha256,"scientific_gate":"HOLD"}))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
