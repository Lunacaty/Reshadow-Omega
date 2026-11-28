# 33 · 英文卡面 → AST 映射审计

> 生成：2026-10-30，数据全部自动导出
> 数据源：assets/api/cards_en_effects.json（英文原句）+ game/extensions/official-wb/cards.json（实际 AST）

---

## 零、总体结论

| 指标 | 数值 |
|---|---|
| 卡池总卡数 | 982 |
| 有英文效果数据的卡 | 754 |
| **完全没有英文数据的卡** | **228** |
| 效果句子总数 | 1222 |
| 引擎能执行的句子 | 1153（94.4%）|
| **引擎无法执行的句子** | **69（5.6%）** |

**核心结论：英文解析不是 100% 覆盖。**

- 228 张卡**根本没有英文数据**，引擎拿不到任何句子
- 另有 69 个句子解析出的动作类型引擎不认识

---

## 一、映射格式

| 列 | 含义 |
|---|---|
| 英文原句 | 官方英文卡面原文 |
| 动作类型 | 解析出的 kind |
| 状态 | ✅ 有执行器 / ❌ 无执行器 |

---

## 二、引擎不支持的句子（全部）

### 2.1 按类型汇总

| 动作类型 | 出现次数 |
|---|---|
| Reanimate | 11 |
| RestorePlayPoint | 11 |
| MultiAttack | 11 |
| ReturnToDeck | 9 |
| AdvanceCountdown | 9 |
| Spellboost | 7 |
| Transform | 7 |
| Nothing | 2 |
| ReturnToHand | 1 |
| CreateDeck | 1 |

### 2.2 逐句明细

