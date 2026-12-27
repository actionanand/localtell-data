#!/usr/bin/env python3
"""Compare approved India name candidate against published coordinate lookup."""
import argparse
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from state_tools import sha256

TN_POINTS = [
    ("Nagercoil", 8.1833, 77.4119), ("Chennai", 13.0827, 80.2707),
    ("Kerala outside", 8.5241, 76.9366),
    ("Kanyakumari border 1", 8.32278, 77.15389), ("Kerala border 2", 8.34290, 77.15478),
    ("Kerala border 3", 8.38950, 77.17287), ("Coimbatore border 1", 10.89068, 76.90829),
    ("Coimbatore border 2", 10.84350, 76.83911), ("Hosur border 1", 12.76840, 77.79143),
    ("Hosur border 2", 12.77826, 77.77128), ("Andhra border 1", 13.54257, 80.06960),
    ("Andhra border 2", 13.58960, 80.03290),
]

KL_POINTS = [
    ("Kerala inside", 8.5241, 76.9366),
    ("Kerala border inside 1", 8.34290, 77.15478),
    ("Kerala border inside 2", 10.84350, 76.83911),
    ("Tamil Nadu outside 1", 8.32278, 77.15389),
    ("Tamil Nadu outside 2", 10.89068, 76.90829),
]

KA_POINTS = [
    ("Bengaluru inside", 12.9716, 77.5946),
    ("Mysuru inside", 12.2958, 76.6394),
    ("Karnataka Hosur border inside", 12.77826, 77.77128),
    ("Tamil Nadu Hosur border outside", 12.76840, 77.79143),
    ("Kerala outside", 12.332252, 75.1499703),
]

MH_POINTS = [
    ("Mumbai inside", 19.0760, 72.8777),
    ("Pune inside", 18.5204, 73.8567),
    ("Kolhapur inside", 16.7050, 74.2433),
    ("Karnataka Bidar outside 1", 18.2910329, 77.2686481),
    ("Karnataka Bidar outside 2", 18.2040774, 77.5269207),
]

GJ_POINTS = [
    ("Ahmedabad inside", 23.0225, 72.5714),
    ("Bhuj inside", 23.2410, 69.6669),
    ("Vapi inside", 20.3717, 72.9048),
    ("Silvassa outside", 20.2763, 73.0083),
    ("Rajasthan Udaipur outside", 24.5854, 73.7125),
    ("Maharashtra Mumbai outside", 19.0760, 72.8777),
]


PB_POINTS = [
    ("Duhra mixed-script inside", 31.4635318, 75.6737065),
    ("Amritsar inside", 31.6340, 74.8723),
    ("Ludhiana inside", 30.9010, 75.8573),
    ("Jalandhar inside", 31.3260, 75.5762),
    ("Shimla outside", 31.1048, 77.1734),
    ("Delhi outside", 28.6139, 77.2090),
]


HR_POINTS = [
    ("Ambala inside", 30.3752, 76.7821),
    ("Karnal inside", 29.6857, 76.9905),
    ("Gurugram inside", 28.4595, 77.0266),
    ("Delhi outside", 28.6139, 77.2090),
    ("Amritsar outside", 31.6340, 74.8723),
]


WB_POINTS = [
    ("Kolkata inside", 22.5726, 88.3639),
    ("Durgapur inside", 23.5204, 87.3119),
    ("Siliguri inside", 26.7271, 88.3953),
    ("Ranchi outside", 23.3441, 85.3096),
    ("Dhaka outside", 23.8103, 90.4125),
]


AS_POINTS = [
    ("Bagicha Ali mixed-script inside", 26.5094937, 93.9766122),
    ("Dakhin Udaipur mixed-script inside", 25.967481984220672, 92.87146183237473),
    ("Guwahati inside", 26.1805978, 91.753943),
    ("Tinsukia inside", 27.4879722, 95.3601855),
    ("Dhaka outside", 23.8103, 90.4125),
    ("Kolkata outside", 22.5726, 88.3639),
]


UP_POINTS = [
    ("Bada Bharwara pending inside", 26.8533758, 81.0345102),
    ("Lucknow inside", 26.8467, 80.9462),
    ("Varanasi inside", 25.3176, 82.9739),
    ("Patna outside", 25.5941, 85.1376),
    ("Delhi outside", 28.6139, 77.2090),
]


