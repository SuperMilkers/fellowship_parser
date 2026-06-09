# Dungeon End Findings

Status: Strong hypothesis based on 2026-06-07 log validation.

Validated examples:

```
Stormwatch      |1|408340 |865.000000|1|0
Heart of Tuzari |1|1298900|845.664917|1|0
Godfall Quarry  |1|391401 |895.000000|1|0
Sailor's Abyss  |1|615260 |970.647827|1|0
```

Previous parser assumption:

- `params[6]` = success flag
- `params[7]` = duration in milliseconds
- `params[9]` = timed flag

Updated interpretation:

- `params[6]` = success flag
- `params[7]` = dungeon score
- `params[8]` = completion time in seconds
- `params[9]` = timed completion flag
- `params[10]` = unknown

Evidence:

- Values in `params[7]` are consistent with expected dungeon score ranges.
- Values in `params[8]` convert into realistic completion times.
- Multiple independent dungeon completions exhibit the same structure.
# Parser vs combat_field_map Validation Notes

Last reviewed: 2026-06-09

Validation source:

- `sample_logs/CombatLog070626_195919.txt`
- Extracted sample file: `outputs/fieldmap_validation.log`

## Purpose

This document tracks what matched and what did not match between:

- `combat_field_map.json`
- The current parser implementation
- Fresh 2026-06-07 combat log samples

The goal is to preserve the validation state before updating the parser and canonical field map.

---

# Confirmed Correct In Parser

## Dungeon IDs

The parser and dungeon configuration currently agree on the following IDs:

| ID | Dungeon |
|----|---------|
| 5 | The Heart of Tuzari |
| 6 | Empyrean Sands |
| 7 | Cithrel's Fall |
| 8 | Wyrmheart |
| 11 | Everdawn Grove |
| 12 | Stormwatch |
| 13 | Wraithtide Vault |
| 15 | Sailor's Abyss |
| 21 | Urrak Markets |
| 23 | Ransack of Drakheim |
| 24 | Silken Hollow |
| 25 | Godfall Quarry |

## Stronghold handling

Parser behavior:

- Dungeon ID 17 is treated as The Stronghold.
- The Stronghold is excluded from dungeon tracking.

Current evidence supports this behavior.

## DUNGEON_START

Current parser interpretation:

- `params[3]` = dungeon ID
- `params[5]` = modifier array

Observed examples support this interpretation.

## UNIT_DEATH

Current parser interpretation:

- `params[9]` = percentage value

No conflicts were identified in the current validation pass.

---

# Confirmed Parser Bugs

## DUNGEON_END

Status: Parser bug confirmed by 2026-06-07 log validation.

Validated examples:

```
Stormwatch      |1|408340 |865.000000|1|0
Heart of Tuzari |1|1298900|845.664917|1|0
Godfall Quarry  |1|391401 |895.000000|1|0
Sailor's Abyss  |1|615260 |970.647827|1|0
```

Previous parser assumption:

- `params[6]` = success flag
- `params[7]` = duration in milliseconds
- `params[9]` = timed flag

Updated interpretation:

- `params[6]` = success flag
- `params[7]` = dungeon score
- `params[8]` = completion time in seconds
- `params[9]` = timed completion flag
- `params[10]` = unknown

Evidence:

- Values in `params[7]` are consistent with expected dungeon score ranges.
- Values in `params[8]` convert into realistic completion times.
- Multiple independent dungeon completions exhibit the same structure.

---

## ABILITY_PERIODIC_DAMAGE

Status: Parser bug confirmed by 2026-06-07 log validation.

Parser previously read periodic damage ability ID from `params[8]`.

Validated examples:

```
ABILITY_PERIODIC_DAMAGE|Player-2921333856|"Rockitz"|Player-2921333856|"Rockitz"|2696|"Stagger"|1|0|0|-1|0|0|Physical|Hit|...
ABILITY_PERIODIC_DAMAGE|Player-77071456|"Nuuvv"|Npc-506463200-12|"Pillager"|2616|"Echoes of Ruin"|1887|797|0|-1|0|797|Magical|Hit|...
```

Correct interpretation:

- `params[6]` = ability ID
- `params[7]` = ability name
- `params[8]` = secondary ID or auxiliary payload, not the primary ability ID

---

# Confirmed Packet Layouts

## ABILITY_ACTIVATED

Status: Parser correct.

Validated example:

```
ABILITY_ACTIVATED|Player-2921333856|"Rockitz"|1917|"Aura of Solace"|0|UnrecognizedType-0|"0"|507330|507330|144071|-31676.179688|32336.046875|5.580060|[(1,1000.00,1000.00),(4,0.00,130.00)]
```

Confirmed interpretation:

