"""Build fixed-run 0.25 degree precipitation grids from official archives.
Never mix runs. Every published interval must be verified from GRIB metadata.
No Open-Meteo requests. The initial product is 6-hour accumulation only.
"""
import argparse, datetime as dt, hashlib, json, os, re, tempfile, time
from pathlib import Path
import numpy as np
import requests
from eccodes import codes_grib_new_from_file, codes_get, codes_get_array, codes_release
from ecmwf.opendata import Client

UTC=dt.timezone.utc
LATS=np.arange(-12,8.001,.25)
LONS=np.arange(94,142.001,.25)
N=len(LATS)*len(LONS)
S3="https://noaa-gfs-bdp-pds.s3.amazonaws.com"
SESSION=requests.Session()
SESSION.headers["User-Agent"]="RainForecast-Indonesia/official-grid"
def get(url, **kw):
    for attempt in range(3):
        try:
            r=SESSION.get(url, timeout=(12,90), **kw)
            if r.status_code==404: raise FileNotFoundError(url)
            if r.status_code==429 or r.status_code>=500:
                if attempt<2:
                    time.sleep(5*(attempt+1)); continue
            r.raise_for_status()
            return r
        except (requests.ConnectionError,requests.Timeout):
            if attempt==2: raise
            time.sleep(3*(attempt+1))
    raise RuntimeError("Download failed")
def gfs_message(run, hour):
    base=f"{S3}/gfs.{run:%Y%m%d}/{run:%H}/atmos/gfs.t{run:%H}z.pgrb2.0p25.f{hour:03d}"
    lines=get(base+".idx").text.splitlines()
    offsets=[]
    matches=[]
    for line in lines:
        p=line.split(":")
        if len(p)<6: continue
        off=int(p[1]); offsets.append(off)
        if p[3]=="APCP" and p[4]=="surface":
            m=re.fullmatch(r"(\d+)-(\d+) hour acc fcst",p[5].strip())
            if m and int(m[2])==hour and int(m[1]) in (hour-6,0):
                matches.append((int(m[1]),off))
    if not matches: raise ValueError(f"No verified APCP interval: {base}")
    start,off=max(matches)
    ends=[x for x in offsets if x>off]
    end=min(ends)-1 if ends else ""
    r=get(base,headers={"Range":f"bytes={off}-{end}"})
    if r.status_code!=206 or not r.headers.get("Content-Range","").startswith(f"bytes {off}-"):
        raise ValueError("Server did not return the requested GRIB byte range")
    if not r.content.startswith(b"GRIB") or not r.content.endswith(b"7777"): raise ValueError("Invalid GRIB message")
    return r.content, start, base
def field(handle,run,end,expected_start=None):
    if int(codes_get(handle,"dataDate"))!=int(run.strftime("%Y%m%d")) or int(codes_get(handle,"dataTime"))!=int(run.strftime("%H%M")):
        raise ValueError("GRIB run mismatch")
    if codes_get(handle,"stepType")!="accum" or int(codes_get(handle,"endStep"))!=end:
        raise ValueError("GRIB accumulation time mismatch")
    start=int(codes_get(handle,"startStep"))
    if expected_start is not None and start!=expected_start: raise ValueError("GRIB start mismatch")
    if codes_get(handle,"gridType")!="regular_ll": raise ValueError("Not a regular lat-lon grid")
    if abs(float(codes_get(handle,"iDirectionIncrementInDegrees"))-.25)>1e-6 or abs(float(codes_get(handle,"jDirectionIncrementInDegrees"))-.25)>1e-6:
        raise ValueError("Unexpected grid resolution")
    units=str(codes_get(handle,"units"))
    factor=1000 if units=="m" else 1 if units in ("kg m**-2","kg m-2","mm","kg m^-2") else None
    if factor is None: raise ValueError(f"Unsupported precipitation unit {units}")
    lat=codes_get_array(handle,"latitudes"); lon=codes_get_array(handle,"longitudes")%360
    val=codes_get_array(handle,"values").astype(np.float64)
    mask=(lat>=LATS[0]-1e-6)&(lat<=LATS[-1]+1e-6)&(lon>=LONS[0]-1e-6)&(lon<=LONS[-1]+1e-6)
    yy=np.rint((lat[mask]-LATS[0])/.25).astype(int); xx=np.rint((lon[mask]-LONS[0])/.25).astype(int)
    idx=yy*len(LONS)+xx
    if len(idx)!=N or len(np.unique(idx))!=N or np.max(np.abs(lat[mask]-LATS[yy]))>1e-5 or np.max(np.abs(lon[mask]-LONS[xx]))>1e-5:
        raise ValueError("Incomplete or displaced source grid")
    out=np.full(N,np.nan)
    vals=val[mask]*factor
    vals[(~np.isfinite(vals))|(np.abs(vals)>1e7)]=np.nan
    out[idx]=vals
    return start,out
