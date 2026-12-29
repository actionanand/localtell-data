# Final residual geometry rescan and targeted name/hierarchy review (29 December 2026)

Candidate manifest SHA-256: `c3cfc98f038ff4a02ac316f72e2403c7f0bfb426a19afbe0bf93e66381d73a7a`.
Published predecessor manifest: `95216df87b46797c7077c2d34149d834e9c886a1ec2ac1eb43937d8b8edae9ab`.

The user's fresh WSL scan checked all 36 archives against the candidate manifest with
polygon topology validation enabled. Screening summary SHA-256:
`c604177d95638627593195b27cf79fea8d9734ea318c4270c7f270a1398a8584`.
Display-script report SHA-256:
`42d1d055dec7754da0a2afcc8f2262d5597d7b8adcefb3d28ee03c5cfe67c708`.
Both reports identify the same candidate manifest. They are local read-only QA
reports; the cumulative candidate is not published by this step.

| Metric | Predecessor | Candidate |
|---|---:|---:|
| Place records | 313691 | 313608 |
| Geometry rows | 13355 | 13445 |
| Invalid rings / geometry findings | 75 | 0 |
| Coincident settlement groups | 55 | 8 |
| Name review rows | 201 | 201 |
| Hierarchy review rows | 570 | 534 |
| Coverage review rows | 3628 | 3628 |

No pack failed, no geometry flag or foreign-key violation remains in the fresh
screen, and all 313608 rows and 36 manifest pack names passed the exact
Han/Bopomofo scan. These checks do not certify geographic extent or the origin
of every Latin-transcribed name. The retained eight coincident groups are not
automatically duplicates. 19 pack entries are updated in the candidate, 17
unchanged. See preceding staging documents for ring-specific evidence and
lookup checks.

## Remaining focused review

Do not start another nationwide database scan merely to export the existing
screening results. `scripts/export_india_targeted_evidence.py` checks the
manifest SHA, pack versions/hashes and counts, and exports existing 735 name
or hierarchy candidate rows, five administrative outside-state coverage
exceptions, and eight coincident coordinate groups. It does not modify any DB.
Coverage-only absence of a stored district/circle geometry is not proof of
incorrect hierarchy; review indicated exceptions separately from future coverage
expansion.

Prior baseline name candidate evidence has identical per-pack reason counts to
the final summary. Candidate reasons are not proof of errors. In particular,
the 26 possible foreign-label triggers in AP/OD/TS are Latin-script names
beginning with “China”. They must be checked against Indian locality records
rather than automatically changed. The Ministry of Jal Shakti's JJM scheme
30209800 uses “China Ravipadu” and Chinaravipadu in Prakasam:
https://ejalshakti.gov.in/JJM/JJMReports/profiles/schemeProfile.aspx?SchemeId=UuewvanIIhCqKVfrFgokBg%3D%3D .
The Ministry of Housing and Urban Affairs planning-area document lists
China Dornala (590601) and China Ravipadu (591087):
https://pmay-urban.gov.in/uploads/planning-developments/62c55024d6bcd-Planning%20Areas_.pdf .
These sources establish that the spelling can be legitimate, not that every
candidate has been geographically verified. Check exact place identity and
district against LGD/Census and OSM before a disposition.

Triage whitespace/control characters separately from substantive names, numeric
or generic settlement descriptors, postal/address labels, legacy administrative
names and the WB Dahagram name candidate. Retain officially corroborated names;
do not infer a correction from a spelling variant. For hierarchy, distinguish
invalid metadata and known legitimate overlapping polygons from true
misassignment; use authoritative hierarchy and geographic evidence. Any
uncorroborated finding stays unchanged or is documented as unresolved.
