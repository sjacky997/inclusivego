# InclusiveGo 共融智遊｜場地資料包

海洋公園 17 個設施的資料契約，供行程規劃、行前故事與地圖使用。

**兩個入口**：`index.html` 是七題問卷與路線頁（需 `python3 serve.py` 才有資料）；`map.html` 是全園互動地圖（單檔、`file://` 直接可開，底圖另需 `assets/map/` 同層）。問卷頁右上角有「全園地圖 ↗」可跳轉。

**資料只有一份**：`data/facilities.json`。`index.html` 啟動時讀取它，不再內嵌副本。

## 檔案與分工

| 路徑 | 內容 | 誰會改 |
|---|---|---|
| `data/facilities.json` | 17 筆設施資料（唯一來源） | 公園同事、團隊 |
| `schema/facilities.schema.json` | 欄位規則（型別、範圍、必填） | 開發者 |
| `scripts/validate.py` | 驗證腳本 | 開發者 |
| `serve.py` | 本地伺服器（開站前先驗證） | 開發者 |
| `index.html` | 前端單頁 | 開發者 |
| `solver/planner.py` | 行程求解器（純函數） | 開發者 |
| `tests/test_planner.py` | 求解器不變量測試 | 開發者 |
| `data/pois.json` | 餐飲 8＋洗手間 19（地圖設施圖層的來源） | 開發者 |
| `data/official/dining.json`、`facilities.json` | 園方官方地圖資料原樣存檔（供重算） | 不手改 |
| `scripts/build_pois.py` | 由官方檔重算 `data/pois.json` | 開發者 |
| `.github/workflows/data-validate.yml` | CI，push 時驗證資料並跑測試 | 開發者 |

## 常用指令

```bash
python3 -m pip install -r requirements.txt   # 首次
python3 scripts/validate.py                  # 驗證資料
python3 serve.py                             # 驗證通過後開站
bash scripts/reproduce.sh                    # 五步全跑（含穩健度基準）
python3 scripts/build_pois.py                # 由官方檔重算 pois.json
python3 scripts/build_map.py                 # 重新生成 map.html
```

## 一筆資料長這樣

```json
{
  "id": "crocodile_park",
  "name": "鱷園",
  "zone": "正門外",
  "duration": { "min": 10, "max": 15, "approx": false },
  "sensory": { "sound": 1, "light": 3, "crowd": 1, "enclosed": 3,
               "smell": 1, "cold": 3, "wet": 1, "motion": 1 },
  "story": { "experience": "我會進入一個較小的動物展館……", "prep": "我可以戴帽……" },
  "point": { "x": 568, "y": 1581, "map_ref": "oceanpark-full-tc-2678x2190" },
  "access": { "step_free": null, "quiet_room": null, "queue_required": null,
              "exit_ease": null, "staff_interaction": null },
  "walk_min": 1,
  "legacy_rank": 0
}
```

## 欄位說明

| 欄位 | 意思 | 注意 |
|---|---|---|
| `id` | 穩定識別碼，snake_case | 發布後不改，改名等於換一個景點 |
| `zone` | 所屬區域 | 必須是四個區域之一，求解器按此分區 |
| `duration.min/max` | 建議停留時間（分鐘） | 要有數值，不能是「10–15 分鐘」這種文字 |
| `duration.approx` | 是否約數 | 原資料寫「約」的填 `true` |
| `sensory` | 八個感官維度，1 低、3 中、5 高（名義 1–5，實務只用 1/3/5） | 判準見 [`docs/sensory-rubric.md`](docs/sensory-rubric.md) |
| `story.experience` | 我會經歷甚麼 | 第一人稱，事實不得由 AI 改寫 |
| `story.prep` | 我可以怎樣準備 | 同上 |
| `point.x/y` | 底圖像素座標 | 換底圖必須同步換算 |
| `access` | 無障礙與現場條件 | **`null` 代表未核實**，見下 |
| `walk_min` | 由所屬區域入口沿動線步行至本站的累計分鐘 | 區內按 `legacy_rank` 遞增；求解器步行時間由此推算 |
| `legacy_rank` | 原 MVP 固定次序 | 只供對照，求解器不得使用 |

## `null` 是甚麼意思

