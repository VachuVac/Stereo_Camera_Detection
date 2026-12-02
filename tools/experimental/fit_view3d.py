"""EXPERIMENTALNI: 3D pohled na fit - STL model jako predloha a na nem body zmerene kamerou.

Nacte results/fit_<i>_points.npz (vystup fit_stl.py), body prevede do souradnic modelu a obarvi
odchylkou od modelu (modra = za plochou, cervena = pred plochou, +-5 mm). Vystup do vystupy/<mereni>/:
  view3d_<i>.html   interaktivni pohled (otaceni mysi, kolecko = zoom), samostatny soubor bez internetu
  view3d_<i>.png    4 pevne pohledy: z kamery, shora, z boku, od blizsiho cela
Funkci render() pouziva i fit_jitter3d.py (kolisani bodu mezi snimky).

Spusteni:
  python tools/experimental/fit_view3d.py captures/20261202_142250_prazec_sikmo --index 0
  python tools/experimental/fit_view3d.py captures/20261202_142250_prazec_sikmo --index 000-001-002-003-004 --suffix _w700
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit_stl import load_stl, vystupy_dir  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LIMIT = 5.0


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--index", default="0", help="index paru nebo vicesnimkoveho fitu (000-001-002)")
    p.add_argument("--suffix", default="", help="pripona varianty (jako u fit_stl.py)")
    p.add_argument("--model", type=Path, default=ROOT / "test_object" / "test_object_model.stl")
    p.add_argument("--grid", type=float, default=4.0, help="zjednoduseni modelu: shlukovani vrcholu v mm")
    return p.parse_args()


def simplify(tri, grid):
    """Shlukovani vrcholu do mrizky grid mm, degenerovane trojuhelniky pryc (jen pro zobrazeni)."""
    v = tri.reshape(-1, 3)
    key = np.round(v / grid).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    sums = np.zeros((inv.max() + 1, 3))
    np.add.at(sums, inv, v)
    cnt = np.bincount(inv)[:, None]
    verts = sums / cnt
    f = inv.reshape(-1, 3)
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    f = f[ok]
    return verts, f


def render(stem, title, subtitle, verts, faces, center, pts, vals, big, cam_m, cam_up, scale, info):
    """PNG se 4 pohledy a interaktivni HTML: model (verts, faces) + body pts obarvene vals.
    scale = {"cmap", "vmin", "vmax", "label", "lo", "hi"}; big = body vykreslene vetsi."""
    cmap = plt.get_cmap(scale["cmap"])
    norm = plt.Normalize(scale["vmin"], scale["vmax"])
    cols = cmap(norm(np.clip(vals, scale["vmin"], scale["vmax"])))[:, :3]
    view_cam = (cam_m - center) / np.linalg.norm(cam_m - center)
    views = [
        ("z kamery", view_cam, cam_up),
        ("shora (horni strana, jak objekt lezi)", np.array([1.0, 0, 0]), np.array([0, 0, 1.0])),
        ("z boku (velka plocha z = 0, ke kamere)", np.array([0, 0, -1.0]), np.array([1.0, 0, 0])),
        ("od blizsiho cela", np.array([0, -1.0, 0]), np.array([1.0, 0, 0])),
    ]
    fig, axs = plt.subplots(2, 2, figsize=(18, 11))
    for ax, (name, vdir, vup) in zip(axs.ravel(), views):
        z = vdir / np.linalg.norm(vdir)
        x = np.cross(vup, z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        V = (verts - center) @ np.stack([x, y, z]).T
        P = (pts - center) @ np.stack([x, y, z]).T
        nrm = np.cross(V[faces[:, 1]] - V[faces[:, 0]], V[faces[:, 2]] - V[faces[:, 0]])
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        shade = 0.3 + 0.65 * np.abs(nrm[:, 2])
        order = np.argsort(V[faces][:, :, 2].mean(1))
        fc = np.c_[np.repeat(shade[:, None], 3, 1) * 0.8, np.full(len(faces), 0.8)]
        ax.add_collection(PolyCollection(V[faces][order][:, :, :2], facecolors=fc[order], edgecolors="none", zorder=1))
        o = np.argsort(big)  # velke body navrch
        ax.scatter(P[o, 0], P[o, 1], c=cols[o], s=np.where(big[o], 55, 18), edgecolors="k", linewidths=0.4, zorder=3)
        ax.set_aspect("equal")
        ax.set_xlim(V[:, 0].min() - 20, V[:, 0].max() + 20)
        ax.set_ylim(V[:, 1].min() - 20, V[:, 1].max() + 20)
        ax.set_title(name)
        ax.tick_params(labelsize=8)
        ax.set_xlabel("mm", fontsize=8)
    fig.colorbar(plt.cm.ScalarMappable(cmap=cmap, norm=norm), ax=axs, fraction=0.015, label=scale["label"])
    fig.suptitle(title + "\n" + subtitle, fontsize=12)
    fig.savefig(f"{stem}.png", dpi=100)
    plt.close(fig)

    grad = [matplotlib.colors.to_hex(cmap(v)) for v in np.linspace(0, 1, 7)]
    data = {
        "title": title,
        "verts": np.round(verts - center, 1).ravel().tolist(),
        "faces": faces.ravel().tolist(),
        "pts": np.round(pts - center, 1).ravel().tolist(),
        "col": [matplotlib.colors.to_hex(c) for c in cols],
        "big": [bool(v) for v in big],
        "cam": np.round(cam_m - center, 1).tolist(),
        "camUp": np.round(cam_up, 4).tolist(),
        "legend": {"title": scale["label"], "grad": grad, "lo": scale["lo"], "hi": scale["hi"]},
        "info": info,
    }
    Path(f"{stem}.html").write_text(HTML.replace("__DATA__", json.dumps(data)), encoding="utf-8")


def main():
    args = parse_args()
    tag = (args.index if "-" in args.index else f"{int(args.index):03d}") + args.suffix
    res = args.folder / "results"
    d = np.load(res / f"fit_{tag}_points.npz")
    xyz, label, resid, rot, t = d["xyz"], d["label"], d["resid"], d["rot"], d["t"]
    used = (label == 4) & (np.abs(resid) < 900)
    q = (xyz[used] - t) @ rot
    r = resid[used]
    cam_m = -rot.T @ t  # kamera v souradnicich modelu
    cam_up = rot.T @ np.array([0.0, -1.0, 0.0])  # smer "nahoru" obrazu kamery v modelu
    tri = load_stl(args.model)
    verts, faces = simplify(tri, args.grid)
    center = (verts.min(0) + verts.max(0)) / 2
    inl = np.abs(r) < LIMIT
    title = (f"{args.folder.name}, fit {tag}: {used.sum()} bodu, {100 * inl.mean():.0f} % do {LIMIT:.0f} mm, "
             f"RMS {np.sqrt(np.mean(r[inl] ** 2)):.2f} mm")
    render(vystupy_dir(args.folder) / f"view3d_{tag}", title,
           "sede = STL model v poloze z fitu, body = merene kamerou; velke body = vic nez 5 mm od modelu",
           verts, faces, center, q, r, ~inl, cam_m, cam_up,
           {"cmap": "coolwarm", "vmin": -LIMIT, "vmax": LIMIT, "lo": "-5 za plochou", "hi": "+5 před plochou",
            "label": "odchylka bodu od modelu [mm] (+ pred plochou, - za ni)"},
           "Šedé = STL model v poloze z fitu, body = změřené kamerou (vzor projektoru). "
           "Barva = vzdálenost bodu od povrchu modelu. Velký bod = víc než 5 mm.")
    print(title)
    print(f"Ulozeno: {vystupy_dir(args.folder) / f'view3d_{tag}'}.html, .png")
    return 0


HTML = r"""<!DOCTYPE html>
<html lang="cs"><head><meta charset="utf-8"><title>Fit modelu - 3D pohled</title>
<style>
body{margin:0;font-family:Segoe UI,Arial,sans-serif;background:#1e1f22;color:#ddd;overflow:hidden}
#bar{position:absolute;top:0;left:0;right:0;padding:8px 12px;background:rgba(0,0,0,.55);font-size:14px}
#bar button{margin-right:6px;background:#3a3d42;color:#eee;border:1px solid #555;border-radius:4px;padding:4px 10px;cursor:pointer}
#bar button:hover{background:#4a4e55}
#bar label{margin-left:12px}
#legend{position:absolute;right:14px;bottom:14px;background:rgba(0,0,0,.55);padding:10px;border-radius:6px;font-size:13px}
#grad{width:260px;height:14px;margin:6px 0}
#info{position:absolute;left:14px;bottom:14px;background:rgba(0,0,0,.55);padding:8px 10px;border-radius:6px;font-size:13px;max-width:520px}
canvas{display:block}
</style></head><body>
<canvas id="c"></canvas>
<div id="bar"><b id="title"></b><br>
<button data-v="cam">z kamery</button><button data-v="top">shora</button><button data-v="side">z boku</button><button data-v="back">zezadu</button>
<label><input type="checkbox" id="showModel" checked> model</label>
<label><input type="checkbox" id="showPts" checked> body</label>
<label><input type="checkbox" id="onlyBad"> jen velké body</label>
<label>průhlednost modelu <input type="range" id="alpha" min="0.1" max="1" step="0.05" value="0.75"></label>
</div>
<div id="legend"><span id="ltitle"></span><div id="grad"></div>
<span id="llo"></span><span id="lhi" style="float:right"></span><br>
<span style="font-size:12px">žlutý bod = kamera</span></div>
<div id="info"><span id="itext"></span><br>
Levé tlačítko myši: otáčení, kolečko: zoom, pravé tlačítko: posun.</div>
<script>
const D = __DATA__;
document.getElementById('title').textContent = D.title;
document.getElementById('ltitle').textContent = D.legend.title;
document.getElementById('llo').textContent = D.legend.lo;
document.getElementById('lhi').textContent = D.legend.hi;
document.getElementById('itext').textContent = D.info;
document.getElementById('grad').style.background = 'linear-gradient(to right,' + D.legend.grad.join(',') + ')';
const cv = document.getElementById('c'), g = cv.getContext('2d');
const V = D.verts, F = D.faces, P = D.pts, COL = D.col, BIG = D.big;
const nV = V.length/3, nF = F.length/3, nP = P.length/3;
function norm(a){const l=Math.hypot(a[0],a[1],a[2]);return [a[0]/l,a[1]/l,a[2]/l]}
function cross(a,b){return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
function dot(a,b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]}
let view = {dir: norm(D.cam), up: D.camUp.slice(), zoom: 1, pan: [0,0]};
function setView(name){
  if(name==='cam'){view.dir=norm(D.cam);view.up=D.camUp.slice()}
  if(name==='top'){view.dir=[1,0,0];view.up=[0,0,1]}
  if(name==='side'){view.dir=[0,0,-1];view.up=[1,0,0]}
  if(name==='back'){view.dir=norm(D.cam).map(v=>-v);view.up=D.camUp.slice()}
  view.zoom=1;view.pan=[0,0];draw();
}
function basis(){
  const z=norm(view.dir); let x=cross(view.up,z); if(Math.hypot(...x)<1e-6) x=cross([0,1,0.01],z);
  x=norm(x); const y=cross(z,x); return [x,y,z];
}
const faceN = new Float32Array(nF*3);
for(let f=0;f<nF;f++){
  const i=F[3*f]*3,j=F[3*f+1]*3,k=F[3*f+2]*3;
  const e1=[V[j]-V[i],V[j+1]-V[i+1],V[j+2]-V[i+2]], e2=[V[k]-V[i],V[k+1]-V[i+1],V[k+2]-V[i+2]];
  const n=norm(cross(e1,e2)); faceN[3*f]=n[0];faceN[3*f+1]=n[1];faceN[3*f+2]=n[2];
}
function draw(){
  const W=cv.width=innerWidth, H=cv.height=innerHeight;
  g.fillStyle='#1e1f22'; g.fillRect(0,0,W,H);
  const [bx,by,bz]=basis();
  const s=Math.min(W,H)/900*view.zoom, cx=W/2+view.pan[0], cy=H/2+view.pan[1];
  const sx=new Float32Array(nV), sy=new Float32Array(nV), sz=new Float32Array(nV);
  for(let v=0;v<nV;v++){const p=[V[3*v],V[3*v+1],V[3*v+2]];
    sx[v]=cx+dot(p,bx)*s; sy[v]=cy-dot(p,by)*s; sz[v]=dot(p,bz);}
  const items=[];
  const showM=document.getElementById('showModel').checked, showP=document.getElementById('showPts').checked;
  const onlyBad=document.getElementById('onlyBad').checked, alpha=+document.getElementById('alpha').value;
  if(showM) for(let f=0;f<nF;f++){const a=F[3*f],b=F[3*f+1],c=F[3*f+2];
    items.push([ (sz[a]+sz[b]+sz[c])/3, 0, f]);}
  if(showP) for(let p=0;p<nP;p++){ if(onlyBad && !BIG[p]) continue;
    const q=[P[3*p],P[3*p+1],P[3*p+2]]; items.push([dot(q,bz)+3, 1, p]);}
  items.sort((u,v)=>u[0]-v[0]);
  for(const it of items){
    if(it[1]===0){const f=it[2],a=F[3*f],b=F[3*f+1],c=F[3*f+2];
      const sh=0.3+0.65*Math.abs(dot([faceN[3*f],faceN[3*f+1],faceN[3*f+2]],bz));
      const gr=(sh*200)|0; g.fillStyle=`rgba(${gr},${gr},${(gr*1.05)|0},${alpha})`;
      g.beginPath();g.moveTo(sx[a],sy[a]);g.lineTo(sx[b],sy[b]);g.lineTo(sx[c],sy[c]);g.closePath();g.fill();
    } else {const p=it[2],q=[P[3*p],P[3*p+1],P[3*p+2]];
      const x=cx+dot(q,bx)*s,y=cy-dot(q,by)*s,bad=BIG[p];
      g.fillStyle=COL[p]; g.strokeStyle='#000'; g.lineWidth=0.7;
      g.beginPath(); g.arc(x,y,(bad?7:4)*Math.sqrt(view.zoom),0,7); g.fill(); g.stroke();}
  }
  // kamera
  const c3=D.cam, cxp=cx+dot(c3,bx)*s, cyp=cy-dot(c3,by)*s;
  g.strokeStyle='#ffd400'; g.lineWidth=1.5; g.setLineDash([6,5]);
  g.beginPath(); g.moveTo(cxp,cyp); g.lineTo(cx,cy); g.stroke(); g.setLineDash([]);
  g.fillStyle='#ffd400'; g.beginPath(); g.arc(cxp,cyp,6,0,7); g.fill();
  g.fillText('kamera', cxp+8, cyp-8);
}
// ovladani
let drag=null;
cv.addEventListener('contextmenu',e=>e.preventDefault());
cv.addEventListener('mousedown',e=>{drag={x:e.clientX,y:e.clientY,b:e.button}});
addEventListener('mouseup',()=>drag=null);
addEventListener('mousemove',e=>{ if(!drag) return;
  const dx=e.clientX-drag.x, dy=e.clientY-drag.y; drag.x=e.clientX; drag.y=e.clientY;
  if(drag.b===2){view.pan[0]+=dx;view.pan[1]+=dy;draw();return}
  const [bx,by,bz]=basis();
  function rot(v,ax,a){const c=Math.cos(a),s=Math.sin(a),d=dot(ax,v),cr=cross(ax,v);
    return [v[0]*c+cr[0]*s+ax[0]*d*(1-c),v[1]*c+cr[1]*s+ax[1]*d*(1-c),v[2]*c+cr[2]*s+ax[2]*d*(1-c)]}
  let dir=rot(view.dir,by,-dx*0.008), up=rot(view.up,by,-dx*0.008);
  dir=rot(dir,bx,dy*0.008); up=rot(up,bx,dy*0.008);
  view.dir=norm(dir); view.up=norm(up); draw();
});
cv.addEventListener('wheel',e=>{e.preventDefault();view.zoom*=Math.exp(-e.deltaY*0.0015);draw()},{passive:false});
document.querySelectorAll('#bar button').forEach(b=>b.onclick=()=>setView(b.dataset.v));
['showModel','showPts','onlyBad','alpha'].forEach(id=>document.getElementById(id).oninput=draw);
addEventListener('resize',draw);
draw();
</script></body></html>
"""

if __name__ == "__main__":
    sys.exit(main())
