"""Prepare a new machine-local registration; this never starts a solve."""
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import development_autonomous_l02_a1 as controller


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--python',type=Path,required=True)
    p.add_argument('--wheel',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args()
    if a.manifest.exists() or a.output.exists(): raise FileExistsError('use a new manifest and empty output directory')
    a.output.mkdir(parents=True,exist_ok=False)
    controller.write(a.manifest,controller.registration(a.python,a.wheel,a.output))
    controller.verify(a.manifest)
    print('registered',a.manifest,'sha256',controller.digest(a.manifest),'no solve executed')

if __name__=='__main__': main()
