import io
import json
import tarfile
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from scripts.audits.run_rca_04_5_readiness import fse_inventory,metric_clock,utc_seconds

def parquet_at(start):
    t=pd.date_range(start,periods=121,freq="s",tz="UTC")
    f=io.BytesIO()
    pq.write_table(pa.table({"time":pa.array(t,type=pa.timestamp("ns",tz="UTC")),
        "service_name":["a"]*121,"value":[5.]*121}),f)
    return f.getvalue()

def test_clock_and_inventory(tmp_path):
    p=tmp_path/"test.tar.gz"
    root="artifact/reproduction/data/rcabench-platform-v2/data/rcabench/case/"
    files={"normal_metrics.parquet":parquet_at("2026-01-01 00:00:00"),
           "abnormal_metrics.parquet":parquet_at("2026-01-01 00:02:01"),
           "injection.json":json.dumps({"start_time":"2026-01-01T00:02:01Z","ground_truth":{"service":["a"]},"task_id":"1"}).encode(),
           "conclusion.parquet":b"must not parse"}
    with tarfile.open(p,"w:gz") as t:
        for name,data in files.items():
            m=tarfile.TarInfo(root+name);m.size=len(data);t.addfile(m,io.BytesIO(data))
    v=fse_inventory(p)
    assert v["incident_folders"]==v["paired_metrics"]==v["single_service_count"]==v["clock_support_count"]==1
    assert v["root_in_both_count"]==1
    assert v["incidents"][0]["normal_to_abnormal_gap_sec"]==pytest.approx(1.)
    assert v["eligibility"].startswith("HOLD")

def test_clock_contract():
    d=metric_clock(parquet_at("2026-01-01"))
    assert d["time_max"]-d["time_min"]==pytest.approx(120)
    assert d["median_step_sec"]==pytest.approx(1)
    with pytest.raises(ValueError): utc_seconds("2026-01-01")
