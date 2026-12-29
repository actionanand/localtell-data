# Residual source name decisions — 2026-12-29

## Inputs and scope

The Sadar candidate manifest SHA-256 is
`bffb59745051995d17fe9f2a3860622da13a997a2331da4603fd65629d47d9aa`.
The read-only source review SHA-256 is
`1f4a32f01594c3ec1d369451aa01f11e3a44952226e39a038d834e741a7ca6ce`.
All 14 exact OSM object histories were retrieved without source errors.
The source-review evidence extract for the 14 names and summary is in
[IN-remaining-source-name-evidence.json](reviews/IN-remaining-source-name-evidence.json).
It is a test fixture, not a replacement for the full pinned report. The
prior nationwide scan yielded 579 review rows; a flag is not proof of a
defect. This stage permits only four AP name edits.

## Confirmed display-name changes

| Place ID | Before | After | Basis |
|---|---|---|---|
| AP/6942 | Katti Vandlapalle ef8g8j | Kattravadlapalle | Exact historic OSM node 5426230688, version 2, same hamlet and coordinate |
| AP/21734 | 32 | Koderuvarlpalem | Exact historic OSM node 5630888317, version 1, same hamlet and coordinate |
| AP/35883 | Yerrappa Garipalle 8tkh00 | Yerrappa Garipalle | Same source node 13556290269; independent same-mandal village-directory spelling corroborates the native name |
| AP/35984 | Cherukumallu 8ke1a3 | Cherukumallu | Same source node 13577068545; independent same-mandal village and school-directory records corroborate the native name |

The first two restore the exact earlier source spelling; they do not
establish the current official spelling. The latter two preserve the
existing native prefix while dropping an uncorroborated opaque suffix.
The suffixes are not proven to be Mappls codes. The two corroborating
directory sources are secondary, not primary government name orders.

Source references:

- https://api.openstreetmap.org/api/0.6/node/5426230688/history.json
- https://api.openstreetmap.org/api/0.6/node/5630888317/history.json
- https://api.openstreetmap.org/api/0.6/node/13556290269/history.json
- https://api.openstreetmap.org/api/0.6/node/13577068545/history.json
- https://www.onefivenine.com/india/villages/Cuddapah/T.Sundupalle/Yerrappagaripalle
- https://www.onefivenine.com/india/villages/Alluri-Sitharama-Raju/Gudem-Kotha-Veedhi/Cherukumallu
- https://educonnectin.com/schools/andhra-pradesh/alluri-sitharama-raju/darakonda/govt-ps-tw-cherukumallu
- https://www.schoolsworld.in/schools/showschoolsinarea.php?block_name=G.K.VEEDHI&district_code=2813

## Preserved labels and further evidence needs

- AP/35793 Yatavatala Agraharam bxjrnl: only one known exact source
  version, no independent native-name confirmation. Keep the entire
  label until further identity evidence exists.
- GJ/3748 15882: relation 23133394 with numeric name in prior and current
  history; an owned polygon. Do not remove or rename to a nearby
  settlement without a matching polygon identity.
- KL/1051, 1195, 1196, 1198, 1199, 1200, 1201, 1202: eight longstanding
  numbered locality names; exact source histories date from 2014.
  Retain all. KL/1199 (7/6) and KL/1201 (8/2) also have independent
  government evidence; the other six retain historical names pending
  individual independent corroboration. No assumption that a numeric
  label means an invalid place.
- Government references: https://www.celsgd.kerala.gov.in/celsgd/pdf/go20200318_25886.pdf#page=22,
  https://prd.kerala.gov.in/en/node/342255,
  https://akshaya.kerala.gov.in/centers/2456/akshaya-centre-chelannur82-kozhikode?page=2

## Rajasthan legacy Bhim membership

22 Bhim-labelled settlements in Beawar remain. Some roster variants are
supported by the Rajasthan election map (e.g. Peepli ka wadiya, Hathoon,
Phatta khera, Jaitpura, Nayagaon / Nayagaon(Saroth)), but name similarity
alone does not prove identical settlement coordinates/current tehsil.
Do not merge the two Nayagaon locations or assign to a new tehsil from
nearest-neighbour similarity. The old Census, current LGD roster and
targeted village-boundary membership are required to corroborate
the identity; a boundary with an old administrative release date may
not prove current membership by itself.

References:
- https://election.rajasthan.gov.in/AC_MAPS/AC173.pdf#page=1
- https://censusindia.gov.in/nada/index.php/catalog/1044/download/3190/DH_2011_0825_PART_A_DCHB_RAJSAMAND.pdf
- https://lgdirectory.gov.in/downloadDirectory.do
- https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data
- https://github.com/ramSeraph/indian_admin_boundaries/releases/tag/villages
  (potential village-boundary reference; not yet obtained or compared)
- https://mapservice.gov.in/gismapservice/rest/services/BharatMapService/Village_Boundary/MapServer/0
  (potential direct source; not yet obtained or compared)

## Safety gates and staging

The script requires the full reviewed report and pinned predecessor,
candidate, dispositions and remaining-name report. All 36 source
archives are checksum-verified. Only AP is edited at this step; other
candidate archives are carried forward byte-for-byte. No extra version
increment if AP is already updated in the unpublished bundle. Exact
source rows and historical nodes are verified before staging.
All tables, schema, settlement coordinates, RTree and polygon data remain
unchanged apart from the four approved name fields and the pack metadata
version if required. The existing staging helper checks geographic
validator, gzip round trip and real lookup output/winning ID at each
edited coordinate. The output directory must be fresh and is finalized
only after successful validation. No release is published.

Tests: five local regressions, including actual reviewed identity
fixture, wrong-coordinate and wrong-history rejection, and a synthetic
SQLite name-only staging/lookup test. Full production archive staging,
rescan and post-publication checks must run in the user's WSL workspace.

Remaining geographic-reference conflicts, 281 owner-role flags, other
hierarchy and unresolved coverage/reference questions are not automatically
errors or resolved by this name stage. Maintain their evidence ledger.
