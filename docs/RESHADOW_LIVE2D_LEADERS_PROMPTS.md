# Reshadow Live2D 主战者生图 Prompt 清单（适配 `live2d-forge`）

> **配套设计稿**：`docs/RESHADOW_LIVE2D_LEADERS_DESIGN.md`  
> **目标用途**：直接用于生图模型（GPT-Image / Flux / Midjourney / Niji / SDXL-Illustrious 等）产出**单图直出 Live2D** 的源立绘，随后送入 `live2d-forge` 自动拆件、补底与绑骨。

---

## 一、通用画风与 `live2d-forge` 约束说明

- **推荐画幅比例**：`2:3` 或 `3:4` 竖图（例如 `1024×1536` 或 `1152×1536`），保证七分身（头顶留白 + 大腿中部截断）构图完整。
- **所有 8 条 Prompt 均内置以下 `live2d-forge` 友好约束**：
  1. **画风锚定**：对标卡米拉参考图的半厚涂精致暗黑奇幻日系二次元（`semi-painterly refined dark fantasy anime illustration, muted desaturated cool-gray atmospheric palette, exquisite porcelain skin, slender proportions, soft cinematic studio lighting`）。
  2. **构图与遮挡**：正面或极微侧站姿（`facing viewer, upright front-facing standing pose`），**双手自然垂落/轻放身侧，绝不遮挡脸部、嘴唇、下巴与胸口**。
  3. **纯色背景**：`plain solid neutral light-gray studio background, zero scenery, no floating petals or particles`，极大降低 `live2d-forge` 扣图和补底误差。
  4. **通用 Negative Prompt**（如使用支持负面词的模型，建议全部附加）：
     ```text
     hand near face, fingers on lips, touching face, covering mouth, occluded face, complex background, castle, candles, floating petals, dust particles, dramatic dutch angle, extreme perspective, back view, side profile, cropped head, cut off hat, chibi, thick cel-shaded outlines, oversaturated neon colors, extra arms, deformed hands, text, watermark, signature
     ```

---

## 二、8 职业主战者英文 Prompt（可直接复制使用）

### 1. 精灵 · 希尔芙蕾雅（Sylfreya）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo female elf princess, Sylfreya, thigh-up upright front-facing standing pose facing the viewer, arms relaxed at sides, hands completely away from face. Ethereal long flowing pure-white hair with soft natural waves, delicate pointed elf ears, luminous pale-gold eyes, compassionate serene and divine expression with gentle righteousness. Wearing an airy off-shoulder halter-neck pure white sheer silk goddess gown with tasteful skin exposure showing collarbone, shoulders, subtle side-waist cutouts, and high-slit layered petal-like white chiffon skirt; strictly white and crimson-red color scheme with zero green—vivid vermilion-red silk ribbons at the collar, waist sash, and flowing crimson-red streamers, tiny red autumn leaf ornaments, a teardrop ruby brooch at the collarbone, a slender minimalist golden branch circlet on her head, and a delicate filigree silver-gold bracer on one forearm. Her right hand lightly holds the hilt of an ornate silver rapier with a thorny rosebud guard and a long crimson tassel resting vertically along her right side, completely clear of her torso and face. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

### 2. 皇家护卫 · 克莱尔（Claire）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo young female royal guard captain, Claire, thigh-up upright front-facing standing pose facing the viewer, arms relaxed naturally at her sides, hands completely away from face. Sleek straight silver-white hair parted cleanly with a neat low knightly braid behind her back (not a high ponytail), clear sapphire-blue eyes, dignified confident expression with a hint of proud tsundere composure. Wearing a tailored European royal guard dress uniform in royal blue, ivory white, and regal gold: crisp ivory high-collar shirt with a deep royal-blue silk ribbon tie, form-fitting royal-blue double-breasted cropped military jacket with stiff gold-tasseled epaulettes and a golden lion crest medal on the chest, an asymmetrical royal-blue half-cape with gold trim and white lining draped over one shoulder fastened by a fine gold chain across the collarbone, white fitted leather knight gloves, and a gold-buckled waist belt. No handheld weapon. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

### 3. 巫师 · 玛露（Malu）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo gentle young female witch, Malu, thigh-up upright front-facing standing pose facing the viewer, hands resting softly down near her waist completely away from face and chest. Soft slightly fluffy chestnut-brown long hair, warm clear amber-brown eyes, innocent gentle airheaded soft smile. Wearing a simple humble crimson-red wizard robe made of soft matte wool-linen fabric—no dress skirt, no ornate jewelry, and no gemstones on the clothing—with minimalist off-white and dark brown trim along the collar and wide sleeves, over a plain cream high-collar inner shirt. A slightly tilted, soft droopy plain red pointed witch hat on her head, and a single modest plump burlap drawstring pouch tied plainly at her waist. No handheld staff or weapon. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