| # | 卡号 | 卡名 | 时机 | 英文原句 | 动作类型 |
|---|---|---|---|---|---|
| 1 | 10011120 | Stray Beastman | Fanfare | Increase your Combo by 1. | Nothing |
| 2 | 10012120 | Selwyn, Sonic Archer | Static | Super-Evolve: Select an enemy follower on the field and return it to hand. | ReturnToHand |
| 3 | 10021310 | Way of the Maid | Static | Select a card in your hand and return it to deck. Draw 2 Swordcraft followers. | ReturnToDeck |
| 4 | 10031110 | Dazzling Runeknight | Static | 1. Spellboost your hand 2 times. | Spellboost |
| 5 | 10051310 | Chaos Cyclone | Static | 2. Reanimate (2). | Reanimate |
| 6 | 10061210 | Avian Statue | Act | Advance this amulet's count by 2. | AdvanceCountdown |
| 7 | 10062210 | Winged Statue | Act | Advance this amulet's count by 1. | AdvanceCountdown |
| 8 | 10101110 | Ruby, Greedy Cherub | Fanfare | Select a card in your hand and return it to deck. Draw a card. | ReturnToDeck |
| 9 | 10104120 | Ruler of Cocytus | Fanfare | Replace your deck with the Apocalypse Deck. | CreateDeck |
| 10 | 10112130 | Baby Carbuncle | Static | Super-Evolve: Recover 3 play points. | RestorePlayPoint |
| 11 | 10114120 | Opulent Rose Queen | Static | Can attack 2 times per turn. | MultiAttack |
| 12 | 10123110 | Jeno, Levin Axeraider | Static | Can attack 2 times per turn. | MultiAttack |
| 13 | 10124120 | Amelia, Silver Captain | Fanfare | Draw 2 Swordcraft followers. Recover 3 play points. | RestorePlayPoint |
| 14 | 10131120 | Apprentice Astrologer | Fanfare | Select a card in your hand and return it to deck. Draw a card. Gain an earth sigil. | ReturnToDeck |
| 15 | 10131140 | Starry-Eyed Penguin Wizard | Evolve | Spellboost your hand 2 times. | Spellboost |
| 16 | 10132130 | William, Mysterian Student | Evolve | Spellboost your hand 2 times. | Spellboost |
| 17 | 10134120 | Anne & Grea, Mysterian Duo | Fanfare | Summon an Anne's Summoning. Spellboost your hand 3 times. | Spellboost |
| 18 | 10134310 | Dimension Climb | Static | Return your hand to deck. Draw 5 cards. Spellboost your hand 5 times. Fully recover your play points. | Spellboost |
| 19 | 10151140 | Ghost Juggler | Fanfare | Reanimate (4). | Reanimate |
| 20 | 10154110 | Cerberus, Hellfire Unleashed | Static | Super-Evolve: Do this 2 times: "Reanimate (1)." | Reanimate |
| 21 | 10154120 | Medusa, Venomfang Royalty | Static | Can attack 3 times per turn. | MultiAttack |
| 22 | 10161210 | Serene Sanctuary | Act | Advance this amulet's count by 1. | AdvanceCountdown |
| 23 | 10162120 | Reno, Luxwing Featherfolk | Static | Super-Evolve: Give this follower "Can attack 2 times per turn." | MultiAttack |
| 24 | 10163210 | Pact of the Beast Princess | Act | Advance this amulet's count by 1. | AdvanceCountdown |
| 25 | 10214110 | Titania, Queen of Fairies | Evolve | Select an enemy follower on the field and transform it into a Fairy. | Transform |
| 26 | 10222120 | Rackhir, Ordinary Knight | Evolve | Recover 2 play points. | RestorePlayPoint |
| 27 | 10231120 | Arcane Archivist | Fanfare | Select a card in your hand and return it to deck. Draw a spell. | ReturnToDeck |
| 28 | 10254120 | Charon, Stygian Oarswoman | Fanfare | Reanimate (2) and Reanimate (1). | Reanimate |
| 29 | 10272110 | Vier, Heart Slayer | Fanfare | Select a Puppetry follower in your hand and transform it into a Doll Slayer. | Transform |
| 30 | 10274120 | Karula, Eternal Arts | Static | Super-Evolve: Give this follower "Can attack 2 times per turn." | MultiAttack |
| 31 | 10323110 | Congregant of Usurpation | Evolve | Recover 1 play point. | RestorePlayPoint |
| 32 | 10352120 | Spirited Gravekeeper | Enhance | Reanimate (5) and Reanimate (3). | Reanimate |
| 33 | 10353310 | Screaming and Loathing | Static | 1. Recover 1 play point. | RestorePlayPoint |
| 34 | 10362220 | Winged Lion Statue | Act | Advance this amulet's count by 1. | AdvanceCountdown |
| 35 | 10411110 | Kou & You, Love and Hatred | Static | Can attack 2 times per turn. | MultiAttack |
| 36 | 10423310 | Knightly Ardor | Static | 1. Give the leftmost allied Swordcraft follower on the field "Can attack 2 times per turn." | MultiAttack |
| 37 | 10423310 | Knightly Ardor | Static | 3. Recover 2 play points and 1 evolution point. | RestorePlayPoint |
| 38 | 10454110 | Fediel, Darkness Personified | Fanfare | Necromancy (6) - Reanimate (2), Reanimate (1), and evolve them. | Reanimate |
| 39 | 10503210 | World of Games | Static | Whenever you play another card, if there's a card on the field other than it with the same base cost, advance this amule | AdvanceCountdown |
| 40 | 10514120 | Miroku, Swarmpetal | Static | 2. Recover 2 play points. | RestorePlayPoint |
| 41 | 10531120 | Waterbending Charmwielder | Fanfare | Deal 3 damage to 3 random enemy followers. Spellboost your hand 3 times. | Spellboost |
| 42 | 10534120 | Ara, Dawnblossom | Evolve | Select another follower on the field and transform it into a Regal Falcon. | Transform |
| 43 | 10551120 | Crimson Soulmancer | Fanfare | Reanimate (2). | Reanimate |
| 44 | 10554110 | Milteo & Luzen | Fanfare | Reanimate (4) and Reanimate (2). | Reanimate |
| 45 | 10573110 | Neuron Disrupter | Fanfare | Recover X play points. X is the number of other allied followers on the field. | RestorePlayPoint |
| 46 | 10573310 | Sincerity of the Dewdrop | Static | Select a card on the field and transform it into an Imari's Little Buddies. | Transform |
| 47 | 10602210 | Encroached World | Act | Select a card in your hand and transform it into an exact copy of a random card in your opponent's deck. | Transform |
| 48 | 10604110 | Omegotep, the Dreaded One | Static | 3. Recover 2 play points. | RestorePlayPoint |
| 49 | 10614110 | Althenia, Nurturing Bloom | Static | Can attack 2 times per turn. | MultiAttack |
| 50 | 10621120 | Idle Maid | Fanfare | Select a card in your hand and return it to deck. Draw 2 Swordcraft followers. | ReturnToDeck |
| 51 | 10652110 | Yearnful Necromancer | Enhance | Reanimate (9). | Reanimate |
| 52 | 10654110 | Armes, Depletive Demon | Static | Super-Evolve: Give this follower "Can attack 3 times per turn." | MultiAttack |
| 53 | 10661210 | Unholy Water | Act | Advance this amulet's count by 1. | AdvanceCountdown |
| 54 | 10711120 | Elven Trapper | Fanfare | Select a card in your hand and return it to deck. Add 2 copies of Fairy to your hand. | ReturnToDeck |
| 55 | 10714110 | Thestae, Anathema of Distortion | Fanfare | Select an enemy follower on the field and give it -0/-X. X is this follower's attack. Increase your Combo by 1. | Nothing |
| 56 | 10761210 | Earrings of Sunlight | Fanfare | Select a card in your hand and return it to deck. Draw a card. | ReturnToDeck |
| 57 | 10803310 | Wills United | Static | 2. Reanimate (2). | Reanimate |
| 58 | 10811130 | Moelle, Gloomy Maiden | Fanfare | Select a card in your hand and return it to deck. Draw a card. | ReturnToDeck |
| 59 | 10853310 | Ebb and Flow | Static | Select a card in your hand and return it to deck. Draw 2 cards. If you've unlocked super-evolution, reduce their costs b | ReturnToDeck |
| 60 | 10854110 | Itsurugi & Taketsumi, Brothers | Static | 2. Recover 2 play points. | RestorePlayPoint |
| 61 | 10903110 | Warden of Selflessness | Evolve | Recover 1 play point. | RestorePlayPoint |
| 62 | 10924120 | Beltezore, Valorous Revenant | Static | Can attack 3 times per turn. | MultiAttack |
| 63 | 10954110 | Istyndet vs. Mitilykket | Fanfare | Do this 3 times: "Reanimate (2)." Deal 2 damage to all enemy followers. | Reanimate |
| 64 | 10961210 | Roaring Basilica | Act | Advance this amulet's count by 3. | AdvanceCountdown |
| 65 | 90021210 | Dread Pirate's Flag | Static | Whenever you play a spell, advance this amulet's count by 1. | AdvanceCountdown |
| 66 | 90034110 | Celestial Shikigami | LastWord | Spellboost your hand 3 times. | Spellboost |
| 67 | 90034350 | Send 'Em Packing | Static | Select an allied follower on the field and give it "Can attack 2 times per turn." | MultiAttack |
| 68 | 90071210 | Gear of Ambition | Static | When you Fuse to this card, transform it into a Striker Artifact. | Transform |
| 69 | 90071220 | Gear of Remembrance | Static | When you Fuse to this card, transform it into a Fortifier Artifact. | Transform |