`access` 的五個欄位全部是 `null`，意思是**尚未核實**，不是「沒有」。

介面遇到 `null` 必須顯示「未確認」，不能當成 `false`。把「不知道」講成「不行」，會讓使用者白白放棄一個其實可行的景點。

## 改資料的流程

1. 只改 `data/facilities.json`，不要動 `index.html`。
2. 跑 `python3 scripts/validate.py`，看到「0 個錯誤」才繼續。
3. 跑 `python3 serve.py`，開站實際看畫面。
4. `git add`、`git commit`、`git push`，CI 會再驗一次。

驗證不通過時，`serve.py` 會直接拒絕啟動，並指出是第幾筆、哪個欄位出錯。

## 求解器

```bash
python3 -m solver.planner --budget 240 --avoid sound,crowd --handling avoid-high --rest 45 --meal snack
python3 -m unittest discover -s tests -v
```

`--handling` 四種：`avoid-high`（剔 ≥5）、`avoid-medium`（剔 ≥4，「中」保留）、`warn-only`（全部保留只提醒）、`decide-later`（不剔除）。`--priority` 三種：`low-stimulation`、`less-walking`、`more-interest`。

輸出包含每一站的理由、休息與用餐插入位置、以及被排除的景點與原因。區域順序固定（正門外 → 夢幻水都 → 亞洲動物天地 → 威威天地），不會跳區回頭。

實測：p95 延遲 0.3 毫秒，跨區動態規劃轉移 75 次。

感官門檻的判準與改動理由見 [`docs/sensory-rubric.md`](docs/sensory-rubric.md)；四個避開模式（含 `warn-only` 與 `decide-later` 的唯一差別）見 [`docs/handling-semantics.md`](docs/handling-semantics.md)；一鍵重現（驗證＋測試＋固定輸入雜湊＋穩健度數字＋前端語法）跑 `bash scripts/reproduce.sh`。

感官估值有多不確定、哪幾格在支撐路線，跑 `python3 scripts/sim_sensory.py`；結果寫在 [`docs/sensory-robustness.md`](docs/sensory-robustness.md)。報告裡的數字有回歸護欄：`python3 scripts/sim_check.py` 會比對 `scripts/expected_sim.json`，數字變了這一步就紅。

## 前端如何取得路線

`serve.py` 提供 `POST /api/plan`，頁面不再自行排序，只負責顯示求解結果。

```
POST /api/plan
{
  "budget_min": 240,
  "triggers": ["sound", "crowd"],
  "handling": "avoid-high",
  "rest_interval": 45,
  "priority": "low-stimulation",
  "meal": "snack",
  "candidates": ["鱷園", "樹懶與好友", "..."]
}
```

回應包含 `stops`（含每站理由）、`breaks`、`planned_minutes`、`walk_minutes`、`duration_range`、`warnings`、`excluded`。

`planned_minutes` 的組成是四段相加：站點停留（平均 `duration`）＋ 步行 ＋ 休息 ＋ 用餐。`duration_range` 只算站點停留的最短／最長，不含步行與休息，因此摘要卡分開顯示「停留／步行／休息／用餐」，合計才是 `planned_minutes`。

步行時間的算法：每區按固定動線走，走過的路都算，故一區只需計「走到該區最深一站」的 `walk_min`；跨區再加 `zone_walk`（預設 8 分鐘）。

`zone_walk` 是**假設值**，未經實測，因此做成可調參數：請求可選傳 `"zone_walk": 12`，CLI 可用 `--zone-walk 12`，不傳則用 8。這樣可以用不同假設重跑同一情境，看「選站結果會不會變」——若 4／6／8／10／12 分鐘下選出的站點相同，結論就對這個假設不敏感。對照表由 `python3 scripts/sensitivity.py` 產生。

前端行為：提交問卷後自動請求路線；切換景點會重新求解；摘要卡顯示選中站數、預計分鐘、休息次數、未納入清單與排除原因。若未以 `serve.py` 啟動（例如直接雙擊 `index.html`），會顯示提示並暫時按舊次序排列。

測試：`python3 -m unittest discover -s tests -v`（48 條，含端點測試、handling 語義與 POI 圖層）。