def increment(start,end,values,cumulative):
    if start==end-6: result=values
    elif start==0 and end-6 in cumulative: result=values-cumulative[end-6]
    else: raise ValueError("Cannot derive a non-overlapping six-hour accumulation")
    if start==0: cumulative[end]=values.copy()
    # Tiny packing differences are tolerated, meaningful negatives remain NoData.
    result=np.where((result>=-0.01)&(result<0),0,result)
    result=np.where((result>=0)&np.isfinite(result),result,np.nan)
    if not np.any(np.isfinite(result)): raise ValueError("No valid precipitation cells")
    return result.astype("<f4")
def build(model,run,horizon,dest):
    steps=list(range(6,horizon+1,6))
    cumulative={0:np.zeros(N)}
    arrays=[]
    sources=[]
    with tempfile.TemporaryDirectory() as tmp:
        if model=="gfs":
            for h in steps:
                data,start,url=gfs_message(run,h)
                p=Path(tmp)/"field.grib"; p.write_bytes(data)
                with p.open("rb") as f:
                    g=codes_grib_new_from_file(f)
                    if g is None: raise ValueError("Missing GRIB")
                    try: st,v=field(g,run,h,start)
                    finally: codes_release(g)
                arrays.append(increment(st,h,v,cumulative)); sources.append(url)
        else:
            p=Path(tmp)/"tp.grib"
            last=None
            for source in ("aws","azure","ecmwf"):
                try:
                    Client(source=source,model="ifs",resol="0p25").retrieve(
                        date=int(run.strftime("%Y%m%d")), time=int(run.strftime("%H")),
                        type="fc", param="tp",step=steps,target=str(p))
                    last=None; break
                except Exception as e:
                    last=e
                    if p.exists(): p.unlink()
            if last is not None: raise last
            fields={}
            with p.open("rb") as f:
                while True:
                    g=codes_grib_new_from_file(f)
                    if g is None: break
                    try:
                        h=int(codes_get(g,"endStep"))
                        if h not in steps or h in fields: raise ValueError("Unexpected ECMWF lead step")
                        fields[h]=field(g,run,h)
                    finally: codes_release(g)
            if sorted(fields)!=steps: raise ValueError("Incomplete ECMWF forecast")
            for h in steps:
                st,v=fields[h]; arrays.append(increment(st,h,v,cumulative))
            sources=[f"ECMWF Open Data IFS 0p25 tp; mirror={source}"]
    raw=np.stack(arrays).astype("<f4").tobytes()
    out=Path(dest);out.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256(raw).hexdigest()
    name=f"{model}-{run:%Y%m%d%H}-{digest[:12]}.bin"
    manifest=dict(schema=1,model=model,run_utc=run.isoformat(),created_utc=dt.datetime.now(UTC).isoformat(),
        institution="NOAA/NCEP" if model=="gfs" else "ECMWF", grid="official regular_ll 0.25 degree",unit="mm",
        lat_min=float(LATS[0]),lon_min=float(LONS[0]),ny=len(LATS),nx=len(LONS),spacing=.25,
        step_hours=6,end_steps=steps,encoding="float32 little-endian; NaN=NoData; time, south-to-north lat, west-to-east lon",
        file=name,sha256=digest,sources=sources,quality="GRIB run, time, grid and units validated; negatives below -0.01 mm marked NoData",
        horizon_hours=horizon,valid_cells=int(np.isfinite(np.stack(arrays)).sum()))
    (out/name).write_bytes(raw)
    (out/f"{model}.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    # Keep only current and previous binary for each model; old manifest cannot reference deleted file immediately.
    old=sorted(out.glob(f"{model}-*.bin"),key=lambda p:p.stat().st_mtime,reverse=True)
    for f in old[2:]: f.unlink()
    print(json.dumps({k:v for k,v in manifest.items() if k!="sources"},indent=2))
def main():
    p=argparse.ArgumentParser();p.add_argument("model",choices=["gfs","ifs"]);p.add_argument("--run");p.add_argument("--hours",type=int);p.add_argument("--dest",default="official-data");args=p.parse_args()
    # Default deliberately uses a run at least 7h old to allow complete long forecasts to arrive.
    now=dt.datetime.now(UTC)-dt.timedelta(hours=7)
    run=dt.datetime.strptime(args.run,"%Y%m%d%H").replace(tzinfo=UTC) if args.run else now.replace(hour=now.hour//6*6,minute=0,second=0,microsecond=0)
    if run.hour not in (0,6,12,18): raise ValueError("Run cycle must be 00/06/12/18 UTC")
    maximum=384 if args.model=="gfs" else (360 if run.hour in (0,12) else 90)
    horizon=args.hours or maximum
    if horizon<=0 or horizon%6 or horizon>maximum: raise ValueError("Invalid forecast horizon")
    build(args.model,run,horizon,args.dest)
if __name__=="__main__": main()
