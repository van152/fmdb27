# Probe C — Match-meta / IP-OOP tactical comparison scaffold

**Status: partial; tactic reference and analysis framework staged, Editor Data test teams held.**

The official Gegenpress 4-3-3 DM Wide TAC was extracted read-only from `simatch.fmf`, checked through both TAC codecs with exact byte roundtrip, and copied identically to the baseline and five attribute-arm directories. These are matched tactical controls, not modified TACs; their SHA-256 hashes must be identical.

The requested player/team XML and FMF were not generated. Existing Editor Data tools explicitly hold standard XML conversion and FM27 user-FMF compatibility; using them to claim legal teams would require guessing. No game/editor process was started and no external directory was written.

The JSON framework defines baseline plus Pace/Acceleration/Jumping/Finishing/Passing single-attribute arms and post-match metrics/paired analysis. Attribute value 20 is only the requested maximum; confirm the engine scale and verify the saved player values before analyzing results.

See `post_match_analysis_framework.json` and `post_match_observations_template.csv`. No match observations are present yet.
