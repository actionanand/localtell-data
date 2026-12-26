# Arunachal Pradesh — administrative-area fallback coordinate register

**Published checkpoint (27 December 2026):** AR v5 is live in the existing [`cell-data-v3` release](https://github.com/actionanand/localtell-data/releases/tag/cell-data-v3). The maintainer verified the downloaded archive and manifest against the WSL2 candidate. The original AR v3 archive and pre-release manifest are retained in the [v3 backup release](https://github.com/actionanand/localtell-data/releases/tag/india-ar-baseline-v3). Version 4 was a local intermediate only. Device smoke testing and outstanding source-rights verification have not been independently confirmed. All 205 unresolved identities remain in the research ledger.

This register lists **all 173** remaining administrative-area display fallbacks across **21** districts. These are the original LocalTell place coordinates in decimal degrees (WGS84, EPSG:4326; latitude first, longitude second), not new coordinates from reference datasets, not administrative centroids, and not verified village or hamlet names. The stored district and level-6 administrative circle names were obtained by unique matching polygon containment. The label deliberately says `Administrative area: …` because no sufficiently corroborated specific settlement identity was established. The original coordinate, ID, place type and geography remain unchanged.

| Candidate display classification | Records |
| --- | ---: |
| Ordinary named records (not universally field-verified) | 2,581 |
| Approximate nearby labels (identity unresolved) | 32 |
| Administrative area fallback (identity unresolved) | 173 |
| Locality name unavailable | 0 |
| **Total** | **2,786** |

The 205 original unresolved settlement identities are preserved: 173 area fallbacks plus 32 approximate labels. All 176 newly relabeled placeholders return their own row at the stored coordinates; all 2,563 settlement coordinate regression checks passed. A correct area label does not establish the correct original settlement identity. These results are not a guarantee of exact settlement results at arbitrary coordinates.

## Evidence and reproducibility

- [Machine-readable CSV register](reviews/IN-AR-administrative-area-fallbacks.csv) (all 173 rows, original coordinates, state/district/circle boundary IDs, display label, decision and reason).
- [Full placeholder evidence and decision mapping](reviews/IN-AR-placeholder-label-review.json) (176 prior placeholders, including the 3 newly approximate labels, with per-record nearby-source evidence).
- [Validated candidate report](reviews/IN-AR-placeholder-label-candidate.json).
- [Original unresolved identity ledger](reviews/IN-AR-v3-pending-review.json) — retain all 205 rows for future verification.
- [Sources, downloads and review method](localtell-arunachal-data-sources.md).
- [Geographic enrichment history](localtell-arunachal-geographic-enrichment.md) and [name correction history](localtell-arunachal-name-review.md).

Pinned mapping SHA-256: `4b50695c2a9bc7810191d09d50d8c288288f55679f0b4931b4abdec20bdf2468`. Candidate logical SHA-256: `4857ee67400f3e9ef1b6aad544143105af6726efa858e53b1b0fe8697d0deada`. The Markdown table and CSV were generated from the mapping and verified against the actual 2,786-place candidate database. District and circle names are preserved exactly as stored.

## District summary

| District | Fallback records |
| --- | ---: |
| Anjaw district | 6 |
| Bichom | 4 |
| Dibang Valley | 48 |
| East Kameng | 2 |
| East Siang | 1 |
| Kamle | 6 |
| Keyi Panyor | 4 |
| Kra Daadi | 3 |
| Kurung Kumey | 4 |
| Lepa Rada | 2 |
| Lower Dibang Valley | 22 |
| Lower Siang | 1 |
| Pakke-Kessang | 2 |
| Papum Pare | 4 |
| Shi Yomi | 11 |
| Siang | 2 |
| Tawang district | 9 |
| Upper Siang | 6 |
| Upper Subansiri | 14 |
| West Kameng | 20 |
| West Siang | 2 |
| **Total** | **173** |

## Complete coordinate list

Every listed ID has status **administrative area — exact identity unresolved**. The display label is `Administrative area: ` followed by the circle shown in the table. Boundary IDs refer to LocalTell database records (not official LGD codes).

### Anjaw district (6)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 2081 | 28.3913154 | 96.4714398 | Chaglagam Circle | 2360 | 2527 |
| 1588 | 28.0669816 | 96.5559722 | Hayuliang Circle | 2360 | 2526 |
| 1888 | 28.2042803 | 97.2761428 | Kibithu Circle | 2360 | 2523 |
| 2083 | 28.2387677 | 96.9159746 | Kibithu Circle | 2360 | 2523 |
| 2084 | 28.3094702 | 96.9651831 | Kibithu Circle | 2360 | 2523 |
| 2085 | 28.1589158 | 97.1798713 | Walong Circle | 2360 | 2522 |

### Bichom (4)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1914 | 27.6185487 | 92.5070317 | Nafra EAC | 2560 | 2384 |
| 1915 | 27.6267482 | 92.4804203 | Nafra EAC | 2560 | 2384 |
| 1916 | 27.6657806 | 92.4765134 | Nafra EAC | 2560 | 2384 |
| 1918 | 27.6004792 | 92.4423151 | Nafra EAC | 2560 | 2384 |

### Dibang Valley (48)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1946 | 28.5419715 | 95.6963726 | Anelih | 2353 | 2507 |
| 1947 | 28.4439389 | 95.8375644 | Anelih | 2353 | 2507 |
| 1965 | 28.5207496 | 95.8110086 | Anelih | 2353 | 2507 |
| 2064 | 28.5330696 | 95.7615088 | Anelih | 2353 | 2507 |
| 2065 | 28.5076775 | 95.7779902 | Anelih | 2353 | 2507 |
| 1815 | 29.0043871 | 95.9701987 | Anini Circle | 2353 | 2509 |
| 1817 | 29.0685 | 96.0265797 | Anini Circle | 2353 | 2509 |
| 1963 | 28.7063614 | 95.8502835 | Anini Circle | 2353 | 2509 |
| 1967 | 28.6627343 | 95.8453398 | Anini Circle | 2353 | 2509 |
| 1968 | 28.6872919 | 95.8365364 | Anini Circle | 2353 | 2509 |
| 1976 | 29.1965231 | 96.1405294 | Anini Circle | 2353 | 2509 |
| 1982 | 28.8718788 | 96.0214046 | Anini Circle | 2353 | 2509 |
| 1983 | 28.8902804 | 96.0561068 | Anini Circle | 2353 | 2509 |
| 19 | 28.763645 | 96.2347403 | Etalin Circle | 2353 | 2508 |
| 1808 | 28.8020118 | 96.3169181 | Etalin Circle | 2353 | 2508 |
| 1809 | 28.7939785 | 96.3096617 | Etalin Circle | 2353 | 2508 |
| 1810 | 28.6587596 | 96.0107761 | Etalin Circle | 2353 | 2508 |
| 1966 | 28.6146814 | 95.8596497 | Etalin Circle | 2353 | 2508 |
| 1980 | 28.6523051 | 96.223737 | Etalin Circle | 2353 | 2508 |
| 1981 | 28.6863086 | 96.3218815 | Etalin Circle | 2353 | 2508 |
| 2002 | 28.9426222 | 96.2784103 | Etalin Circle | 2353 | 2508 |
| 2010 | 28.6608633 | 96.2010682 | Etalin Circle | 2353 | 2508 |
| 2024 | 28.7520504 | 96.2177026 | Etalin Circle | 2353 | 2508 |
| 2077 | 29.0691062 | 96.26637 | Etalin Circle | 2353 | 2508 |
| 2078 | 29.0843093 | 96.3087553 | Etalin Circle | 2353 | 2508 |
| 2079 | 28.6329344 | 96.1410942 | Etalin Circle | 2353 | 2508 |
| 2080 | 28.5694025 | 96.3143625 | Etalin Circle | 2353 | 2508 |
| 1646 | 28.3384305 | 95.774974 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1818 | 28.4434281 | 95.8489637 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1821 | 28.4499048 | 95.8843525 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1834 | 28.3999761 | 95.6875375 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1948 | 28.4188397 | 95.8062099 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1949 | 28.4494308 | 95.7063273 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1950 | 28.3695357 | 95.7219808 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1951 | 28.4052162 | 95.8003114 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1961 | 28.4445432 | 95.7232354 | Kronli (Arzoo circle) | 2353 | 2506 |
| 1962 | 28.4381437 | 95.7679441 | Kronli (Arzoo circle) | 2353 | 2506 |
| 2021 | 28.4064873 | 95.7902209 | Kronli (Arzoo circle) | 2353 | 2506 |
| 2066 | 28.323265 | 95.777293 | Kronli (Arzoo circle) | 2353 | 2506 |
| 2067 | 28.4126328 | 95.806517 | Kronli (Arzoo circle) | 2353 | 2506 |
| 361 | 28.9650963 | 95.7801859 | Mipi Circle | 2353 | 2510 |
| 1970 | 28.9947721 | 95.7460239 | Mipi Circle | 2353 | 2510 |
| 1971 | 29.0026336 | 95.7407894 | Mipi Circle | 2353 | 2510 |
| 1972 | 29.0294471 | 95.6717427 | Mipi Circle | 2353 | 2510 |
| 1973 | 28.9852541 | 95.7753254 | Mipi Circle | 2353 | 2510 |
| 1974 | 29.0999144 | 95.8557189 | Mipi Circle | 2353 | 2510 |
| 1975 | 29.1889399 | 95.8891619 | Mipi Circle | 2353 | 2510 |
| 2068 | 28.969286 | 95.8108639 | Mipi Circle | 2353 | 2510 |

### East Kameng (2)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1710 | 27.743838 | 93.1675301 | Chayangtajo ADC | 2345 | 2404 |
| 1887 | 27.4515547 | 93.0911371 | Pipu Dipu Circle | 2345 | 2403 |

### East Siang (1)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1913 | 28.2113619 | 95.5323918 | Mebo ADC | 2350 | 2493 |

### Kamle (6)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1880 | 27.7320287 | 93.9910861 | Kamporijo Circle | 2368 | 2436 |
| 2039 | 27.7604584 | 94.0094288 | Kamporijo Circle | 2368 | 2436 |
| 2040 | 27.8282873 | 93.9619643 | Kamporijo Circle | 2368 | 2436 |
| 1852 | 27.7680667 | 94.191132 | Raga ADC | 2368 | 2433 |
| 1853 | 27.6769827 | 94.1430342 | Raga ADC | 2368 | 2433 |
| 1854 | 27.6607222 | 94.136602 | Raga ADC | 2368 | 2433 |

### Keyi Panyor (4)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 2037 | 27.5380529 | 93.753123 | Yachuli ADC | 2561 | 2429 |
| 1793 | 27.4442477 | 93.754559 | Yazali Circle | 2561 | 2430 |
| 1794 | 27.4570531 | 93.8011372 | Yazali Circle | 2561 | 2430 |
| 2091 | 27.4376055 | 93.6509357 | Yazali Circle | 2561 | 2430 |

### Kra Daadi (3)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 2041 | 27.8524165 | 93.8510162 | Chambang Circle | 2369 | 2439 |
| 1882 | 27.8136981 | 93.9013129 | Gangte Circle | 2369 | 2438 |
| 2036 | 27.7219619 | 93.6745322 | Palin Circle | 2369 | 2477 |

### Kurung Kumey (4)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 849 | 28.2527238 | 93.1722369 | Damin Circle | 2357 | 2410 |
| 1701 | 28.3157699 | 93.1149698 | Damin Circle | 2357 | 2410 |
| 1708 | 28.2209256 | 93.1980907 | Damin Circle | 2357 | 2410 |
| 1786 | 27.8886329 | 93.2980263 | Koloriang HQ | 2357 | 2406 |

### Lepa Rada (2)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1985 | 28.0309046 | 94.6796232 | Basar ADC | 2365 | 2475 |
| 1859 | 27.8337206 | 94.8016783 | Daring Circle | 2365 | 2476 |

### Lower Dibang Valley (22)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1952 | 28.342279 | 95.487723 | Dambuk ADC | 2362 | 2516 |
| 1953 | 28.3532088 | 95.4738217 | Dambuk ADC | 2362 | 2516 |
| 1954 | 28.3763573 | 95.4487128 | Dambuk ADC | 2362 | 2516 |
| 1955 | 28.4585808 | 95.4907453 | Dambuk ADC | 2362 | 2516 |
| 1956 | 28.4180173 | 95.5215946 | Dambuk ADC | 2362 | 2516 |
| 1957 | 28.3881151 | 95.4159389 | Dambuk ADC | 2362 | 2516 |
| 1958 | 28.4385423 | 95.5175708 | Dambuk ADC | 2362 | 2516 |
| 1959 | 28.3184656 | 95.6139865 | Dambuk ADC | 2362 | 2516 |
| 1960 | 28.3114129 | 95.6156363 | Dambuk ADC | 2362 | 2516 |
| 1984 | 28.3621882 | 95.4827982 | Dambuk ADC | 2362 | 2516 |
| 2060 | 28.3710845 | 95.4592077 | Dambuk ADC | 2362 | 2516 |
| 2061 | 28.4029503 | 95.5091695 | Dambuk ADC | 2362 | 2516 |
| 2062 | 28.4532503 | 95.5053235 | Dambuk ADC | 2362 | 2516 |
| 2063 | 28.3498027 | 95.4863248 | Dambuk ADC | 2362 | 2516 |
| 1977 | 28.2822374 | 96.0953096 | Desali Circle | 2362 | 2512 |
| 1978 | 28.3510842 | 96.1420265 | Desali Circle | 2362 | 2512 |
| 1979 | 28.44986 | 96.2260139 | Desali Circle | 2362 | 2512 |
| 2006 | 28.2700017 | 96.0942481 | Desali Circle | 2362 | 2512 |
| 2008 | 28.3747959 | 96.1769127 | Desali Circle | 2362 | 2512 |
| 2009 | 28.4126886 | 96.1807887 | Desali Circle | 2362 | 2512 |
| 1824 | 28.3857078 | 95.9301107 | Hunli SDO | 2362 | 2511 |
| 2030 | 28.2855458 | 95.785012 | Roing HQ | 2362 | 2514 |

### Lower Siang (1)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1850 | 27.7948891 | 94.4729813 | Sibe Circle | 2364 | 2473 |

### Pakke-Kessang (2)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1769 | 27.047046 | 93.3071923 | Pakke Kessang | 2494 | 2399 |
| 2035 | 27.3626121 | 93.2233661 | Pizirang(Veo) | 2494 | 2400 |

### Papum Pare (4)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1777 | 27.2153964 | 93.3205139 | Leporiang Circle | 2346 | 2424 |
| 2090 | 27.1582041 | 93.6678593 | Naharlagun EAC | 2346 | 2418 |
| 1785 | 27.0698219 | 93.5288845 | Sangdupota Basar Nello Circle | 2346 | 2422 |
| 2092 | 27.3132208 | 93.693659 | Toru Circle | 2346 | 2415 |

### Shi Yomi (11)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1995 | 28.6155317 | 94.15637 | Mechuka ADC | 2363 | 2465 |
| 1997 | 28.5358083 | 94.2694558 | Mechuka ADC | 2363 | 2465 |
| 2023 | 28.6111751 | 94.1328092 | Mechuka ADC | 2363 | 2465 |
| 2086 | 28.837905 | 94.2208833 | Monigong EAC | 2363 | 2464 |
| 2087 | 28.8369762 | 94.2297996 | Monigong EAC | 2363 | 2464 |
| 1899 | 28.4713384 | 94.3979169 | Tato EAC | 2363 | 2462 |
| 1998 | 28.5351177 | 94.2805864 | Tato EAC | 2363 | 2462 |
| 1999 | 28.5172605 | 94.4169522 | Tato EAC | 2363 | 2462 |
| 2000 | 28.5093112 | 94.4421378 | Tato EAC | 2363 | 2462 |
| 2049 | 28.5092231 | 94.4068118 | Tato EAC | 2363 | 2462 |
| 2051 | 28.5142413 | 94.4601416 | Tato EAC | 2363 | 2462 |

### Siang (2)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 2052 | 28.548281 | 94.6458124 | Payum Circle | 2366 | 2487 |
| 2053 | 28.6341439 | 94.6566658 | Payum Circle | 2366 | 2487 |

### Tawang district (9)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 2019 | 27.5565304 | 91.9232695 | Kitpi Circle | 2358 | 2374 |
| 2074 | 27.6946957 | 91.924606 | Tawang Circle | 2358 | 2375 |
| 1495 | 27.6549106 | 92.2710437 | Thingbu Circle | 2358 | 2372 |
| 1498 | 27.7127875 | 91.9945964 | Thingbu Circle | 2358 | 2372 |
| 2101 | 27.6665478 | 92.018261 | Thingbu Circle | 2358 | 2372 |
| 1911 | 27.8408826 | 91.6117273 | Zemithang Circle | 2358 | 2379 |
| 2072 | 27.7025021 | 91.7231796 | Zemithang Circle | 2358 | 2379 |
| 2089 | 27.6870376 | 91.7229616 | Zemithang Circle | 2358 | 2379 |
| 2102 | 27.7304581 | 91.7122753 | Zemithang Circle | 2358 | 2379 |

### Upper Siang (6)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1593 | 28.4342449 | 95.1080298 | Geku EAC | 2351 | 2497 |
| 2076 | 29.1286044 | 95.0811986 | Gelling Circle | 2351 | 2504 |
| 2103 | 29.1329116 | 94.9651923 | Gelling Circle | 2351 | 2504 |
| 1666 | 28.4440599 | 95.2493221 | Mariyang ADC | 2351 | 2498 |
| 2022 | 28.8585346 | 94.7302602 | Migging Circle | 2351 | 2503 |
| 2075 | 29.2529798 | 94.6546688 | Tuting ADC | 2351 | 2505 |

### Upper Subansiri (14)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1651 | 28.5586091 | 93.7688123 | Nacho SDO | 2348 | 2454 |
| 1703 | 28.3934677 | 93.8585375 | Nacho SDO | 2348 | 2454 |
| 2013 | 28.3642593 | 93.8391827 | Nacho SDO | 2348 | 2454 |
| 2014 | 28.3640045 | 93.7108291 | Nacho SDO | 2348 | 2454 |
| 2015 | 28.4068583 | 93.7942953 | Nacho SDO | 2348 | 2454 |
| 2016 | 28.4059921 | 93.808704 | Nacho SDO | 2348 | 2454 |
| 2017 | 28.3839844 | 93.8493127 | Nacho SDO | 2348 | 2454 |
| 2018 | 28.3668744 | 93.9731504 | Nacho SDO | 2348 | 2454 |
| 1938 | 28.0669402 | 94.1790198 | Segi Gusar Circle | 2348 | 2443 |
| 2042 | 28.0760624 | 94.1629009 | Segi Gusar Circle | 2348 | 2443 |
| 2043 | 28.0919247 | 94.1760906 | Segi Gusar Circle | 2348 | 2443 |
| 1743 | 28.3085624 | 94.051077 | Siyum ADC | 2348 | 2453 |
| 797 | 28.4385439 | 93.1699375 | Taksing Circle | 2348 | 2456 |
| 1723 | 28.2415875 | 94.1280253 | Taliha ADC | 2348 | 2451 |

### West Kameng (20)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1587 | 26.8952222 | 92.1170503 | Balemu Circle | 2359 | 2390 |
| 1910 | 27.0641332 | 92.5933713 | Bhalukpong EAC | 2359 | 2387 |
| 1520 | 27.4182304 | 92.2114548 | Dirang ADC | 2359 | 2392 |
| 1696 | 27.3762335 | 92.2435033 | Dirang ADC | 2359 | 2392 |
| 1698 | 27.4563286 | 92.2125845 | Dirang ADC | 2359 | 2392 |
| 1700 | 27.213358 | 92.2479401 | Dirang ADC | 2359 | 2392 |
| 1919 | 27.4340402 | 92.1479634 | Dirang ADC | 2359 | 2392 |
| 1992 | 27.4293298 | 92.2684618 | Dirang ADC | 2359 | 2392 |
| 1993 | 27.437321 | 92.3145952 | Dirang ADC | 2359 | 2392 |
| 2020 | 27.3660206 | 92.1793194 | Dirang ADC | 2359 | 2392 |
| 2026 | 27.383224 | 92.0553223 | Dirang ADC | 2359 | 2392 |
| 2027 | 27.4045331 | 92.1294058 | Dirang ADC | 2359 | 2392 |
| 2028 | 27.3433863 | 92.1847938 | Dirang ADC | 2359 | 2392 |
| 2029 | 27.3530199 | 92.1703184 | Dirang ADC | 2359 | 2392 |
| 1534 | 27.1788578 | 92.1840038 | Kalaktang ADC | 2359 | 2391 |
| 2096 | 27.0752385 | 92.1082163 | Kalaktang ADC | 2359 | 2391 |
| 1505 | 27.2174452 | 92.3396825 | Rupa SDO | 2359 | 2380 |
| 1518 | 27.1868821 | 92.3289656 | Rupa SDO | 2359 | 2380 |
| 2097 | 27.215139 | 92.5030445 | Singchung ADC | 2359 | 2382 |
| 2333 | 27.31557119862364 | 92.38629498512904 | Thembang Circle | 2359 | 2383 |

### West Siang (2)

| Record ID | Latitude (°N) | Longitude (°E) | Circle / administrative area | District boundary ID | Circle boundary ID |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1933 | 28.0878272 | 94.8366823 | Aalo HQ | 2349 | 2460 |
| 1935 | 28.0749449 | 94.8741374 | Aalo HQ | 2349 | 2460 |

## Future review procedure

1. Use the original coordinates and record ID from the CSV. Review the original identity ledger and per-record evidence first; do not repeat already resolved evidence blindly.
2. Use the source inventory to obtain permitted data or inspect reference maps. Check actual feature type, Indian name, geographic proximity, current district/circle, and competing names. A matching circle or nearby school/road does not prove a settlement identity.
3. Keep the original coordinates and existing English names. For an approximate label, require corroborated name and primary reference within 150 m with no unresolved conflicts; the label must remain explicitly approximate. For an exact name, require evidence that identifies the same original settlement, not just a nearby feature.
4. Record the source URL, relevant reference ID, name spelling, distance, decision, and evidence date in the review ledger. Do not erase unresolved rows.
5. Re-run the geographic and coordinate regressions against the candidate, update this register and the full ledger together, and publish a new pack version only after release checks and source-rights review.