一鍵重現：`bash scripts/reproduce.sh`（五步：資料契約 → 單元測試 → 固定輸入雜湊 → 穩健度基準 → 前端語法）。別人 clone 這份儲存庫跑同一條指令，應得到同一組數字；`scripts/expected_sim.json` 是穩健度基準，改動若使其不符，CI 的 `sim_check` 會以 1 退出。

## 全園地圖

園方回饋不要局部地圖。`map.html` 已改為海洋公園**整個園區**（海濱樂園＋高峰樂園），與官方地圖站 `map.oceanpark.com.hk` 同一張海報、同一套座標系：

- **座標系 2678×2190**，與官方 `assets/data/map_config.json` 的 `width`/`height` 完全一致。17 個設施的 `point.x/y` 直接取自官方 `attractions.json` 的景點座標（`crocoland`、`grand_aquarium`、`slc`…），因此標記落在官方圖上對應的 A/B/C/D 編號徽章上，不是目測對位。
- **底圖** `assets/map/oceanpark-tc.webp`（2678×2190、733 KB）：官方繁中全園海報原樣，由 `/tiles_tc/{z}/{row}/{col}.webp` 圖磚拼成 5410×4426 後縮製。官方缺 4 張圖磚（伺服器回 200 + SPA HTML 而非 404），已用上一層 z1 圖磚局部放大補齊。底部圖例留在海報裡（與官方站顯示一致），不另外做一份圖例 UI。
- **互動**：滿版顯示（`cover`）、以游標為中心滾輪縮放、拖曳、雙指 pinch、雙擊放大、`＋／−／⤢` 浮動鈕、鍵盤 `+ - 0 Esc`。
- **標記兩種形態**：拉近到 `scale / fitScale ≥ 1.28` 時圓點長成白色圓角卡（彩色標題條＋下方三角指向），與官方視覺語言一致；卡片模式下圓點縮到 16px 保留錨點。
- **分區膠囊**：全部 17／正門外 1／夢幻水都 5／亞洲動物天地 4／威威天地 7，各帶分區色點與數量。
- **建議動線**：按 `legacy_rank` 串起 17 站。整條路線寫成**單一條連續折線**（一個 `<path>`、一個 `M`），點按鈕時白底光暈與主線由同一個 `requestAnimationFrame` 迴圈推進 `stroke-dashoffset`（2.4 秒、`easeInOutQuad`），從第一站順序畫到尾。之所以堅持單一子路徑：`stroke-dashoffset` 的虛線圖樣是從整條路徑末端往前計算，一旦拆成多段 `M…L` 子路徑，尾段會先亮，看起來就像有第二條線自己跑。跨區轉移仍是虛線（示意不是步行），但改用一層 `mask` 遮罩，讓虛線跟著主線同一進度露出，不再獨立播放。`prefers-reduced-motion` 下只顯示最終狀態，不動畫。
- **點標記**會置中並放大，右側資訊卡顯示建議停留、步行銜接、八維感官、兩段故事，以及固定的「無障礙設施未核實」免責語。
- **手機（≤760px）**：頂欄拆成兩行，上面一行分區膠囊改為可橫向滑動（不再換行擠成兩層），下面一行放「餐飲 · 洗手間／建議路線／行程」；抽屜改為左右貼邊、起始位置 92px，不遮頂欄按鈕。

`index.html` 的結果頁嵌入同一張全園底圖（`viewBox="0 0 2678 2190"`，入口 `(631,1566)`，紅線 0→4 站），首頁不再內嵌 322 KB 的 base64 局部底圖，體積由 1.65 MB 降到 1.33 MB。

個人化路線會從虛擬起點**海洋公園入口 `(631,1566)`** 出發：`map.html` 讀到 `?route=` 時把入口串在景點之前，取景範圍（bbox）一併計入，並在入口畫一枚白邊綠點與「起點」二字。圓點刻意畫在線之後（layer 順序 `halo → line → startmark → startlabel`），否則會被白底光暈與主線蓋住；它與線一樣做反向縮放補償，縮放時尺寸不變。

