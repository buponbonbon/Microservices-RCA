"""Download the exact derived inventory, never Zenodo raw members."""
import sys, json, hashlib, subprocess
from pathlib import Path

def fetch(folder):
    folder.mkdir(exist_ok=True)
    for name,r in json.loads(Path('docs/research/MM09_RECEIPTS.json').read_text()).items():
        file=folder/(name+'.zip')
        if not file.exists():
            with file.open('xb') as f:
                subprocess.run(['gh','api','repos/buponbonbon/Microservices-RCA/actions/artifacts/%d/zip'%r['artifact']],
                               stdout=f,check=True)
        assert hashlib.sha256(file.read_bytes()).hexdigest()==r['sha256']
if __name__=='__main__':fetch(Path(sys.argv[1]))