- `params[2]` = source ID
- `params[3]` = source name
- `params[4]` = ability ID
- `params[5]` = ability name
- `params[6]` = target flag
- `params[7]` = target ID or `UnrecognizedType-0`
- `params[8]` = target name or `"0"`
- `params[9]` = source current HP
- `params[10]` = source max HP
- `params[11]` = unknown
- `params[12]` = source Y
- `params[13]` = source X
- `params[14]` = source rotation
- `params[15]` = status blob

---

## Cast and Channel Events

Status: Parser correct for currently consumed fields.

Affected events:

- `ABILITY_CAST_START`
- `ABILITY_CAST_SUCCESS`
- `ABILITY_CAST_FAIL`
- `ABILITY_CHANNEL_START`
- `ABILITY_CHANNEL_SUCCESS`
- `ABILITY_CHANNEL_FAIL`

Validated examples:

```
ABILITY_CAST_START|Player-77071456|"Nuuvv"|1780|"Mount Lunarscar Tiger"|0|UnrecognizedType-0|"0"|246109|246109|0|-31990.804688|32775.218750|5.275373|[]|1.500000
ABILITY_CHANNEL_START|Player-1094714448|"Tattedrabbit"|1312|"Heartseeker Barrage"|1|Npc-1690305648-278|"Large Chicken"|262536|262536|0|-21853.679688|21913.492188|2.195312|[]|2.500000
```

Confirmed interpretation:

- `params[2]` = source ID
- `params[3]` = source name
- `params[4]` = ability ID
- `params[5]` = ability name
- `params[6]` = target flag
- `params[7]` = target ID or `UnrecognizedType-0`
- `params[8]` = target name or `"0"`
- `params[9]` = source current HP
- `params[10]` = source max HP
- `params[11]` = unknown
- `params[12]` = source Y
- `params[13]` = source X
- `params[14]` = source rotation
- `params[15]` = status blob
- `params[16]` = cast duration, channel duration, or failure reason depending on subtype

---

## SWING_DAMAGE / ABILITY_DAMAGE / ABILITY_PERIODIC_DAMAGE

Status: Parser mostly correct for the shared 28-field damage packet layout, except for the `ABILITY_PERIODIC_DAMAGE` ability ID bug documented above.

Validated examples:

```
SWING_DAMAGE|Npc-3504865456-134|"Mancatcher"|Player-2921333856|"Rockitz"|618|"Attack"|0|0|27099|-1|0|68239|Physical|Hit|1400265|1400265|0|-25499.359375|31022.187500|4.251935|[]|507330|507330|130522|-25710.054688|30516.976562|6.228498|[(1,1000.00,1000.00),(4,1.45,130.00),(7,0.11,-1.00)]
ABILITY_DAMAGE|Player-2921333856|"Rockitz"|Npc-3504865456-134|"Mancatcher"|2669|"Aura of Solace"|1|1261|0|-1|0|1261|Magical|Hit|507330|507330|130522|-24767.789062|30593.625000|5.931623|[(7,0.11,-1.00)]|1399004|1400265|0|-25521.195312|30814.148438|4.986310|[]
```

Confirmed interpretation:

- `params[2]` = source ID
- `params[3]` = source name
- `params[4]` = target ID
- `params[5]` = target name
- `params[6]` = ability ID
- `params[7]` = ability name
- `params[8]` = auxiliary ID or flag
- `params[9]` = damage amount
- `params[10]` = absorbed amount or related mitigation field
- `params[11]` = sentinel, usually `-1`
- `params[12]` = blocked amount or related mitigation field
- `params[13]` = unmitigated amount
- `params[14]` = damage school
- `params[15]` = hit result
- `params[16]` = source current HP
- `params[17]` = source max HP
- `params[18]` = source auxiliary value
- `params[19]` = source Y
- `params[20]` = source X
- `params[21]` = source rotation
- `params[22]` = source status blob
- `params[23]` = target current HP
- `params[24]` = target max HP
- `params[25]` = target auxiliary value
- `params[26]` = target Y
- `params[27]` = target X
- `params[28]` = target rotation
- `params[29]` = target status blob

---

## RESOURCE_CHANGED

Status: Parser correct for currently consumed fields.

Validated examples:

```
RESOURCE_CHANGED|Player-2921333856|"Rockitz"|Player-2921333856|"Rockitz"|1|5.00|998.50|1000.00|-1.00|0|"-"
RESOURCE_CHANGED|Player-2921333856|"Rockitz"|Player-2921333856|"Rockitz"|2|1.00|1.00|3.00|-1.00|0|"-"
```

Confirmed interpretation:

- `params[2]` = source ID
- `params[3]` = source name
- `params[4]` = target ID
- `params[5]` = target name
- `params[6]` = resource ID
- `params[7]` = change amount
- `params[8]` = current amount
- `params[9]` = maximum amount
- `params[10]` = unknown float or metadata value
- `params[11]` = unknown numeric flag
- `params[12]` = string sentinel, usually `"-"`

Validated resource observations from 2026-06-07:

- Resource ID `4` is confirmed to represent Spirit.
- Xavian (Rockitz) displayed Spirit values through status blobs such as `(4,85.36,130.00)`, where `130.00` matched the player's known Spirit maximum after gem bonuses.
- Resource ID `7` is confirmed as Stagger in the current validation dataset.
- All observed `RESOURCE_CHANGED` events with `resourceId = 7` originated from Aeona (`heroId 24`, player `Nuuvv`).
- `Restore Continuity` (ability 1973) generated synchronized `RESOURCE_CHANGED` events with `resourceId = 7` affecting multiple party members simultaneously.
- Searches for `RESOURCE_CHANGED` packets with `resourceId = 7` and a source other than Nuuvv produced no matches in the current validation dataset.
- Current evidence suggests that resource ID `7` tracks Aeona's stagger-related mechanic, represented as a party-visible resource stream rather than a universal player resource.

---

## EFFECT_APPLIED / EFFECT_REMOVED / EFFECT_REFRESHED

Status: Parser correct for currently consumed fields. `EFFECT_REFRESHED` exposes additional trailing refresher metadata.

Validated examples:

```
EFFECT_APPLIED|Player-77071456|"Nuuvv"|Player-2921333856|"Rockitz"|2739|"Auraof Deferred Fate"|-1.000000|1|BUFF|507330|507330|144071|-32725.507812|33002.828125|5.556623|[(1,1000.00,1000.00),(4,0.00,130.00)]|0|"-"|0
EFFECT_REFRESHED|Player-2921333856|"Rockitz"|Player-2921333856|"Rockitz"|1944|"First Strike - II"|15.000000|1|BUFF|507330|507330|130522|-24767.789062|30593.625000|5.931623|[(7,0.11,-1.00)]|0|"-"|0|Player-2921333856|"Rockitz"
```

Confirmed interpretation:

- `params[2]` = effect source GUID (caster/applier)
- `params[3]` = effect source name
- `params[4]` = effect target GUID (recipient)
- `params[5]` = effect target name
- `params[6]` = effect ID
- `params[7]` = effect name
- `params[8]` = duration or `-1.000000`
- `params[9]` = stack count or active flag
- `params[10]` = `BUFF` or `DEBUFF`

Target payload note:

- The HP, position, rotation, and status blob payload that follows belongs to the effect target (recipient), not the effect source (applier).
- This was validated using the following example where Nuuvv applied an effect to Rockitz, while the HP payload matched Rockitz's known health values:

```
EFFECT_APPLIED|Player-77071456|"Nuuvv"|Player-2921333856|"Rockitz"|2739|"Auraof Deferred Fate"|-1.000000|1|BUFF|507330|507330|144071|-32725.507812|33002.828125|5.556623|[(1,1000.00,1000.00),(4,0.00,130.00)]|0|"-"|0
```

- `params[11]` = target current HP
- `params[12]` = target max HP
- `params[13]` = target auxiliary value
- `params[14]` = target Y
- `params[15]` = target X
- `params[16]` = target rotation
- `params[17]` = target status blob
- `params[18]` = refresh trigger ability ID or `0` when not applicable
- `params[19]` = refresh trigger ability name or `"-"` when not applicable
- `params[20]` = unknown numeric value, observed as `0` in current validation samples

Validated refresh trigger examples:

```
EFFECT_REFRESHED|Player-789578864|"AssyrianPrince"|Player-789578864|"AssyrianPrince"|2308|"Icy Flow"|11.999998|2|BUFF|263269|263269|25851|-22177.390625|21877.984375|1.835938|[]|1020|"Cold Snap"|0|Player-789578864|"AssyrianPrince"
EFFECT_REFRESHED|Player-789578864|"AssyrianPrince"|Player-789578864|"AssyrianPrince"|2730|"Navir's Keeper"|9.628611|1|BUFF|263269|263269|25851|-22177.390625|21877.984375|1.835938|[]|1009|"Flight of the Navir"|0|Player-789578864|"AssyrianPrince"
EFFECT_REFRESHED|Player-1094714448|"Tattedrabbit"|Npc-1690305648-278|"Large Chicken"|1876|"Lunarlight Mark"|14.365502|2|DEBUFF|2792925|2923633|0|-22345.101562|22314.062500|3.046875|[]|1310|"Lunarlight Mark"|0|Player-1094714448|"Tattedrabbit"
```

