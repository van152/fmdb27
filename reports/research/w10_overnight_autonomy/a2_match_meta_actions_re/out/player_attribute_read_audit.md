# Player attribute read audit

- Exact localized attribute labels found: 44 (not 54).
- MATCH cohort functions used for intersection: 24.
 - Frequency counts below are exact literal-label reference sites, not numeric attribute reads.

## Frequency by exact label reference (all O4 functions)
| Attribute | Literal ref sites | Distinct functions | Sites in A2 cohort |
|---|---:|---:|---:|
| Eccentricity | 5 | 5 | 0 |
| Acceleration | 4 | 4 | 0 |
| Aggression | 4 | 4 | 0 |
| Anticipation | 4 | 4 | 0 |
| Bravery | 4 | 4 | 0 |
| Concentration | 4 | 4 | 0 |
| Decisions | 4 | 4 | 0 |
| Dribbling | 4 | 4 | 0 |
| Flair | 4 | 4 | 0 |
| Heading | 4 | 4 | 0 |
| Marking | 4 | 4 | 0 |
| Passing | 4 | 4 | 0 |
| Positioning | 4 | 4 | 0 |
| Stamina | 4 | 4 | 0 |
| Strength | 4 | 4 | 0 |
| Technique | 4 | 4 | 0 |
| Vision | 4 | 4 | 0 |
| Aerial Reach | 3 | 3 | 0 |
| Agility | 3 | 3 | 0 |
| Balance | 3 | 3 | 0 |
| Command Of Area | 3 | 3 | 0 |
| Communication | 3 | 3 | 0 |
| Composure | 3 | 3 | 0 |
| Crossing | 3 | 3 | 0 |
| Finishing | 3 | 3 | 0 |
| First Touch | 3 | 3 | 0 |
| Jumping Reach | 3 | 3 | 0 |
| Kicking | 3 | 3 | 0 |
| Long Shots | 3 | 3 | 0 |
| Long Throws | 3 | 3 | 0 |
| Natural Fitness | 3 | 3 | 0 |
| One On Ones | 3 | 3 | 0 |
| Pace | 3 | 3 | 0 |
| Penalty Taking | 3 | 3 | 0 |
| Tackling | 3 | 3 | 0 |
| Work Rate | 3 | 3 | 0 |
| Free Kick Taking | 2 | 2 | 0 |
| Handling | 2 | 2 | 0 |
| Injury Proneness | 2 | 2 | 0 |
| Off The Ball | 2 | 2 | 0 |
| Reflexes | 2 | 2 | 0 |
| Rushing Out (Tendency) | 2 | 2 | 0 |
| Throwing | 2 | 2 | 0 |
| Teamwork | 1 | 1 | 0 |

## Requested focus attributes
- **Pace**: 3 literal-label refs in 3 functions; 0 in A2 cohort.
- **Acceleration**: 4 literal-label refs in 4 functions; 0 in A2 cohort.
- **Jumping Reach**: 3 literal-label refs in 3 functions; 0 in A2 cohort.
- **Finishing**: 3 literal-label refs in 3 functions; 0 in A2 cohort.
- **Dribbling**: 4 literal-label refs in 4 functions; 0 in A2 cohort.
- **Anticipation**: 4 literal-label refs in 4 functions; 0 in A2 cohort.
- **Reflexes**: 2 literal-label refs in 2 functions; 0 in A2 cohort.
- **Handling**: 2 literal-label refs in 2 functions; 0 in A2 cohort.

## Evidence boundary

The queried M5/O4 atlases provide RTTI, function ranges, call edges and string references, but no proven mapping from all player attribute IDs/offsets to match-engine loads. Exact label references are useful for locating metadata/UI handlers only. Zero literal references does **not** mean an attribute is unused; positive references do **not** prove a numeric read in the simulation. The supplied evidence exposes 44 contiguous player-attribute labels, not a complete 54-item mapping.

## Restricted pseudocode (evidence-bounded)

```text
for each exact localized attribute label found in O4:
    refs = O4.references_to(label_address)
    report reference sites and containing function RVAs
    if function RVA intersects the M5/A2 match cohort:
        count as a label-reference intersection only
# Do not infer player.attribute[id] loads or decision weights from label references.
```
