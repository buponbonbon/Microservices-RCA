import io
import tarfile
import zipfile
import pytest
from scripts.audits.run_rca_04_4_schema import audit_tt,audit_fse,safe_name

def test_tt_variants_and_clock(tmp_path):
    p=tmp_path/"tt.zip"
    with zipfile.ZipFile(p,"w") as z:
        prefix="RE1-TT/ts-order-service_cpu/1/"
        z.writestr(prefix+"inject_time.txt","120\n")
        body="time,ts-order-service_cpu\n"+"".join(f"{i},0\n" for i in range(241))
        z.writestr(prefix+"data.csv",body)
        z.writestr(prefix+"simple_data.csv",body)
    a=audit_tt(p)
    assert a["inventory_cases"]==a["audited_cases"]==a["both_variants"]==a["same_clock_hash"]==1
    assert a["variants"]["data.csv"]["root_in_candidates"]==1
    assert a["variants"]["data.csv"]["pre120_and_post120"]==1
    assert a["variants"]["data.csv"]["strict_order"]==1

def test_fse_schema_only(tmp_path):
    p=tmp_path/"fse.tar.gz"
    with tarfile.open(p,"w:gz") as z:
        for name,data in (("artifact/benchmark/metrics.csv",b"time,service,a_cpu\n1,secret,99\n"),
                          ("artifact/results/metrics.csv",b"time,service\n2,prediction\n"),
                          ("artifact/LICENSE",b"test")):
            info=tarfile.TarInfo(name); info.size=len(data); z.addfile(info,io.BytesIO(data))
    a=audit_fse(p)
    assert len(a["sampled_schema_headers"])==1
    assert a["sampled_schema_headers"][0]["time_field"]
    assert a["sampled_schema_headers"][0]["service_field"]
    assert "secret" not in str(a)
    assert not a["timed_prepost_and_oracle_verified"]

@pytest.mark.parametrize("name",["/abs","a/../b","a\\b"])
def test_unsafe(name):
    with pytest.raises(ValueError): safe_name(name)