These examples strongly suggest that `params[18]` and `params[19]` identify the ability responsible for triggering the refresh event rather than representing secondary effect metadata.

Additional `EFFECT_REFRESHED` fields:

- `params[21]` = refresher source ID
- `params[22]` = refresher source name

Parser note:

- The packet distinguishes between an effect source (applier) and an effect target (recipient).
- The current parser stores the target payload using `source*` field names because the frontend primarily visualizes the unit carrying the effect.

---

## MAP_CHANGE

Status: Parser/debug mapping correct.

Validated examples:

```
MAP_CHANGE|20|"Global"|-34558.297228|-6038.297228|6163.466128|55763.466128
MAP_CHANGE|33|"Global"|-9963.446504|16716.553496|-591.410170|45808.589830
```

Confirmed interpretation:

- `params[2]` = map ID
- `params[3]` = map label
- `params[4]` = min Y
- `params[5]` = max Y
- `params[6]` = min X
- `params[7]` = max X

---

# Remaining Unknowns

These fields are still not confidently named:

## DUNGEON_END

- `params[10]`

Example:

```
DUNGEON_END|"Stormwatch"|12|46|[4,6,25,19]|1|408340|865.000000|1|0
```

Observed value:

- `params[10]` = `0`


## RESOURCE_CHANGED

Remaining unknowns:

- `params[10]`
- `params[11]`
- `params[12]`
- Exact ownership semantics of resource ID `7` outside of Aeona groups.

Example:

```
RESOURCE_CHANGED|Player-2921333856|"Rockitz"|Player-2921333856|"Rockitz"|1|5.00|998.50|1000.00|-1.00|0|"-"
```

Observed values:

- `params[10]` = `-1.00`
- `params[11]` = `0`
- `params[12]` = `"-"`

Current resource findings:

- Resource ID `7` is now considered confirmed as Stagger.
- All observed `RESOURCE_CHANGED` packets with `resourceId = 7` originated from Aeona (`heroId 24`) in the current validation dataset.
- Searches for `RESOURCE_CHANGED` packets with `resourceId = 7` and a source other than Aeona produced no matches.
- Current evidence suggests that Stagger is emitted as a party-visible resource stream by Aeona rather than representing a universal player resource.

Per-hero resource observations:

- General:
  - `7` = Stagger
- Aeona:
  - `1` = Mana
  - `7` = Stagger
- Ardeos:
  - `2` = Cinders
- Elarion:
  - `2` = Focus
- Helena:
  - `3` = Toughness
- Mara:
  - `2` = Energy
  - `3` = Combo Points (not yet validated from current logs)
- Meiko:
  - `4` = Spirit, but this remains a strong hypothesis rather than a universal mapping
  - Stone Shield orb count is tracked separately through buff state rather than `RESOURCE_CHANGED`
- Rime:
  - `2` = Anima
- Sylvie:
  - `1` = Mana
  - `3` = Butterfly resource (not yet validated from current logs)
- Tariq:
  - `2` = Fury
- Vigour:
  - `1` = Mana
  - `3` = Runes
- Xavian:
  - `1` = Mana
  - Status blob observations strongly support `4` representing Spirit, including values such as `(4,85.36,130.00)` where the maximum aligned with the player's known Spirit cap after gem bonuses.

Interpretation note:

- Resource IDs are not globally semantic across all heroes.
- Current evidence indicates that some IDs represent hero-specific resource channels.
- Resource ID `4` is not established as universally equivalent to Spirit.

## EFFECT_APPLIED / EFFECT_REMOVED / EFFECT_REFRESHED

Remaining unknown:

- `params[20]`

Observed values:

- `0`

Current interpretation:

- Unknown numeric flag or state value.

## EFFECT_REFRESHED only

- Exact semantics of `params[21]` / `params[22]`, currently interpreted as refresher source ID and name.

Example:

```
EFFECT_REFRESHED|Player-2921333856|"Rockitz"|Player-2921333856|"Rockitz"|1944|"First Strike - II"|15.000000|1|BUFF|507330|507330|130522|-24767.789062|30593.625000|5.931623|[(7,0.11,-1.00)]|0|"-"|0|Player-2921333856|"Rockitz"
```

Observed values:

- `params[21]` = `Player-2921333856`
- `params[22]` = `"Rockitz"`

Current interpretation:

- Strong hypothesis: these fields represent the GUID and name of the actor responsible for refreshing the effect.
- The strongest remaining refresher test case is a refresh event where the refresher differs from the effect target.


Timestamp note:

- Relative timestamps remain the preferred representation for frontend playback and analysis.
- Absolute log timestamps are retained during parsing when practical because they are valuable for packet validation and cross-referencing raw logs.
