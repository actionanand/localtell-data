#!/usr/bin/env python3
"""Publish the exact reviewed India candidate, with a verified backup and rollback."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

REPO="actionanand/localtell-data"
TAG="cell-data-v3"
BASE_SHA="95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab"
FINAL_SHA="e2e3d266f61b92b6d4e846d6b6a4ab93de9cbde1bd94d57537ef114fde9951ae"
SCREEN_SHA="ff506b5b1007cb065a6fdeb208c4341619ba999d2c105ddffc1c50476727c1e4"
DISPLAY_SHA="b7d9015e8c8595bde208719f0dfb9159ff7db0019a496165fa9b46f8dc3dda60"
PRIOR_SHA="c99cea794893aa5d7fe7fcf3a97974299c5a14c8dafb197128e30fba8808aee6"
PACKS=set("AN AP AR AS BR CG CH DH DL GA GJ HP HR JH JK KA KL LA LD MH ML MN MP MZ NL OD PB PY RJ SK TN TR TS UK UP WB".split())
CHANGED=set("AP AS BR CG DH GA GJ HP HR JH JK KA KL LA LD MH ML MN MP OD PB PY RJ TN TR TS UP WB".split())
COUNTS=(313607,13443)


def require(condition,message):
    if not condition:raise ValueError(message)


def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()


def pin(path,sha):
    require(digest(path)==sha,f"Checksum mismatch: {path}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path,obj):
    tmp=path.with_name(path.name+".tmp")
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    tmp.replace(path)


def entries(m):
    require(m["schemaVersion"]==2 and len(m["packs"])==36,"Unexpected manifest inventory")
    d={e["id"]:e for e in m["packs"]}
    require(set(d)==PACKS,"Unexpected pack IDs")
    for k,e in d.items():
        require(e["downloadUrl"]==f"https://github.com/{REPO}/releases/download/{TAG}/{k}.db.gz",
                f"Unexpected asset URL: {k}")
    return d


def manifest_plan(old,new):
    a,b=entries(old),entries(new)
    require({k for k in a if a[k]!=b[k]}==CHANGED,"Unexpected changed pack IDs")
    fields={"version","sha256","compressedBytes","uncompressedBytes"}
    for k in CHANGED:
        x,y=a[k],b[k]
        require(y["version"]==x["version"]+1 and x["sha256"]!=y["sha256"],f"Wrong version/checksum: {k}")
        require({f:v for f,v in x.items() if f not in fields}=={f:v for f,v in y.items() if f not in fields},
                f"Unexpected metadata change: {k}")
    return a,b


def verify_archive(path,e):
    require(path.is_file() and path.stat().st_size==e["compressedBytes"],f"Missing or wrong archive size: {path}")
    pin(path,e["sha256"])


def verify_directory(directory,manifest_sha,expected):
    pin(directory/"manifest.json",manifest_sha)
    for k,e in sorted(expected.items()):verify_archive(directory/f"{k}.db.gz",e)


def validate_reports(qa,s,d,final):
    require(qa["sourceManifestSha256"]==BASE_SHA and qa["priorCandidateManifestSha256"]==PRIOR_SHA and
            qa["candidateManifestSha256"]==FINAL_SHA and set(qa["changedPackIds"])==CHANGED and
            qa["unchangedPackCount"]==8 and not qa["releasePublished"] and qa["reviewOnly"] and
            qa["removedAdministrativePlaceIds"]==[34191] and qa["removedGeometryIds"]==[488,489] and
            qa["removedSettlementRecords"]==0 and qa["allOtherRowsAndLogicalGeometriesUnchanged"] and
            qa["allSettlementCoordinatesAndNamesUnchanged"] and qa["stateGateUnchanged"] and
            qa["karnatakaArchiveUnchanged"] and qa["geographicValidatorPassed"] and qa["gzipRoundTripPassed"] and
            qa["coordinateRegressions"]==5,"Wrong stage QA")
    require(qa["entries"]=={k:final[k] for k in CHANGED},"QA manifest entries differ")
    require(s["sourceManifestSha256"]==d["manifestSha256"]==FINAL_SHA and
            s["packCount"]==s["screenedPackCount"]==d["expectedPacks"]==d["scannedPacks"]==36 and
            s["complete"] and s["topologyChecked"] and not s["structureReviewPacks"] and not s["errors"] and
            d["pass"] and not d["errors"] and d["failedPacks"]==d["affectedRecords"]==d["affectedManifestNames"]==0 and
            not d["flaggedPackIds"] and (s["records"],s["geometryRows"])==COUNTS and d["records"]==COUNTS[0],
            "Nationwide validation failed")
    x={p["packId"]:p for p in s["packs"]}; y={p["packId"]:p for p in d["packs"]}
    require(len(s["packs"])==len(d["packs"])==36 and set(x)==set(y)==PACKS,"Incomplete per-pack reports")
    for k,e in final.items():
        p,q=x[k],y[k]
        require((p["sourceVersion"],p["sourceSha256"],p["records"])==(q["version"],q["sha256"],q["records"]) and
                (q["version"],q["sha256"])==(e["version"],e["sha256"]) and
                p["topologyChecked"] and p["geometryFindingCount"]==p["foreignKeyViolationCount"]==0 and
                p["geometryRows"]==p["rtreeRows"] and q["affectedRecords"]==0 and not q["manifestNameFindings"],
                f"Per-pack validation differs: {k}")
    require(sum(p["records"] for p in x.values())==COUNTS[0] and
            sum(p["geometryRows"] for p in x.values())==COUNTS[1],"Totals differ")


def gh(*args):
    subprocess.run(["gh",*args,"--repo",REPO],check=True)


def download(dest,manifest_only=False):
    dest.mkdir()
    args=["release","download",TAG,"--pattern","manifest.json","--dir",str(dest)]
    if not manifest_only:args += ["--pattern","*.db.gz"]
    gh(*args)


def upload(path):
    gh("release","upload",TAG,str(path),"--clobber")


def verify_remote(root,expected_sha,expected,kind):
    # Retry complete fresh downloads to tolerate transient network failure.
    for attempt in range(1,4):
        p=root/f"{kind}-{attempt}"
        try:
            download(p);verify_directory(p,expected_sha,expected)
            return p
        except (OSError,ValueError,subprocess.CalledProcessError) as exc:
            print(f"{kind} verification {attempt}/3 failed: {exc}",file=sys.stderr,flush=True)
            if attempt==3:raise
            time.sleep(2)


def publish(root,candidate,backup,old,new,do_upload=upload,do_verify=verify_remote):
    attempted=[];manifest_attempted=False
    journal=root/"upload-journal.json"
    def save(status,**extra):
        write(journal,{"status":status,"attemptedPackIds":attempted,"manifestUploadAttempted":manifest_attempted,**extra})
    try:
        for k in sorted(CHANGED):
            attempted.append(k);save("uploading")
            print(f"[{len(attempted)}/28] Uploading {k}.db.gz",flush=True)
            do_upload(candidate/f"{k}.db.gz")
        manifest_attempted=True;save("uploading_manifest")
        do_upload(candidate/"manifest.json")
        save("verifying")
        live=do_verify(root,FINAL_SHA,new,"published")
        save("published_verified",verifiedDirectory=str(live))
        return live
    except BaseException as exc:
        print(f"Publication incomplete: {exc}. Restoring verified backup.",file=sys.stderr,flush=True)
        save("restoring",error=str(exc))
        failures=[]
        # Include the attempted asset even when its upload failed after deleting
        # the old asset. Restore all attempted assets before restoring manifest.
        for k in attempted:
            try:do_upload(backup/f"{k}.db.gz")
            except BaseException as err:failures.append(f"{k}: {err}")
        # Do not overwrite an unchanged manifest if it was never attempted.
        if manifest_attempted:
            try:do_upload(backup/"manifest.json")
            except BaseException as err:failures.append(f"manifest: {err}")
        try:
            restored=do_verify(root,BASE_SHA,old,"restored")
        except BaseException as err:
            failures.append(f"rollback verification: {err}");restored=None
        if restored is not None:
            save("rolled_back_verified",verifiedDirectory=str(restored),restoreWarnings=failures,error=str(exc))
            print(f"PASS: Previous release restored and verified: {restored}",file=sys.stderr,flush=True)
        else:
            save("rollback_needs_attention",failures=failures,error=str(exc))
            print(f"ROLLBACK NOT VERIFIED. Keep backup {backup}; see {journal}",file=sys.stderr,flush=True)
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("release-dir","candidate-dir","scan-dir","output-dir"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--publish",action="store_true",help="Actually replace the live release assets after preflight")
    a=p.parse_args()
    src,final,scan=a.release_dir,a.candidate_dir,a.scan_dir
    pin(src/"manifest.json",BASE_SHA);pin(final/"manifest.json",FINAL_SHA);pin(scan/"manifest.json",FINAL_SHA)
    sp=scan/"screening"/"india-screening-summary.json";dp=scan/"display-script-review.json"
    pin(sp,SCREEN_SHA);pin(dp,DISPLAY_SHA)
    old,new=manifest_plan(read(src/"manifest.json"),read(final/"manifest.json"))
    validate_reports(read(final/"publication-review.json"),read(sp),read(dp),new)
    verify_directory(src,BASE_SHA,old);verify_directory(scan,FINAL_SHA,new)
    for k in sorted(CHANGED):verify_archive(final/f"{k}.db.gz",new[k])
    print("PASS: Pinned local candidate, both nationwide reports and all archives",flush=True)
    a.output_dir.mkdir(parents=True,exist_ok=False)
    backup=a.output_dir/"backup"
    download(backup);verify_directory(backup,BASE_SHA,old)
    print(f"PASS: Complete verified live backup: {backup}",flush=True)
    if not a.publish:
        print("Preflight only; no assets uploaded.",flush=True)
        return
    # Guard again against another publisher changing the live manifest
    # during the backup. This is not a repository-wide publication lock.
    latest=a.output_dir/"manifest-recheck";download(latest,manifest_only=True)
    pin(latest/"manifest.json",BASE_SHA)
    live=publish(a.output_dir,final,backup,old,new)
    receipt={"publishedAt":datetime.now(timezone.utc).isoformat(),"repository":REPO,"tag":TAG,
        "previousManifestSha256":BASE_SHA,"publishedManifestSha256":FINAL_SHA,"changedPackIds":sorted(CHANGED),
        "unchangedPackCount":8,"verifiedPackCount":36,"validatedRecords":COUNTS[0],"validatedGeometryRows":COUNTS[1],
        "backupDirectory":str(backup),"verifiedPublishedDirectory":str(live),"releasePublished":True,
        "allLiveArchiveChecksumsVerified":True}
    write(a.output_dir/"publication-receipt.json",receipt)
    print(json.dumps(receipt,indent=2),flush=True)
    print("PASS: All 36 published Indian packs verified",flush=True)


if __name__=="__main__":main()