UP_V4_RETAINED_POINTS = [
    ("UP v4 190 inside", 26.8065318, 81.5263347),
    ("UP v4 821 inside", 26.8670536, 81.0298111),
    ("UP v4 834 inside", 26.7674446, 81.109758),
    ("UP v4 847 inside", 26.8593112, 81.1941088),
    ("UP v4 2295 inside", 28.8559128, 77.7698564),
    ("UP v4 2547 inside", 25.7540196, 79.5557785),
    ("UP v4 4596 inside", 28.8164457, 79.0219897),
    ("UP v4 4867 inside", 28.6710774, 78.0928212),
    ("UP v4 4868 inside", 28.6940083, 78.0765477),
    ("UP v4 4869 inside", 28.6731917, 78.1493608),
]


CG_POINTS = [
    ("Avanti Bai mixed-script inside", 21.2209161, 81.3438329),
    ("Raipur inside", 21.2514, 81.6296),
    ("Bilaspur inside", 22.0797, 82.1409),
    ("Nagpur outside", 21.1458, 79.0882),
    ("Bhubaneswar outside", 20.2961, 85.8245),
]


AP_POINTS = [
    ("Padmanabhaswamy Temple Hill mixed-script inside", 17.9939916, 83.3282953),
    ("Visakhapatnam inside", 17.6868, 83.2185),
    ("Vijayawada inside", 16.5062, 80.6480),
    ("Chennai outside", 13.0827, 80.2707),
    ("Hyderabad outside", 17.3850, 78.4867),
]


OD_POINTS = [
    ("Bhubaneswar inside", 20.2961, 85.8245),
    ("Puri inside", 19.8135, 85.8312),
    ("Kolkata outside", 22.5726, 88.3639),
    ("Visakhapatnam outside", 17.6868, 83.2185),
]


JH_POINTS = [
    ("Gumla OSM node inside", 23.0426077, 84.5422286),
    ("Ranchi inside", 23.3441, 85.3096),
    ("Jamshedpur inside", 22.8046, 86.2029),
    ("Patna outside", 25.5941, 85.1376),
    ("Kolkata outside", 22.5726, 88.3639),
]


TR_POINTS = [
    ("Agartala inside", 23.8315, 91.2868),
    ("Udaipur inside", 23.5330, 91.4830),
    ("Dhaka outside", 23.8103, 90.4125),
    ("Silchar outside", 24.8333, 92.7789),
]


RJ_POINTS = [
    ("Pachkui mixed-script inside", 27.2266396400031, 76.93341007502887),
    ("Tejaran Nagar source node inside", 27.9526438, 73.2801305),
    ("Jaipur inside", 26.9124, 75.7873),
    ("Jodhpur inside", 26.2389, 73.0243),
    ("Ahmedabad outside", 23.0225, 72.5714),
    ("Delhi outside", 28.6139, 77.2090),
]


HP_POINTS = [
    ("Dhumku pending", 31.1085671, 78.9744441),
    ("Chinese locality pending", 32.2163437, 78.5121024),
    ("Shimla inside", 31.1048, 77.1734),
    ("Manali inside", 32.2396, 77.1887),
    ("Chandigarh outside", 30.7333, 76.7794),
    ("Dehradun outside", 30.3165, 78.0322),
]