### 4. 龙族 · 维拉蕾丝（Velarys）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo commanding mature black-dragon woman, Velarys, thigh-up upright front-facing standing pose facing the viewer, hands completely away from face. Long straight jet-black hair, sharp glowing crimson-red eyes, a pair of elegant swept-back obsidian black dragon horns with subtle dark-gold and ember-red ridges, proud imperious mature expression. Wearing sculpted black valkyrie dragon armor balancing heavy majesty and tasteful allure: off-shoulder design with a sleek diamond cutout across the collarbone and upper chest, fitted obsidian spiked pauldrons and dark breastplate with faint molten-red fissure lines, subtle side-waist skin exposure framed by dark leather straps, black forearm gauntlets, and a long crimson-and-gold trimmed swallowtail battle skirt with dramatic high side slits revealing long legs. A menacing black iron dragon lance with a dark crimson tassel stands vertically beside her right side, lightly steadied by her right hand, never crossing her face or torso. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

### 5. 死灵法师 · 莉可（Lico）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo lively clumsy young apprentice necromancer girl, Lico, thigh-up upright front-facing standing pose facing the viewer, arms relaxed at sides, hands completely away from face. Long pale lavender-purple hair with a slightly crooked cute little ghost hairpin, bright grayish-violet eyes, earnest slightly flustered youthful expression. Wearing a sleek, lightweight, agile apprentice outfit designed for running errands—minimal fabric, no bulky cloak, no heavy dress—consisting of a fitted sleeveless off-shoulder dark charcoal-and-muted-purple cropped tunic top with a slightly crooked collar ribbon, practical dark short pants with a leather thigh strap, and a trim utility waist belt neatly holding two slightly askew paper talismans and a tiny glass potion vial. A small round translucent pale-cyan chibi ghost floats cleanly just outside her left shoulder with clear separation from her hair and face. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

### 6. 吸血鬼 · 卡米拉（Carmilla）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo alluring dangerous vampire progenitor woman, Carmilla, thigh-up upright front-facing standing pose facing the viewer, both arms relaxed naturally at her sides resting lightly against her cloak, hands completely away from her face and lips. Voluminous slightly windswept silver-white high ponytail tied with a black silk ribbon and small silver bat hairpin, half-lidded seductive crimson-red eyes, pale porcelain skin, faint dangerous smirk showing a tiny hint of vampire fangs. Wearing a sleek minimalist black gothic evening outfit—no bulky skirts or heavy frills: a fitted black high-collar halter-neck thin-strap mini dress with a single ornate silver-framed diamond ruby brooch at the chest, dramatic high side slits with sleek black leather thigh garter straps, and a long outer-black inner-crimson cloak draped languidly off her shoulders around her elbows. Accented with long dangling silver-and-ruby earrings, delicate silver wrist chains, and crimson-red nails. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

### 7. 主教 · 安洁莉卡（Angelica）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo alluring succubus nun, Angelica, thigh-up upright front-facing standing pose facing the viewer, hands gently folded low near her waist completely away from face and chest. Long soft pale-blonde hair, captivating amethyst-purple eyes, a pair of small sleek dark-purple curved succubus horns emerging cleanly through a classic black gold-trimmed nun veil, serene yet subtly teasing smile. Wearing a contrasting dark-holy succubus nun habit: crisp white nun collar and a golden cross pendant at the chest, tightly corseted black-and-gold nun dress with tasteful refined black lace cutouts at the upper chest and waist sides, and a high-slit long black skirt hinting at dark purple-black stockings. A slender dark succubus tail with a spade-heart tip curls out cleanly to one side behind her hip, and a pair of small dark-purple bat wings sit neatly behind her shoulders without cluttering her silhouette. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

### 8. 复仇者 / 超越者 · 罗谢尔（Rochelle）
```text
Masterpiece semi-painterly dark fantasy anime character illustration, refined muted cool-gray atmospheric shading, exquisite slender proportions, Live2D standing sprite ready. Solo emotionless kuudere transcendent maiden, Rochelle, thigh-up upright front-facing standing pose facing the viewer, arms relaxed straight at sides, hands completely away from face. Long cool pale-mint sage-green straight hair, calm detached crimson-red eyes, serene porcelain expressionless face radiating overwhelming ancient divinity. Wearing an ultra-minimalist pure-white divine flowing robe with graceful natural fabric drape—zero sci-fi armor, zero mechanical parts—accented with solemn, regal Warhammer-Emperor-inspired Imperial Gold details: intricate heavy metallic gold laurel and sunburst embroidery along the collar, shoulders, and a long white vertical stole hanging down the front, plus a slender golden chain belt. Floating cleanly behind her head (without overlapping her face) is a solemn, radiant metallic Imperial Gold iron-halo sunburst crown ring. Clean crisp silhouette, plain solid neutral light-gray studio background, no scenery, no floating particles, soft studio lighting.
```

---

## 三、生图与导入 `live2d-forge` 实战小贴士

1. **图生图锁画风（强烈推荐）**：如果你用的生图模型支持参考图（如 GPT-Image / Midjourney `--sref` / Flux IP-Adapter），**直接把你的卡米拉参考图设为风格参考**，再配上面的 Prompt，8 个人画风一致性会瞬间拉满。
2. **首张样板验证**：建议先拿 **卡米拉** 或 **罗谢尔** 生成 1 张图，确认：
   - 头发和背景边缘干净无噪点；
   - 嘴唇/下巴/双眼无任何头发硬遮挡或手部遮挡；
   - 直接跑一遍 `live2d-forge` 看看 `layer_ir.json` 的自动拆件和弹簧物理效果，再批量出其余 7 位。