---

## 三、完全没有英文数据的卡（全部）

| # | 卡号 | 卡名 |
|---|---|---|
| 1 | 10001130 | Quake Goliath |
| 2 | 10002120 | Caravan Mammoth |
| 3 | 10021110 | Flashstep Quickblader |
| 4 | 10021130 | Centaur Centurion |
| 5 | 10041120 | Axe-Wielding Dragonslayer |
| 6 | 10051110 | Mistress of the Fanged |
| 7 | 10061120 | Fox of Purity |
| 8 | 10071130 | Mechanized Beast |
| 9 | 10111110 | Fay Twinkletoes |
| 10 | 10111140 | Workin' Grasshopper |
| 11 | 10141310 | Calamity Breath |
| 12 | 10142110 | Kit, Luxfang Champion |
| 13 | 10143110 | Genesis Dragon Reborn |
| 14 | 10144120 | Forte, Blackwing Dragoon |
| 15 | 10151310 | Reaper's Deathslash |
| 16 | 10153140 | Balto, Dusk Bounty Hunter |
| 17 | 10154130 | Aragavy, Eternal Hunter |
| 18 | 10161110 | Angelic Prism Priestess |
| 19 | 10161120 | Holy Shieldmaiden |
| 20 | 10163110 | Skullfane of Demise |
| 21 | 10163130 | Lapis, Shining Seraph |
| 22 | 10201310 | Dark Side |
| 23 | 10203110 | Reina, Angelic Partner |
| 24 | 10204120 | Grimnir, Heavenly Gale |
| 25 | 10211110 | Wildheart |
| 26 | 10221110 | Seria, Gunslinger Maid |
| 27 | 10221120 | Nightshadow Ninja Master |
| 28 | 10222110 | Gelt, Intrepid Vice-Captain |
| 29 | 10223120 | Prim, Princess's Picnic |
| 30 | 10232310 | Flames of Chaos |
| 31 | 10233110 | Owen, Mysterian Swordsman |
| 32 | 10244120 | Fennie, Prismatic Phoenix |
| 33 | 10251310 | Ghastly Soiree |
| 34 | 10252110 | Vuella, the Blastwing |
| 35 | 10264110 | Aether, Empyrean Guardian |
| 36 | 10301110 | Apostle of Voracity |
| 37 | 10313310 | Eradicating Arrow |
| 38 | 10331310 | Crystal Gazing |
| 39 | 10334120 | Raio, Elimination Manifest |
| 40 | 10341110 | Devotee of Disdain |
| 41 | 10341120 | Snowstorm Dragonewt |
| 42 | 10341310 | Raging Lightning |
| 43 | 10342110 | Supplicant of Disdain |
| 44 | 10342210 | Nation of Disdain |
| 45 | 10343110 | Congregant of Disdain |
| 46 | 10351310 | March of the Brutes |
| 47 | 10361110 | Devotee of Repose |
| 48 | 10362110 | Supplicant of Repose |
| 49 | 10364110 | Himeka, Heir to Repose |
| 50 | 10373110 | Congregant of Destruction |
| 51 | 10401110 | Katalina, Sky's Protector |
| 52 | 10402110 | Yuni, Cosmic Legacy |
| 53 | 10404110 | Sandalphon, Primarch Successor |
| 54 | 10412120 | Anthuria, Toe-Tapping Torch |
| 55 | 10414110 | Ewiyar, Wind Personified |
| 56 | 10422120 | Feather, Bombastic Brawler |
| 57 | 10422130 | Fiorito, Muscles in Bloom |
| 58 | 10424120 | Seofon, Leader of the Eternals |
| 59 | 10431110 | Philosophia, Cryptic Sophist |
| 60 | 10431120 | Suframare, Wandering Tutor |
| 61 | 10433110 | Elmott, Remembrance Aflame |
| 62 | 10441110 | Joel, Wave Chaser |
| 63 | 10441120 | Mari, Meg's Bestie |
| 64 | 10441310 | Crescent Tube Ride |
| 65 | 10442310 | Maximum Love Bomb |
| 66 | 10453310 | Corruption |
| 67 | 10454120 | Belial, Archangel of Cunning |
| 68 | 10461120 | Lamretta, Sisterly Shepherd |
| 69 | 10464110 | Galleon, Earth Personified |
| 70 | 10471120 | Tsubasa, Blazing Gearcyclist |
| 71 | 10473310 | Chaos Legion |
| 72 | 10474120 | Beelzebub, Supreme King |
| 73 | 10502110 | Goddess of Starlight |
| 74 | 10512120 | Fairy Beastwhisperer |
| 75 | 10512310 | Quiet Encouragement |
| 76 | 10532110 | Insomniac Witch |
| 77 | 10533310 | Grandeur of the Dawnblossom |
| 78 | 10534110 | Lhynkal, Wandering Fool |
| 79 | 10542310 | Roar of Prominence |
| 80 | 10543110 | Ruinbringer |
| 81 | 10552310 | Tyrannical Fists |
| 82 | 10553310 | Rigor of the Nightblossom |
| 83 | 10603110 | Beast Lost to the Dark |
| 84 | 10603210 | Dark Dimensions |
| 85 | 10612120 | Howling Wolfman |
| 86 | 10622310 | Majestic Conquest |
| 87 | 10631110 | Crystalspawn |
| 88 | 10661310 | Advent of the Eld Tome |
| 89 | 10662110 | Venerating Dyer |
| 90 | 10701110 | Altaro Superfan |
| 91 | 10741310 | Apathetic Gaze |
| 92 | 10772310 | Blink Step |
| 93 | 10801120 | Reina, Timeless Wanderer |
| 94 | 10804110 | Alabaster Bahamut |
| 95 | 10804120 | Olivia, Proud Dark Angel |
| 96 | 10811110 | Marlone, Scales of the Past |
| 97 | 10813310 | Curiosity Abounds |
| 98 | 10814120 | Tia, Eternal Crystalian |
| 99 | 10821120 | Shaili, Prowling Assassin |
| 100 | 10851110 | Anisage, Clear Resolve |
| 101 | 10902110 | Blade Angel |
| 102 | 10911120 | Jungle Youth |
| 103 | 10921120 | Kindred Cavalrywoman |
| 104 | 10943310 | Artiglio |
| 105 | 10951110 | Ruthless Blitzer |
| 106 | 10962120 | Miraculous Al-mi'raj |
| 107 | 10974110 | Cutthroat, Fluxblade Convict |
| 108 | 11001110 | Exias, Angel of Love |
| 109 | 11002110 | Dynames, Angel of Piety |
| 110 | 11002210 | Scene of Deicide |
| 111 | 11003110 | Kyrios, Angel of Aspiration |
| 112 | 11003210 | Nacreheim, Utopian World |
| 113 | 11004110 | Rezeal, Goddess of Nacreheim |
| 114 | 11011110 | Debonair Dogsitter |
| 115 | 11011120 | Wolf Pack Lackey |
| 116 | 11011310 | Natural Reincarnation |
| 117 | 11012110 | Inquiring Mischief |
| 118 | 11012120 | Garden Elf |
| 119 | 11012310 | Untamed Testimony |
| 120 | 11013110 | Sleuth's Best Friend |
| 121 | 11013310 | Nosche's Interrogation |
| 122 | 11014110 | Nosche, Theriophone Detective |
| 123 | 11014120 | Heartening Hyphae |
| 124 | 11021110 | Guileless Newsie |
| 125 | 11021120 | Bejeweled Lady |
| 126 | 11021310 | Onward, Charge! |
| 127 | 11022110 | Cheeky Architect |
| 128 | 11022120 | Errant Knight |
| 129 | 11022310 | Dichotomous Forensics |
| 130 | 11023110 | Placid Dilettante |
| 131 | 11023310 | No Life's Cross-Examination |
| 132 | 11024110 | No Life, Dichotomous Detective |
| 133 | 11024120 | Almaelys, Affluent Strategist |
| 134 | 11031110 | Dedicated Aide |
| 135 | 11031120 | Wily Witch |
| 136 | 11031310 | Atelier Relocation |
| 137 | 11032110 | Leisurely Attendant |
| 138 | 11032120 | Ruler of Tempests |
| 139 | 11032310 | Discerning Melody |
| 140 | 11033110 | Dramatic Assistant |
| 141 | 11033310 | Noeinhowell's Interrogation |
| 142 | 11034110 | Noeinhowell, Hymnodic Detective |
| 143 | 11034120 | Infernal Chimera |
| 144 | 11041110 | Obliviationist Marauder |
| 145 | 11041120 | Freezing Icenewt |
| 146 | 11041310 | Dance of the Waterwyrm |
| 147 | 11042110 | Obliviationist Smuggler |
| 148 | 11042120 | Dragonewt Scout |
| 149 | 11042310 | Collection Manifest |
| 150 | 11043110 | Obliviationist Mugger |
| 151 | 11043310 | Bird's-Eye View |
| 152 | 11044110 | Leizaut, Calamity of Obliviation |
| 153 | 11044120 | Jerva, Wyrm Unyielding |
| 154 | 11051110 | Diligent Undertaker |
| 155 | 11051120 | Vengeful Capra |
| 156 | 11051310 | Runaway Souls |
| 157 | 11052110 | Solemn Gravekeeper |
| 158 | 11052120 | Restive Centaur |
| 159 | 11052310 | Last Will and Testament |
| 160 | 11053110 | Attending Amanuensis |
| 161 | 11053310 | Nocturne's Interrogation |
| 162 | 11054110 | Nocturne, Postmortem Detective |
| 163 | 11054120 | Gremory, Doom Dispeller |
| 164 | 11061110 | Desolationist Refiner |
| 165 | 11061120 | Combative Monk |
| 166 | 11061310 | Solitary Cultivation |
| 167 | 11062110 | Desolationist Tamer |
| 168 | 11062120 | Winged Accordionist |
| 169 | 11062310 | Destructive Propagation |
| 170 | 11063110 | Desolationist Rehabilitator |
| 171 | 11063310 | Fruitless Testimony |
| 172 | 11064110 | Lapinette, Calamity of Desolation |
| 173 | 11064120 | Parareligious Idol |
| 174 | 11071110 | Extinctionist Majordomo |
| 175 | 11071120 | Otherworldly Intruder |
| 176 | 11071310 | Incohesive Construction |
| 177 | 11072110 | Extinctionist Socialite |
| 178 | 11072120 | Bestial Beamcannoneer |
| 179 | 11072310 | Hand of Extinction |
| 180 | 11073110 | Extinctionist Dandy |
| 181 | 11073310 | Calamity in Custody |
| 182 | 11074110 | Lineage, Calamity of Extinction |
| 183 | 11074120 | Dimensional Wanderer |
| 184 | 90001110 | Goblin |
| 185 | 90001210 | Divine Evidence |
| 186 | 90004110 | Silent Rider |
| 187 | 90004120 | Servant of Cocytus |
| 188 | 90004130 | Demon of Purgatory |
| 189 | 90004310 | Astaroth's Reckoning |
| 190 | 90011110 | Fairy |
| 191 | 90014110 | Eve, Blade of Crystalia |
| 192 | 90021110 | Knight |
| 193 | 90021120 | Steelclad Knight |
| 194 | 90021130 | Naht's Henchman |
| 195 | 90022110 | Wretch |
| 196 | 90024310 | Remnant of Hollowness |
| 197 | 90031110 | Clay Golem |
| 198 | 90031120 | Guardian Golem |
| 199 | 90031130 | Paper Shikigami |
| 200 | 90031140 | Demonic Shikigami |
| 201 | 90032110 | Onion Patch |
| 202 | 90034120 | Noble Shikigami |
| 203 | 90041110 | Fire Drake Whelp |
| 204 | 90041120 | Vastwing Dragon |
| 205 | 90041130 | Majestic Megalorca |
| 206 | 90043110 | Otohime's Bodyguard |
| 207 | 90044110 | Supreme Golden Dragon |
| 208 | 90044120 | Supreme Silver Dragon |
| 209 | 90044310 | Whitefrost Whisper |
| 210 | 90044320 | Fangs of Ardent Destruction |
| 211 | 90051110 | Skeleton |
| 212 | 90051120 | Bat |
| 213 | 90054130 | One-Tailed Fox |
| 214 | 90061110 | Holy Falcon |
| 215 | 90061120 | Holyflame Tiger |
| 216 | 90061130 | Regal Falcon |
| 217 | 90061140 | Bunnies of Desolation |
| 218 | 90064110 | Holy Cavalier |
| 219 | 90064210 | Rings of Moonlight |
| 220 | 90064310 | Torrent of Despair |
| 221 | 90071140 | Ancient Artifact |
| 222 | 90071150 | Mystic Artifact |
| 223 | 90071160 | Radiant Artifact |
| 224 | 90072110 | Striker Artifact |
| 225 | 90072120 | Fortifier Artifact |
| 226 | 90074120 | Lloyd |
| 227 | 90074130 | Victoria |
| 228 | 90074140 | Imari's Little Buddies |

