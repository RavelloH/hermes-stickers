"""Standalone cross-process stress test; uses a temporary database."""
import argparse,json,subprocess,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import manage
from importlib import import_module
Usage=import_module(manage.load_package()+".usage").Usage

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--worker");p.add_argument("--rounds",type=int,default=50)
 a=p.parse_args()
 if a.worker:
  u=Usage(a.worker,"stress")
  for i in range(a.rounds):
   u.record_search([{"id":"demo","directive":"MEDIA:/tmp/demo.png"}])
   u.record_emitted(["/tmp/demo.png"],"session",f"turn-{i}")
  return
 with tempfile.TemporaryDirectory() as tmp:
  db=str(Path(tmp)/"state.sqlite3")
  start=time.perf_counter()
  jobs=[subprocess.Popen([sys.executable,__file__,"--worker",db,"--rounds",str(a.rounds)]) for _ in range(4)]
  try:
   codes=[j.wait(timeout=30) for j in jobs]
  finally:
   for j in jobs:
    if j.poll() is None:j.kill();j.wait()
  report=Usage(db,"stress").report()
  print(json.dumps({"processes":4,"exit_codes":codes,"report":report,"seconds":round(time.perf_counter()-start,3)}))
  assert codes==[0]*4
  assert report["searches"]==report["matched"]==4*a.rounds
  assert report["items"]==[{"id":"demo","exposed":4*a.rounds,"emitted":a.rounds}]
if __name__=="__main__":main()