結果頁的這張圖在手機上只有 264–319 px 寬，編號會看不清，因此整塊包成連結（`href="map.html?route=id,id,..."`），右上角加一枚「放大看 ↗」徽章，點一下直接進全園地圖檢視。`route` 參數帶的是這份行程的設施 `id`（按建議次序），`map.html` 讀到後會自動框住這條線、把非路線景點淡掉、把標記改編成 1／2／3（與結果頁次序一致），並重播一次動畫，完成後顯示「已載入你的 N 站建議路線」。沒有參數時就是原本的 17 站建議動線。底圖網址帶 `?v=2026.12.5`，換底圖時要同步改這個版本號，否則使用者瀏覽器會沿用舊快取。

`map.html` 是生成物，來源是 `data/facilities.json`：改資料後執行 `python3 scripts/build_map.py` 重新生成。

### 園內設施：餐飲與洗手間

地圖左側有一塊可收合的「園內設施」抽屜，兩頁：**餐飲 8**、**洗手間 19**。選一頁，地圖就只亮該類點位，17 個景點標記同步淡出；點列表或點地圖上的方塊都會置中並開資訊卡。按「只看地圖」可回到純景點視圖，給園方驗收「一比一」時用。

- 座標直接取自園方 `dining.json`、`facilities.json`，與景點同一套 2678×2190 座標系，不需換算。
- 官方把同一間廁所標了三次（洗手間／無障礙／育嬰室），座標完全重合。`scripts/build_pois.py` 按地點合併成 19 點，把「♿ 無障礙廁格」「🍼 育嬰室」「家庭洗手間」變成屬性——資料量不減，地圖上不疊三層。
- 中文名：餐飲用園方官網 `/tc/` 各餐廳頁的正式中文名（冰極餐廳、熊貓薈、水都餅店、海龍王餐廳、爐炭燒、灣景餐廳、麥當勞、海洋冰室）；洗手間按所在地點命名。
- 無障礙與育嬰室標示一律寫「園方標示」，不寫「已核實」，與 `access` 欄位的處理一致。

`tests/test_pois.py`（8 條）會擋下：重複 id、數量與宣告不符、座標跑出底圖、標了無障礙但官方檔沒有對應紀錄。

### 底圖授權（交付前必讀）

底圖取自海洋公園官方地圖站的公開圖磚，僅供本專案與園方內部評審使用。若要公開發佈、上架或交付園方以外的第三方，需先取得園方書面授權；否則應改為 `iframe` 直接嵌入官方地圖站，或由園方提供原始底圖檔。`assets/map/oceanpark-tc.webp` 因此不應視為可自由再授權的素材。


## 常見問題

**`pip: command not found`**：用 `python3 -m pip`，或建虛擬環境 `python3 -m venv .venv && source .venv/bin/activate`。

**雙擊 index.html 一片空白**：現在資料靠 `fetch` 讀取，`file://` 會被瀏覽器擋住。用 `python3 serve.py` 開啟 `http://127.0.0.1:端口`。

**改了座標但點跑掉**：`map_ref` 要與頂層一致，換底圖時全部 17 筆都要按新圖重新換算。

## 版本

`2026.12.8`｜最後更新 2026-12-02｜access 欄位與 12 格感官值待現場核實

自 `2026.11.5` 起含 `walk_min` 與敏感度分析；`2026.11.7`–`2026.11.9` 加入穩健度模擬、CI 護欄、附錄 F 與 handling 語義文件；`2026.11.10` 加入示意地圖與生成物一致性檢查；`2026.12.1` 改為全園地圖、改用官方 2678×2190 座標系；`2026.12.2` 加入餐飲與洗手間圖層；`2026.12.4` 底圖還原為完整海報（2678×2190）；`2026.12.5` 手機頂欄改雙行、分區膠囊可橫向滑動，結果頁地圖可點擊放大，選項膠囊與頂欄「全園地圖」提到 44px，底圖網址加版本號防快取；`2026.12.6` 建議動線改為逐段畫出動畫，跨區路段改虛線；`2026.12.7` 結果頁「放大看」把個人化路線傳進 `map.html`，自動取景並重播動畫；`2026.12.8` 動線動畫簡化為「只畫線」（移除沿線移動的橙色圓點），個人化路線與 17 站建議動線都改寫成單一條連續折線，修正虛線偏移令尾段先亮、看似兩條線同時播放的問題；跨區虛線改用遮罩同步顯露；個人化路線加入入口 `(631,1566)` 作起點並取景含入口，入口圓點繪於線之上。