---

## 四、三张最长卡片的原文 ↔ AST

### 卡 10164110 · Rodeo, Anathema of Judgment

| 属性 | 值 |
|---|---|
| 费用 | 7 |
| 攻/血 | 5 / 5 |
| 解析问题 | ['清单与文本条数不一致（skills=6，文本块=2），改用文本自判定'] |

#### 英文原文（逐句）

| # | 时机 | 英文原句 |
|---|---|---|
| 1 | Fanfare | Select a card in your hand and discard it. Summon 3 random differently named amulets that cost 3 or less from your deck. |
| 2 | Fanfare | Select a card in your hand and discard it. Summon 3 random differently named amulets that cost 3 or less from your deck. |
| 3 | Static | Super-Evolve: Destroy a random enemy follower with the highest attack. Deal 1 damage to all enemy followers. |

#### 实际 AST

```json
{
 "$type": "AbilitySet",
 "Normal": [
  {
   "$type": "Ability",
   "Timings": [
    "Play"
   ],
   "Condition": {
    "$type": "True"
   },
   "Costs": [],
   "Body": [
    {
     "$type": "ZoneMove",
     "Verb": "Discard",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Hand",
      "Where": {
       "$type": "True"
      },
      "Mode": "Choose",
      "Count": {
       "$type": "Const",
       "Scalar": 1
      },
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": false
     },
     "CardId": 0,
     "CardName": "",
     "TokenName": ""
    },
    {
     "$type": "ZoneMove",
     "Verb": "SummonCard",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Board",
      "Where": {
       "$type": "True"
      },
      "Mode": "All",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": true
     },
     "CardId": 0,
     "CardName": "random differently named amulets that cost 3 or less from your deck",
     "TokenName": "",
     "Count": {
      "$type": "Const",
      "Scalar": 3
     }
    }
   ],
   "SourceLine": 0,
   "Raw": "Fanfare: Select a card in your hand and discard it. Summon 3 random differently named amulets that cost 3 or less from your deck.",
   "IsResident": false
  }
 ],
 "Evolved": [],
 "SuperEvolved": [
  {
   "$type": "Ability",
   "Timings": [
    "SuperEvolve"
   ],
   "Condition": {
    "$type": "True"
   },
   "Costs": [],
   "Body": [
    {
     "$type": "ZoneMove",
     "Verb": "Destroy",
     "Target": {
      "$type": "Target",
      "Owner": "Opponent",
      "Zone": "Board",
      "Where": {
       "$type": "And",
       "Items": [
        {
         "$type": "CardType",
         "CardType": "Follower",
         "Owner": "Self"
        },
        {
         "$type": "StatCompare",
         "Property": "Attack",
         "Compare": "Eq",
         "Right": {
          "$type": "Property",
          "Property": "Attack",
          "Scope": "Board",
          "Where": {
           "$type": "StatCompare",
           "Property": "Attack",
           "Compare": "Ge",
           "Right": {
            "$type": "Const",
            "Scalar": 99
           },
           "Owner": "Opponent"
          }
         },
         "Owner": "Opponent"
        }
       ]
      },
      "Mode": "Random",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": true
     },
     "CardId": 0,
     "CardName": "",
     "TokenName": ""
    },
    {
     "$type": "Damage",
     "Verb": "Damage",
     "Target": {
      "$type": "Target",
      "Owner": "Opponent",
      "Zone": "Board",
      "Where": {
       "$type": "CardType",
       "CardType": "Follower",
       "Owner": "Self"
      },
      "Mode": "All",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": true
     },
     "Amount": {
      "$type": "Const",
      "Scalar": 1
     },
     "IsAbility": true
    }
   ],
   "SourceLine": 0,
   "Raw": "Super-Evolve: Destroy a random enemy follower with the highest attack. Deal 1 damage to all enemy followers.",
   "IsResident": false
  }
 ]
}
```

