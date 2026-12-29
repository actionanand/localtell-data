# India targeted tehsil display aliases — 29 Dec 2026

## Baseline and scope

The successful cumulative membership candidate manifest is
`36fb2f1e218a7c345a1b9818d956a3e432197ef39ec754c4fabdfe463dc2f618`.
Its QA and change-list hashes have been verified. It corrected 37 records
(30 memberships, 5 administrative representative coordinates, 2 spelling
corrections) across 9 packs, without removing any place, changing any
settlement coordinate or editing any ring or RTree entry. Across the
cumulative unpublished bundle 28 packs have changed.

The new stage pins the actual candidate, QA, changes, dispositions and
original targeted evidence. It copies the other 27 changed archives
unchanged and verifies all 36 archive checksums from the cumulative
manifest. It edits only exact reviewed UP rows. There is no upload.

## Official district administration display aliases

| District | Old LGD and OSM alias | LGD code | Stored owner ID | Rows | Display |
|---|---|---|---:|---:|---|
| Prayagraj | Allahabad | 890 | 5578 | 35 | Sadar |
| Ayodhya | Faizabad | 905 | 5540 | 28 | Sadar |

Both official district tehsil directories use Sadar. Prayagraj's official
village roster heading is Prayagraj (Sadar); it includes Rawatpur Census code
161813, identical to the pinned LGD roster and stored regional village
(ID 4743). Ayodhya's official directory lists Sadar among its five tehsils.
The historical central government Ayodhya Act describes Faizabad Sadar,
and a 2025 High Court order identifies Amsin in Sadar, Ayodhya. The exact
Amsin village (stored ID 2537, LGD 166580) is also in the pinned Faizabad
LGD tehsil roster. This supports the administrative display identities
rather than asserting that an LGD code or a geographic boundary changed.

All 63 rows have the same stored administrative owner and the same
historical reference subdistrict code in the pinned review. Require the
exact entire scoped alias inventory from the current candidate. Rename only
the `name` of the two level-6 administrative owner rows and the
`sub_district` field of all 63. Use the exact official directory label
Sadar, with the existing district field to disambiguate.

This is a user-facing display normalization, not a declaration of a
legally notified tehsil rename. The newer LGD village snapshot still uses
Allahabad/Faizabad. Preserve those aliases in the evidence documentation.
The Faizabad **city** (ID 185), Ayodhya city and every other genuine locality
name remain unchanged. Do not apply a global find-and-replace.

## Affirmative retention decisions, no edits

* MH ID 14260: Ahmednagar is a distinct genuine village in Katol, Nagpur
  (LGD 535050), not the city or district renamed Ahilyanagar. Keep the name.
* KL ID 1197: Kakkur Panchayat explicitly uses the locality name 11/4 in
  describing a route to Pukkunnu Mala. The stored name matches the surveyed
  OSM node 2854008109, including Malayalam alias. Preserve the label; a
  numeric name alone is not grounds for a fallback or deletion.

## Other uncertain names and remaining review

The prior targeted review identified four AP hamlets with opaque six-character
suffixes, AP Gudlavalleru hamlet 32, GJ town relation named 15882, and nine
numeric Kerala localities. Kakkur 11/4 is affirmatively retained; 14 uncertain
labels remain in the explicit separate review. Do not automatically remove
the suffixes solely because their syntax resembles an address code. Secondary
Cherukumallu school/village directories corroborate the short name but do not
prove the exact opaque suffix origin; retain until stronger source evidence.
The Gujarat relation is near Vrujdham but proximity does not establish a
matching identity. Preserve source geometry and do not substitute that
neighboring name. Other Kerala numeric names may be genuine local usage.

Other hierarchy disagreements, missing Delhi subdistricts, administrative
role flags and distinct coincident coordinates are not resolved merely by
normalizing the Sadar alias. Preserve the previous disposition report with
appended review decisions and do not treat arbitrary screening counts as
proven defects. No complete independent authoritative geometry inventory
for all current subdistricts has been established.

## References

* https://prayagraj.nic.in/tehsil/
* https://prayagraj.nic.in/allahabad-sadar/ (Rawatpur 161813)
* https://ayodhya.nic.in/tehsil/
* https://www.mha.gov.in/sites/default/files/2022-09/Ayodhya_Act1993_1%5B1%5D.pdf#page=5
* https://elegalix.allahabadhighcourt.in/elegalix/WebDownloadOriginalHCJudgmentDocument.do?translatedJudgmentID=20276
* https://lgdirectory.gov.in/downloadDirectory.do
* https://github.com/vanga/india-local-government-directory/tree/d43ab199f27e472f64f88d291a7cf9511aa899ed/data
  (pinned snapshot from May 2026)
* https://kakkurpanchayat.lsgkerala.gov.in/en/node/30
* https://educonnectin.com/schools/andhra-pradesh/alluri-sitharama-raju/darakonda/govt-ps-tw-cherukumallu
  (secondary corroboration only, no change authorized)
* https://mapcarta.com/N13180554182 (OSM derivative, not independent spatial identity
  evidence; no name substitution authorized)

## Safety

Run unit tests and complete logical comparison of every table, including
RTree shadow tables. Require all 63 lookup winners and intended display
fields to match before/after expectations; schema and gzip validations.
No new pack version increment if UP was already updated in this cumulative
batch. Candidate stays review-only, not published and not publication-ready.
Repeat the nationwide automated structural/display-script rescan after
staging, then inspect only the remaining actionable evidence.
