# Priority boundary source follow-up (29 December 2026)

The verified Narbal/ward candidate (manifest SHA-256
`c99cea794893aa5d7fe7fcf3a97974299c5a14c8dafb197128e30fba8808aee6`)
has six corroborated Narbal membership corrections and one Kerala civic
representative correction. It is cumulative, unpublished, and supersedes
the previous local-authority candidate. All seven changes preserved
settlement coordinates, names, geometry and RTree.

The next read-only review pins that exact candidate, its QA report, the
eight-owner follow-up, the previous published manifest and the SOI reference.
It loads only JK, RJ, MH and KA. It retrieves five exact OSM source IDs:
Narbal closed way, Beerwah relation, Rajsamand relation, Beawar relation
and Belagavi Taluk relation, including complete member way geometry.
No partial relation or repaired source polygon is treated as authority.

- JK: the official Budgam district tehsil roster at
  https://budgam.nic.in/tehsil/ recognizes both Narbal and Beerwah.
  Compare complete source overlap with the stored 19.045788599 km²
  overlap and the 37 affected representative points. Do not clip either
  genuine tehsil just to remove the flag.
- RJ: compare the two full district relations with the stored
  140.4858234 km² overlap and 46 affected representative points. Previously
  corrected membership and 22 unresolved historical Bhim records remain
  distinct from geometric evidence.
- MH/KA: https://belagavi.nic.in/en/tehsil/ identifies Belagavi as a
  Karnataka taluk. Compare MH ID 34191 and KA ID 25402, their precise
  ring multisets, complete source relation, SOI coverage, all affected
  MH representative points, and alternative MH level-6 coverage. A
  duplicate administrative representation is not a duplicate settlement.
  Do not remove either copy until the counterpart and all retained
  geographic/lookup behavior have been reviewed.
- JK Hospital Premisis and UP Security Men Path Way / 16th Park View(GYC)
  remain preserved. A closed source polygon, source tags or a suspicious
  label alone do not establish an invalid place.

The script records full source responses and SHA-256 hashes, and reports
missing or invalid relation assembly as a source error rather than absence.
It writes only review artifacts and temporary decompressed copies. It
does not repair, clip, delete, publish, or authorize any database change.
A current OSM overlap may still be an administrative-vintage disagreement;
official membership and surveyed boundary geometry are different evidence.