---

### 卡 10923110 · Roughwater First Mate

| 属性 | 值 |
|---|---|
| 费用 | 5 |
| 攻/血 | 3 / 3 |
| 解析问题 | ['清单与文本条数不一致（skills=8，文本块=3），改用文本自判定'] |

#### 英文原文（逐句）

| # | 时机 | 英文原句 |
|---|---|---|
| 1 | Fanfare | Select an enemy follower on the field and deal it 3 damage. Summon a Dread Pirate's Flag. |
| 2 | Fanfare | Select an enemy follower on the field and deal it 3 damage. Summon a Dread Pirate's Flag. |
| 3 | Evolve | Replicate the effects of this card's Fanfare ability. |
| 4 | Static | Super-Evolve: Add a Gilded Blade and Gilded Necklace to your hand and set their costs to 0. |

#### 实际 AST

```json
{
 "$type": "AbilitySet",
 "Normal": [
  {
   "$type": "Ability",
   "Timings": [
    "Play"
   ],
   "Condition": {
    "$type": "True"
   },
   "Costs": [],
   "Body": [
    {
     "$type": "Damage",
     "Verb": "Damage",
     "Target": {
      "$type": "Target",
      "Owner": "Opponent",
      "Zone": "Board",
      "Where": {
       "$type": "CardType",
       "CardType": "Follower",
       "Owner": "Self"
      },
      "Mode": "Choose",
      "Count": {
       "$type": "Const",
       "Scalar": 1
      },
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": false
     },
     "Amount": {
      "$type": "Const",
      "Scalar": 3
     },
     "IsAbility": true
    },
    {
     "$type": "ZoneMove",
     "Verb": "SummonCard",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Board",
      "Where": {
       "$type": "True"
      },
      "Mode": "All",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": true
     },
     "CardId": 90021210,
     "CardName": "Dread Pirate's Flag",
     "TokenName": "",
     "Count": {
      "$type": "Const",
      "Scalar": 1
     }
    }
   ],
   "SourceLine": 0,
   "Raw": "Fanfare: Select an enemy follower on the field and deal it 3 damage. Summon a Dread Pirate's Flag.",
   "IsResident": false
  }
 ],
 "Evolved": [
  {
   "$type": "Ability",
   "Timings": [
    "Evolve"
   ],
   "Condition": {
    "$type": "True"
   },
   "Costs": [],
   "Body": [
    {
     "$type": "InvokeSkill",
     "Verb": "InvokeSkill",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Board",
      "Where": {
       "$type": "IsSelf"
      },
      "Mode": "First",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": false
     },
     "Replicate": "Replicate the effects of this card's Fanfare ability",
     "Timings": [
      "Play"
     ]
    }
   ],
   "SourceLine": 0,
   "Raw": "Evolve: Replicate the effects of this card's Fanfare ability.",
   "IsResident": false
  }
 ],
 "SuperEvolved": [
  {
   "$type": "Ability",
   "Timings": [
    "SuperEvolve"
   ],
   "Condition": {
    "$type": "True"
   },
   "Costs": [],
   "Body": [
    {
     "$type": "ZoneMove",
     "Verb": "UpdateDeck",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Hand",
      "Where": {
       "$type": "True"
      },
      "Mode": "All",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": true
     },
     "CardId": 90021310,
     "CardName": "Gilded Blade",
     "TokenName": "",
     "Count": {
      "$type": "Const",
      "Scalar": 1
     }
    }
   ],
   "SourceLine": 0,
   "Raw": "Super-Evolve: Add a Gilded Blade and Gilded Necklace to your hand and set their costs to 0.",
   "IsResident": false
  }
 ]
}
```

