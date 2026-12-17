# Third-Party Open-Source Data & Library Licenses

This project (`hsk-master-webapp`) incorporates open-source linguistic datasets and stroke graphics in compliance with their respective licenses (verified by ADLC 3.1 Phase 0 Discovery License Gate):

1. **Complete HSK Vocabulary (`drkameleon/complete-hsk-vocabulary`)**
   - **License:** MIT License
   - **Source:** https://github.com/drkameleon/complete-hsk-vocabulary
   - **Usage:** HSK 2.0 (Levels 1–6) and HSK 3.0 (Levels 1–6) vocabulary lists, simplified/traditional forms, Pinyin transcriptions, parts of speech, frequency rankings, and CC-CEDICT derived meanings (CC BY-SA 4.0).

2. **Make Me a Hanzi (`skishore/makemeahanzi`)**
   - **Graphics Data (`graphics.txt` — SVG stroke paths & medians):** Arphic Public License (derived from Arphic Technology Co., Ltd. fonts, 1999). Kept strictly as separable static stroke data under `src/server/data/hanzi_strokes_v2.json.gz`.
   - **Dictionary Data (`dictionary.txt` — radicals & decompositions):** GNU Lesser General Public License v3 (LGPL-3.0).
   - **Source:** https://github.com/skishore/makemeahanzi

3. **UniUnihan DB / Han-Viet Readings (`garfieldnate/uniunihan-db`)**
   - **License:** Apache License 2.0 (incorporating Unicode Unihan `kVietnamese` & WinVNKey Lê Sơn Thanh Hán-Việt database).
   - **Source:** https://github.com/garfieldnate/uniunihan-db

4. **CC-CEDICT**
   - **License:** Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)
   - **Source:** https://www.mdbg.net/chinese/dictionary?page=cc-cedict
