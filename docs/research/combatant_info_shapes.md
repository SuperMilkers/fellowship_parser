# Combatant Info Structure Diff

## stats examples
- Player-13108304 Rockitz: [215688,0,6799,1580,0,0,2571,327,1011,1156,804]
- Player-1252525152 heal: [137464,1440,4331,0,0,1647,2911,164,1293,1401,734]
- Player-2755134560 Owie: [114518,0,3762,0,1627,0,2396,342,746,1354,720]
- Player-3847750768 Crazyangel: [113454,0,2388,0,0,1602,2436,520,765,1058,847]
- Player-2506622224 Rockitz: [215688,0,6799,1580,0,0,2571,327,1011,1156,804]

## talents examples
- Player-13108304 Rockitz: [215,217,220,221,222,208,210,211]
- Player-1252525152 heal: [176,197,28,31,26,32,170,198,25]
- Player-2755134560 Owie: [136,168,164,201,128,167]
- Player-3847750768 Crazyangel: [146,149,150,183,162,151,158]
- Player-2506622224 Rockitz: [215,217,220,221,222,208,210,211]

## talents notes
- Talent arrays contain equipped talent ids for the hero build/loadout
- Example: Helena uses talent ids like [215,217,220,221,222,208,210,211]
- Different heroes serialize different talent counts and talent id ranges

## gem power examples
- Player-13108304 Rockitz: [0,0,240,0,0,162]
- Player-1252525152 heal: [0,0,0,0,0,840]
- Player-2755134560 Owie: [162,0,0,120,0,0]
- Player-3847750768 Crazyangel: [0,0,0,120,0,120]
- Player-2506622224 Rockitz: [0,0,240,0,0,162]

## gem power notes
- Gem power ordering is: [Red, Purple, Yellow, Green, Blue, White]
- Values appear to represent accumulated gem/socket power totals by color
- Example: [0,0,240,0,0,162] means 240 Yellow power and 162 White power

## equipment examples
- Player-13108304 Rockitz: [(3963,165,2,7,8,0,0,[(1,122),(2,41),(10,130),(14,106),(26,862)]),(3844,225,3,7,8,0,0,[(1,100),(14,220),(23,95)]),(3913,120,2,4,8,0,0,[(1,73),(2,25),(15,99),(23,81),(26,650)]),(3879,165,2,7,8,0,0,[(1,
- Player-1252525152 heal: [(3474,225,3,3,8,1,48,[(1,193),(3,65),(14,83),(15,193),(26,707)]),(3431,300,6,0,0,3,49,[(1,170),(10,63),(15,354)]),(3403,225,3,7,8,0,0,[(1,172),(3,58),(14,172),(23,74),(26,662)]),(3512,225,3,7,8,0,0,[
- Player-2755134560 Owie: [(2707,195,3,5,8,0,0,[(1,154),(4,52),(10,39),(14,218),(26,633)]),(819,180,2,8,8,0,0,[(1,71),(15,184),(23,79)]),(2693,195,4,1,8,0,0,[(1,137),(4,46),(14,126),(23,103),(26,592)]),(137,210,3,6,8,0,0,[(1,9
- Player-3847750768 Crazyangel: [(2822,210,4,2,8,0,0,[(1,173),(3,58),(14,120),(23,147),(26,459)]),(2868,195,3,5,8,0,0,[(1,80),(14,154),(15,126)]),(2833,165,2,7,8,0,0,[(1,108),(3,36),(10,178),(14,32),(26,24)]),(2812,195,3,5,8,1,48,[(
- Player-2506622224 Rockitz: [(3963,165,2,7,8,0,0,[(1,122),(2,41),(10,130),(14,106),(26,862)]),(3844,225,3,7,8,0,0,[(1,100),(14,220),(23,95)]),(3913,120,2,4,8,0,0,[(1,73),(2,25),(15,99),(23,81),(26,650)]),(3879,165,2,7,8,0,0,[(1,

## equipment tuple notes
- Equipment tuples currently appear shaped as:
  (item_id, item_level, rarity_id, upgrade_track_bucket, item_system_flags, current_upgrade_level, modifier_template_id, bonuses)
- rarity_id appears to be an internal quality tier rather than displayed rarity
- Observed rarity ids:
  - 0 = Common
  - 1 = Uncommon
  - 2 = Rare
  - 3 = Epic
  - 4 = Champion
  - 5 = Heroic
  - 6 = Legendary
- Displayed rarity labels are primarily determined by item level bands
- Item level rarity bands currently observed:
  - 15-60 = Uncommon
  - 75-120 = Rare
  - 135-180 = Epic
  - 195-240 = Champion
  - 255-330 = Heroic
- tuple index 5 represents the current upgrade level already applied to the dropped item
- weapons and relics cannot contain socketed gems but still participate in upgrade progression
- tuple index 6 appears correlated with enhancement templates, affixes, socket states, or special modifier configurations
- bonus ids currently identified:
  - 1 = stamina
  - 2 = strength
  - 3 = intellect
  - 4 = agility
  - 10 = crit
  - 14 = haste
  - 15 = expertise
  - 23 = spirit
  - 26 = armor

## progression tuple notes
- The progression tuple block appears after equipment and before active effects
- Tuples currently appear shaped like:
  (component_id, rank_or_unlocked, active_or_empowered_state)
- Observed ids 155, 160, 161, 164, and 1558 correlate with weapon abilities or weapon progression systems
- Smaller ids such as 28-50 appear correlated with weapon traits or related progression nodes
- Third values of 0/1 appear correlated with active, selected, or empowered states
- Remaining tuple semantics are still under investigation

## active_effects examples
- Player-13108304 Rockitz: []
- Player-1252525152 heal: [(Player-1252525152,"heal",1486,"Fluttercall: Embrace",-1.000000,1,BUFF)]
- Player-2755134560 Owie: [(Player-2755134560,"Owie",1921,"Might of the Minotaur",-1.000000,1,BUFF)]
- Player-3847750768 Crazyangel: [(Player-3847750768,"Crazyangel",1921,"Might of the Minotaur",-1.000000,1,BUFF)]
- Player-2506622224 Rockitz: []