---

### 卡 10703210 · City of Babelon

| 属性 | 值 |
|---|---|
| 费用 | 1 |
| 攻/血 | 0 / 0 |
| 解析问题 | ['清单与文本条数不一致（skills=14，文本块=6），改用文本自判定', '选项行缺少 following 声明块（卡 10703210）：4 个选项'] |

#### 英文原文（逐句）

| # | 时机 | 英文原句 |
|---|---|---|
| 1 | Static | 1. Deal 2 damage to a random enemy follower. |
| 2 | Static | 2. Restore 2 defense to your leader. |
| 3 | Static | 3. Deal 2 damage to the enemy leader. Destroy this card. |
| 4 | Act | Select a card in your hand and discard it. Delay the count of this amulet by 1. |
| 5 | Act | Select a card in your hand and discard it. Delay the count of this amulet by 1. |

#### 实际 AST

```json
{
 "$type": "AbilitySet",
 "Normal": [
  {
   "$type": "Ability",
   "Timings": [],
   "Condition": {
    "$type": "True"
   },
   "Costs": [],
   "Body": [
    {
     "$type": "Keyword",
     "Verb": "None",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Board",
      "Where": {
       "$type": "IsSelf"
      },
      "Mode": "First",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": false
     },
     "Keyword": "Countdown (1)",
     "IsRestriction": false
    }
   ],
   "SourceLine": 0,
   "Raw": "Countdown (1)",
   "IsResident": true
  },
  {
   "$type": "Ability",
   "Timings": [
    "Play"
   ],
   "Condition": {
    "$type": "True"
   },
   "Costs": [],
   "Body": [
    {
     "$type": "SelectModes",
     "Verb": "Choice",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Board",
      "Where": {
       "$type": "IsSelf"
      },
      "Mode": "First",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": false
     },
     "Options": [
      [
       {
        "$type": "Damage",
        "Verb": "Damage",
        "Target": {
         "$type": "Target",
         "Owner": "Opponent",
         "Zone": "Board",
         "Where": {
          "$type": "CardType",
          "CardType": "Follower",
          "Owner": "Self"
         },
         "Mode": "Random",
         "MinCount": 0,
         "Sort": "None",
         "SortDescending": false,
         "RequireNonEmpty": true
        },
        "Amount": {
         "$type": "Const",
         "Scalar": 2
        },
        "IsAbility": true
       }
      ],
      [
       {
        "$type": "Heal",
        "Verb": "Heal",
        "Target": {
         "$type": "Target",
         "Owner": "Self",
         "Zone": "Board",
         "Where": {
          "$type": "CardType",
          "CardType": "Leader",
          "Owner": "Self"
         },
         "Mode": "All",
         "MinCount": 0,
         "Sort": "None",
         "SortDescending": false,
         "RequireNonEmpty": true
        },
        "Amount": {
         "$type": "Const",
         "Scalar": 2
        }
       }
      ],
      [
       {
        "$type": "Damage",
        "Verb": "Damage",
        "Target": {
         "$type": "Target",
         "Owner": "Opponent",
         "Zone": "Board",
         "Where": {
          "$type": "CardType",
          "CardType": "Leader",
          "Owner": "Self"
         },
         "Mode": "Choose",
         "Count": {
          "$type": "Const",
          "Scalar": 1
         },
         "MinCount": 0,
         "Sort": "None",
         "SortDescending": false,
         "RequireNonEmpty": true
        },
        "Amount": {
         "$type": "Const",
         "Scalar": 2
        },
        "IsAbility": true
       }
      ],
      [
       {
        "$type": "ZoneMove",
        "Verb": "Destroy",
        "Target": {
         "$type": "Target",
         "Owner": "Self",
         "Zone": "Board",
         "Where": {
          "$type": "IsSelf"
         },
         "Mode": "First",
         "MinCount": 0,
         "Sort": "None",
         "SortDescending": false,
         "RequireNonEmpty": false
        },
        "CardId": 0,
        "CardName": "",
        "TokenName": ""
       }
      ]
     ],
     "Count": {
      "$type": "Const",
      "Scalar": 1
     }
    },
    {
     "$type": "Choose",
     "Verb": "Choice",
     "Target": {
      "$type": "Target",
      "Owner": "Self",
      "Zone": "Board",
      "Where": {
       "$type": "IsSelf"
      },
      "Mode": "First",
      "MinCount": 0,
      "Sort": "None",
      "SortDescending": false,
      "RequireNonEmpty": false
     },
     "Options": [
      [
       {
        "$type": "Damage",
        "Verb": "Damage",
        "Target": {
         "$type": "Target",
         "Owner": "Opponent",
         "Zone": "Board",
         "Where": {
          "$type": "CardType",
```

