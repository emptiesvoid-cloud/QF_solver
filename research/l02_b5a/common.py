"""SI and plain data access only. No public solve path."""
from pathlib import Path
import csv
import json
import sys
import hashlib
import numpy as np
from threadpoolctl import threadpool_info

root, out = map(Path, sys.argv[1:3])
b5 = root/"B5"
campaign = root/"archive/campaign"
P = .45359237 * 9.80665
inch = .0254
J = inch*14*np.pi/3
L = J + inch*46*5*np.pi/6
B = .508
G = np.array([0.,0.,1.])
E = 3300*P/inch**2
t = .0508
nu = .35
PL = P*L
blocks = ["membrane","bending","shear","drilling"]
ids = ["T1","T2","T3","T4","R","Z"]
limits = [(0,3),(3,6),(6,8),(8,9)]
axis = ["t","G","n"]
assert not sys.flags.optimize
assert all(x['num_threads']==1 for x in threadpool_info())

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def rows(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def save(name, value):
    (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False,
                           default=lambda x:x.tolist())+"\n",encoding="utf-8",newline="\n")

def csvout(name, data):
    with (out/name).open("w",encoding="utf-8",newline="") as f:
        w = csv.DictWriter(f, fieldnames=data[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(data)

def level(q):
    return f"B5-N{q}"

def arrays(q):
    return dict(np.load(campaign/level(q)/"primary.npz"))

def peak(v):
    return np.max(np.abs(v))

def station(q):
    return np.r_[np.linspace(0,J,4*q+1),np.linspace(J,L,32*q+1)[1:]]

def angle(s):
    return np.where(s<=J,s/(14*inch),np.pi/3-(s-J)/(46*inch))

def axes(s):
    a=angle(s)
    tang=np.stack([np.cos(a),np.sin(a),np.zeros_like(a)],-1)
    gs=np.broadcast_to(G,tang.shape)
    return np.stack([tang,gs,np.cross(tang,gs)],-2)

def profile(s):
    a,b=J/4,(L-J)/32
    def hat(x,y,z):
        return np.interp(s,[x,y,z],[0,1,0],left=0,right=0)
    return np.array([s/L,hat(J-a,J,J+b),hat(J+4*b,J+12*b,J+20*b),hat(0,2*a,J)])