def lookup(database, lat, lon):
    return subprocess.check_output([sys.executable, str(Path(__file__).with_name("test_locality_lookup.py")),
                                    str(database), "--lat", str(lat), "--lon", str(lon)], text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("release-dir", "mapping", "candidate-dir"):
        parser.add_argument("--"+option, required=True, type=Path)
    args = parser.parse_args()
    mapping = json.loads(args.mapping.read_text(encoding="utf-8"))
    pack = mapping["packId"]
    source = args.release_dir / f"{pack}.db.gz"
    candidate = args.candidate_dir / f"{pack}.db"
    report = json.loads((args.candidate_dir / "name-correction-report.json").read_text(encoding="utf-8"))
    manifest = json.loads((args.candidate_dir / "manifest.json").read_text(encoding="utf-8"))
    entry = next(x for x in manifest["packs"] if x["id"] == pack)
    from state_tools import gzip_matches
    archive = args.candidate_dir / f"{pack}.db.gz"
    if (sha256(source) != mapping["sourceSha256"] or sha256(archive) != entry["sha256"]
            or entry["sha256"] != report["candidateSha256"] or not gzip_matches(candidate, archive)):
        raise SystemExit("Source/candidate checksum mismatch")
    names = {}
    points = []
    for change in mapping["changes"]:
        row = change["original"]
        replacement = (change["replacementName"] if change["source"]["method"] in ("reviewed-mixed-label-cleanup", "reviewed-mixed-label-alias")
                       else f"{row['name']} ({change['romanized']})")
        names.setdefault(row["name"], set()).add(replacement)
        points.append((str(row["id"]), row["latitude"], row["longitude"]))
    if pack == "TN":
        points.extend(TN_POINTS)
    elif pack == "KL":
        points.extend(KL_POINTS)
    elif pack == "KA":
        points.extend(KA_POINTS)
    elif pack == "MH":
        points.extend(MH_POINTS)
    elif pack == "GJ":
        points.extend(GJ_POINTS)
    elif pack == "PB":
        points.extend(PB_POINTS)
    elif pack == "HR":
        points.extend(HR_POINTS)
    elif pack == "WB":
        points.extend(WB_POINTS)
    elif pack == "AS":
        points.extend(AS_POINTS)
    elif pack == "HP":
        points.extend(HP_POINTS)
    elif pack == "RJ":
        points.extend(RJ_POINTS)
    elif pack == "TR":
        points.extend(TR_POINTS)
    elif pack == "JH":
        points.extend(JH_POINTS)
    elif pack == "OD":
        points.extend(OD_POINTS)
    elif pack == "AP":
        points.extend(AP_POINTS)
    elif pack == "CG":
        points.extend(CG_POINTS)
    elif pack == "UP":
        if mapping["sourceVersion"] == 4:
            points.extend(UP_V4_RETAINED_POINTS + UP_POINTS[1:])
        else:
            points.extend(UP_POINTS)
    with tempfile.TemporaryDirectory(prefix="india-name-lookup-") as tmp:
        baseline = Path(tmp) / "baseline.db"
        with gzip.open(source, "rb") as inp, baseline.open("wb") as out:
            shutil.copyfileobj(inp, out)
        for i, (label, lat, lon) in enumerate(points, 1):
            old, new = lookup(baseline, lat, lon), lookup(candidate, lat, lon)
            expected = {old}
            first = old.splitlines()[0] if old else ""
            if first.startswith("name: "):
                for spelling in names.get(first[6:], ()):
                    expected.add("name: " + spelling + old[len(first):])
            if pack == "UP" and mapping["sourceVersion"] == 4 and label == "820":
                if not new.startswith("name: बड़ा भरवांरा (Bada Bharwara)\n"):
                    raise SystemExit(f"FAIL corrected Bada Bharwara lookup:\n{new}")
            if pack in ("RJ", "HP") and label.isdigit():
                reviewed = next(c for c in mapping["changes"] if str(c["original"]["id"]) == label)
                full = f"{reviewed['original']['name']} ({reviewed['romanized']})"
                if not new.startswith("name: " + full + "\n"):
                    raise SystemExit(f"FAIL corrected {pack} lookup {label}:\n{new}")
            if pack == "TR" and label == "85":
                if not new.startswith("name: পশ্চিম কালাজরি R.F. পার্ট (Paschim Kalajari R.F. Part / West Kalajari R.F. Part)\n"):
                    raise SystemExit(f"FAIL complete Tripura label lookup:\n{new}")
            if pack == "JH" and label == "6581":
                if not new.startswith("name: گوملا (Gumla)\n"):
                    raise SystemExit(f"FAIL corrected Gumla lookup:\n{new}")
            if pack == "AP" and label == "36422":
                if not new.startswith("name: Radhakrishna Nagar రాధాకృష్ణ నగర్, Andhra Pradesh Housing Board Colony, Srikakulam, Andhra Pradesh 532001\n"):
                    raise SystemExit(f"FAIL corrected Radhakrishna Nagar lookup:\n{new}")
            outside = "resolution_method: outside_pack" in new
            if new not in expected or ("outside" in label and not outside) or ("inside" in label and outside):
                raise SystemExit(f"FAIL {label}:\nBEFORE\n{old}\nAFTER\n{new}")
            print(f"[{100*i/len(points):5.1f}%] PASS {label} ({lat}, {lon})\n{new.strip()}", flush=True)
    print(f"PASS {len(points)}/{len(points)} coordinate regressions; no data modified", flush=True)


if __name__ == "__main__":
    main()
