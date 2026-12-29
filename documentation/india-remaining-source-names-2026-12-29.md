# India: post-Sadar review of remaining name and hierarchy evidence (29 December 2026)

This is a read-only follow-up to the unpublished cumulative candidate
`bffb59745051995d17fe9f2a3860622da13a997a2331da4603fd65629d47d9aa`.
The attached post-Sadar scan reported 36/36 packs, 313,608 places,
zero invalid polygon flags, zero Han/Bopomofo flags, zero outside-state
representative exceptions, 579 distinct targeted rows (50 name, 529
hierarchy) and eight coincident groups. Coverage gaps, reference disagreement,
and distinct roles are not proven data errors. No deletion is authorized here.

## Name dispositions

- 26 possible foreign-label flags are previously reviewed local Indian names
  (including Telugu China/Chinna spellings); their mere character sequence
  does not identify China. Ten local Karnataka camp names and distinct
  Indian names previously reviewed are not automatic rename candidates.
- The earlier Sadar stage resolved the UP tehsil display aliases and retained
  the separate Faizabad city record. It confirmed Kakkur 11/4 from
  [Kakkur Panchayat](https://kakkurpanchayat.lsgkerala.gov.in/en/node/30).
- Four AP suffixes remain outside the whitespace flag after formatting:
  Katti Vandlapalle ef8g8j, Yatavatala Agraharam bxjrnl, Yerrappa Garipalle
  8tkh00, Cherukumallu 8ke1a3. The
  [Mappls developer documentation](https://developer.mappls.com/mappls-apps/mappls-app/)
  describes six-character digital addresses; format resemblance does not prove
  these exact codes are addresses or authorize stripping them. Source history
  must distinguish a past same-coordinate name from a moved or unrelated object.
- AP 21734 (32) and GJ 3748 (15882) are not confirmed valid settlement names.
  The latter is an OSM relation, not a point, so a nearby named node does
  not demonstrate its identity; keep both pending evidence.
- KL 1199 (7/6): exact surveyed OSM node 2854008111. The
  [Kerala LSGD road order, p.22, item 190](https://www.celsgd.kerala.gov.in/celsgd/pdf/go20200318_25886.pdf#page=22)
  uses 7/6 in Chelannur, independently corroborated by the
  [state I&PRD road opening notice](https://prd.kerala.gov.in/en/node/342255).
  Preserve this legitimate numbered locality.
- KL 1201 (8/2): exact surveyed OSM node 2854008113. The
  [Kerala Akshaya government centre directory](https://akshaya.kerala.gov.in/centers/2456/akshaya-centre-chelannur82-kozhikode?page=2)
  identifies Chelannur 8/2. Preserve the local name.
- KL 1051 (54): the [Motor Vehicles Department Wayanad route agenda, p.13](https://mvd.kerala.gov.in/sites/default/files/News_attachments/Agenda%20of%20RTA%20Wayanad%20dtd12_07_2023.pdf#page=13)
  contains Thazhe 54, but does not independently identify the exact stored
  point; this is corroboration of regional numbered naming only. Other
  Kozhikode numeric labels have exact OSM survey entries from May 2014;
  retain them until independent evidence resolves exact identity.

## Narrow source review

`scripts/review_india_remaining_source_names.py` verifies the pinned
manifest, QA, report, disposition, original reference and LGD source hashes.
It opens only AP/GJ/KL/RJ candidate archives read-only and compares current
screened rows. It requests only 14 specific existing OSM element histories,
using the documented [OSM API](https://wiki.openstreetmap.org/wiki/API_v0.6).
Source requests use verified TLS and report failures; current source absence
does not invalidate a previous source. History is evidence, not authority
to memorialize a past spelling or infer a renamed feature. The relation
history is not a geometric identity comparison. The response digest and
selected name/position/version evidence are recorded; no private user
information is needed.

For 22 residual Rajasthan records with Beawar district and historical Bhim
Tehsil membership, review the pinned May 2026 LGD roster and historical
[Census Rajsamand handbook](https://censusindia.gov.in/nada/index.php/catalog/1044/download/3190/DH_2011_0825_PART_A_DCHB_RAJSAMAND.pdf)
village codes 96394–96429. Export the exact roster, ranked normalized
spelling variants and nearest current Beawar settlements. Spelling likeness
(e.g. Ghora Khera Ka Pura versus Ghorakhera Ka Pura) and proximity are
candidate evidence only, never proof of a unique village. Do not merge the
two Nayagaon records or change hamlet parent membership without identity
confirmation. No automatic modifications or deletions.

The full residual flag ledger retains prior dispositions, new scan flags,
and coincidence evidence; it does not equate a preliminary source-role
classification with a verified current administrative boundary.
The 281 admin-level/role flags and remaining valid polygon overlaps require
separate evidence if a change is proposed, not bulk deletions or fabricated
hierarchy assignments. The latest candidate's geometry validity does not
prove all boundaries are geographically authoritative.

This review does not publish the candidate. Once proposals are corroborated,
stage exact field-only changes, run regressions, preserve the existing
geometry and settlement coordinates, and compare the live baseline
before any separately approved release.
