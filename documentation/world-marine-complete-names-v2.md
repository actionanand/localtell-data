# Worldwide marine map: complete Tamil and Sanskrit labels

**Review-only. No release or live catalog activation.** This supersedes the
partial language candidates in [world-marine-split-v2.md](world-marine-split-v2.md).
The app versionName is planned as 1.0.42; Android validation is a separate gate.

| Asset | Version | Represented names | Download bytes |
|---|---:|---:|---:|
| English base (LTW2 geometry and labels) | 2 | 253 | 315,622 |
| Tamil sidecar (JSON) | 2 | 253 | 18,056 |
| Sanskrit sidecar (JSON) | 2 | 253 | 19,419 |
| Bundled generic detector (LTW1) | 1 | 0 | 271,492 |

The sidecars carry stable IDs and strings, not geometry. Installing Tamil
requires the same English base plus 18,056 bytes; Sanskrit the same base plus
19,419 bytes. The base is downloaded once. Tamil and Sanskrit scripts may use
more UTF-8 bytes per letter than English; that does not require a larger
sidecar than the entire geometry-bearing English base.

All 253 English IDs are covered in both languages (150 new Tamil labels,
216 new Sanskrit labels, 28/10 previous labels corrected). The source
inventory included 266 eligible marine names, but 13 have no independent
represented geometry in this conservative mask. No geometry or labels were
invented for those areas. Unnamed water still uses the localized generic
status. All 16,172,489 positive water cells, the base and the bundled detector
are byte-for-byte unchanged. The 38 coordinate witnesses are retained.

## Language policy

The row-level source is [full-name-labels-v2.tsv](../config/marine/full-name-labels-v2.tsv).
Use attested Sanskrit names where supported. For example NCERT's
[Sanskrit geography text](https://www.ncert.nic.in/textbook/pdf/fskes102.pdf)
uses हिन्दमहासागरः and वङ्गोपसागरः; an attested root with a directional
qualifier is marked separately from exact modern attestation. Foreign
proper names use pronunciation-preserving transliteration, explicit halants
where required, and Sanskrit maritime terminology, not Hindi schwa deletion.
Examples: हड्सन्-उपसागरः and ब्रिस्टल्-समुद्रमार्गः. The Tamil strings use
Tamil-script phonetic approximations and maritime terminology, including
Grantha-derived Tamil letters when useful for foreign sounds. No Latin letters
or other-script qualifiers are allowed. All text is NFC normalized.

This is complete **structural coverage**, not proof that every foreign-name
pronunciation has been independently verified by a native-language expert.
Five Sanskrit rows have recorded modern attestations, four use attested roots
with added directional qualifiers, and 244 are phonetic/descriptive or retained
drafts. Tamil has 178 new/corrected and 75 retained candidates. The audit
bundle includes the previous spelling, current label and per-row status.
Native linguistic review and accurate pronunciation remain publication gates.

## Verification in WSL2

Run from the data repository, after extracting the reviewed zip into
`$HOME/localtell-world-marine-complete-names-v2`:

```bash
BUNDLE="$HOME/localtell-world-marine-complete-names-v2"
(cd "$BUNDLE" && sha256sum -c SHA256SUMS)
python3 scripts/marine/verify_complete_marine_names.py --candidate "$BUNDLE/candidate"
```

The portable verifier uses only Python's standard library and checks the exact
pinned base/detector, ID coverage, scripts, hashes, sidecar metadata and reviewed
labels. It does not rerasterize geometry. The full GDAL/Shapely verifier
compares serialized geometry to the reviewed v1 cells:

```bash
conda create -n localtell-marine-review -c conda-forge python=3.11 gdal numpy shapely -y
conda run -n localtell-marine-review python scripts/marine/verify_split_marine.py \
  --prior "$HOME/localtell-world-marine-review-v1/candidate" \
  --candidate "$BUNDLE/candidate"
```

The old `ModuleNotFoundError: No module named 'osgeo'` means the GDAL Python
binding is missing in that environment. It does not mean the map is corrupt.

See [manifest](reviews/world-marine-complete-names-v2-manifest.json),
[review report](reviews/world-marine-complete-names-v2-report.json),
and [coordinate witnesses](reviews/world-marine-complete-names-v2-witnesses.json).
Publication must use the exact reviewed bytes and a separate activation step,
after Android and linguistic review; do not publish partial sidecars.