---

---

## 五、缺失的 10 种动作类型（需补执行器）

这些不是「解析失败」，而是**解析出来了、但引擎没有对应的执行器**。

| 动作类型 | 英文句式样例 | 语义 | 需补的内容 |
|---|---|---|---|
| Reanimate | `Reanimate (2).` | 从墓地随机召唤一个 N 费以下的随从 | 需要墓地查询 + 随机选择 + 召唤 |
| RestorePlayPoint | `Recover 3 play points.` | 回复 N 点 PP | 引擎有 PP 但无此动作 |
| MultiAttack | `Can attack 2 times per turn.` | 本回合可攻击 N 次 | `AttackLimit` 字段已存在，缺动作入口 |
| ReturnToDeck | `Select a card in your hand and return it to deck.` | 手牌洗回牌库 | `MoveByVerb` 有 `UpdateDeck`，但此 kind 未接 |
| AdvanceCountdown | `Advance this amulet's count by 2.` | 护符倒计时推进 N | 缺动作 |
| Spellboost | `Spellboost your hand 2 times.` | 手牌增幅 N 次 | `SpellCharge` 字段已存在，缺动作 |
| Transform | `Transform into X.` | 变形为另一张卡 | `TransformAction` 存在但未实现卡号替换 |
| ReturnToHand | `return it to hand` | 回手 | `Verb.ReturnCard` 已有，此 kind 未接 |
| CreateDeck | `Replace your deck with the Apocalypse Deck.` | 整副替换 | 缺整套牌组替换 |
| Nothing | `Increase your Combo by 1.` | 解析成空动作（**兜底**）| ⚠️ **这是真的兜底** |

> ⚠️ `Nothing` 出现 2 次，代表解析器**没看懂这句话**，直接给了空动作。
> 这是本次审计发现的唯一「兜底」情况，其余 67 个都是有语义但无执行器。

---

## 六、228 张无英文数据的卡（性质判断）

这 228 张卡的 `problems` 字段里通常写着：

> `清单与文本条数不一致（skills=N，文本块=M），改用文本自判定`

说明它们**有卡面文本，但英文解析没有产出结构化效果**。

这些卡的 AST 要么为空，要么来自日文/其他来源，
**在引擎里表现为「没有效果」，但卡面其实有效果 —— 这是最危险的一类静默缺失。**
