# CityMETER · Factory — data and method

How `data/factories.json` is built, what one row and one figure mean, and what the demo never claims. Every number below is
a snapshot of release 0.2.0 (data built 2026-11-05 from the research master checked 2026-11-04); the page computes
everything from the data at run time, so these are fixtures, not constants.

## วิธีนับ — อ่านตัวเลขในหน้าอย่างไร

หน้าจอไม่มีคำเตือน (กติกาเดียวกับ CityMETER: Hotel ที่เจ้าของกำหนด 1 พ.ย. 2569: งดข้อความเตือนบนจอ) ทุกบรรทัดที่มาท้ายหน้ามีลิงก์ “วิธีนับ” มาที่นี่ ขอบเขตของตัวเลขอยู่ตรงนี้ที่เดียว

- **ขอบเขตชุดข้อมูล** = ทะเบียนโรงงานหลักทุกขนาดของชีตวิจัย (74,047 เลขทะเบียนโรงงาน 14 หลัก, FID): ทะเบียนในข้อมูลเปิดของกรมโรงงานอุตสาหกรรม จำพวก 2 และ 3 (71,126) ซึ่งครอบคลุมโรงงานนอกนิคมอุตสาหกรรมของ กนอ. และทะเบียนที่กระทรวงอุตสาหกรรมระบุดำเนินการแต่ไม่อยู่ในชุดของ กรอ. (2,921) — โรงงานในนิคมอุตสาหกรรมขึ้นทะเบียนกับ กนอ. และไม่อยู่ในชุดนี้ ยอดของอำเภอที่มีนิคมอุตสาหกรรมของ กนอ. จึงต่ำกว่าคนงานโรงงานทั้งหมดของอำเภอนั้น
- **คน** = จำนวนคนงานรวมตามทะเบียน รวมต่อพื้นที่ ใช้ตัวเลขของ กรอ. ก่อน (`คนงานรวม` ของไฟล์จำพวก 2 และ 3 ข้อมูล ณ 1 ต.ค. 2569) 71,124 ทะเบียน 3,755,632 คน (391 ทะเบียนระบุ 0 คน ตามแหล่ง) แล้วเติมด้วย `TOTAL_WORKER` ของ “ข้อมูลโรงงานอุตสาหกรรม” ของ อก. (GD Catalog `ops_13_01` อ่าน 16 พ.ย. 2569) **เฉพาะ** 2,923 ทะเบียนที่ กรอ. ไม่มีตัวเลข (2 ทะเบียนช่องว่างในไฟล์ กรอ. และ 2,921 ทะเบียนที่มีเฉพาะใน อก.) รวม 631,627 คน (47 ทะเบียนระบุ 0 คน) — ไม่แทนตัวเลข กรอ. ที่มีอยู่แล้ว (12 ทะเบียนที่สองแหล่งต่างกันใช้ของ กรอ.) รวมทั้งชุด 4,387,259 คน ทุกทะเบียนมีตัวเลข (รุ่น 0.9.0) ทั้งสองแหล่งไม่บอกวันที่นับคนงาน (วันที่ของ อก. คือวันปรับปรุงแถว `LAST_UPDATE` ไม่ใช่วันนับ) จึงไม่ใช่การจ้างงานปัจจุบัน ตลาดแรงงาน หรือจำนวนคนที่อาศัยในพื้นที่
- **แยกแหล่ง** = ตัวเลขรายทะเบียนที่มาจาก อก. มีป้าย “อก.” และวันปรับปรุงแถวใน “ที่มาและพิกัด” ยอดของพื้นที่ที่มีตัวเลข อก. มีบรรทัด “กรอ. … คน · อก. เติม … คน (… ทะเบียน)” ใต้ตัวเลข (กฎของชีตวิจัย `28_PRODUCT_BENEFITS`: “คงยอด DIW เดิม และเติม MOI เฉพาะ FID ที่ DIW ว่าง”) ยอดต่อพื้นที่ตรงกับตารางสรุปของชุดวิจัย 16 พ.ย. 2569 (`area-summary.csv` = แท็บ `27_ICTC_AREA`) ทั้ง 917 กลุ่มจังหวัด·อำเภอตามชื่อในทะเบียน: จำนวนทะเบียน คนงาน กรอ. คนงานและจำนวนทะเบียนที่ อก. เติม
- **ไม่มีตัวเลขคนงาน** = ทะเบียนที่แหล่งไม่มีตัวเลขคนงาน แสดงเป็นคำนี้ หรือ “—” ในตาราง ในแผนที่ เขตหรือจังหวัดที่ทุกทะเบียนในตัวกรองไม่มีตัวเลขคนงานเป็นลายเส้นทแยง (ไม่มีข้อมูล) ไม่ใช่ 0
- **คนงาน 95 คนขึ้นไป** = เกณฑ์คงที่ 95 คน ที่มาจาก P90 ของชีตวิจัย: เปอร์เซ็นไทล์ที่ 90 (PERCENTILE.INC 0.9) ของ 71,124 ตัวเลขคนงานของ กรอ. = 95 คน → 7,175 ทะเบียนของ กรอ. (ตรงกับแท็บ `18_WORKERS_P90` ทุกทะเบียน) ตั้งแต่รุ่น 0.9.0 ทะเบียนที่ อก. เติมตัวเลขและมี 95 คนขึ้นไปเข้าเลนส์นี้ด้วย รวม 8,727 ทะเบียน 3,008,749 คน (69% ของคนงานทั้งหมดในชุด ตรงกับ `27_ICTC_AREA`) เกณฑ์ยังเป็น 95 ไม่คำนวณ P90 ใหม่จากสองแหล่ง เป็นตัวเลือกหนึ่งในตัวกรองขนาด
- **ทะเบียน (โรงงาน)** = หนึ่งเลขทะเบียน ไม่ใช่หนึ่งโรงงานจริงหรือหนึ่งบริษัท บริษัทหนึ่งมีได้หลายทะเบียน (ต่างโรงงาน ต่างกระบวนการ) และ 3,328 ทะเบียนมีชื่อและที่อยู่ตรงกับทะเบียนอื่น (`dup`) ซึ่งอาจเป็นไซต์เดียวกัน
- **สัดส่วนของจังหวัด** = คน (หรือทะเบียน) ในพื้นที่ ÷ ทั้งจังหวัดในตัวกรอง
- **อุตสาหกรรม** = กลุ่มอุตสาหกรรมทางการของ กรอ. ตามรหัสประเภทโรงงาน (`official_industry_group_raw`) — 21 กลุ่ม และ 3,114 ทะเบียนที่ไม่ระบุกลุ่ม — จัดเป็น 10 หมวดเพื่อใช้สีและรูปทรงบนแผนที่ (ตาราง `FAMILIES` ใน `scripts/build-data.py`) หมวดเป็นการจัดกลุ่มเพื่อการแสดงผล ชื่อกลุ่มของ กรอ. อยู่ในทุกแผงและกราฟ “กลุ่ม กรอ.” ตั้งแต่รุ่น 0.9.0 ทะเบียนที่ไม่ระบุกลุ่ม (2,921 ทะเบียนที่มีเฉพาะใน อก. และ 193 ทะเบียนของ กรอ.) แยกเป็น “ไม่ระบุกลุ่มอุตสาหกรรม” สีกลาง วงกลมโปร่ง อยู่ท้ายรายการ ไม่จัดอันดับเป็นอุตสาหกรรมหลัก (กฎของชีตวิจัย: “แยกกลุ่มไม่ระบุ”) — ก่อนหน้านี้อยู่ในหมวด “การผลิตอื่น ๆ” ส่วนแบ่งอุตสาหกรรมทุกบรรทัดยังหารด้วยยอดทั้งหมดของโฟกัส
- **หน้าที่ (ผลิต · บริการ · อื่น ๆ · รอตรวจหน้าที่)** = การจัดประเภทของชีตวิจัยจากประเภทโรงงานด้วยกฎ (functional-factory-classification v2, 4 พ.ย. 2569) ไม่ได้ตรวจทีละทะเบียนโดยคน
- **สถานะ อก.** = สถานะในข้อมูลที่ตั้งประกอบกิจการโรงงานของกระทรวงอุตสาหกรรม (GD Catalog) ณ วันที่ในแผง (“ไม่พบใน อก.” = ไม่พบเลขทะเบียนนี้ในข้อมูลชุดนั้น) ไม่ใช่การตรวจภาคสนามว่าโรงงานยังเปิดหรือปิด
- **จุด** = พิกัดจากแหล่งที่ชีตตรวจว่าอยู่ในกรอบประเทศไทย (`within_TH_bbox_unverified`) ไม่ใช่ตำแหน่งโรงงานที่ยืนยันแล้ว มี 15,654 ทะเบียน แหล่งไม่มีพิกัดสำหรับทะเบียนส่วนใหญ่ (55,772 ทะเบียน) จุดที่อยู่นอกอำเภอของทะเบียนเอง (718 ทะเบียน) ไม่แสดง (“ไม่แสดงพิกัด”) และทะเบียนอยู่ในอำเภอตามทะเบียนเสมอ ทุกทะเบียนนับในยอดของพื้นที่ แม้ไม่มีจุด
- **นิคม สวน เขตอุตสาหกรรม** = รายชื่อจากชีตวิจัยนิคมอุตสาหกรรม (106 รายการ ตรวจ 25–26 ต.ค. 2569) พร้อมลิงก์หน้าทางการและเดโม CityMETER Industrial Estate ไม่ได้บอกว่าโรงงานใดอยู่ในนิคม
- **ขอบเขตนิคมและโรงงานรอบนิคม (0.6.0; 0.9.1)** = ตั้งแต่รุ่น 0.9.1 ขอบเขต OpenStreetMap 64 แห่งจากรูปต้นทาง 66 รูปตามรอบตรวจ R9 ของทะเบียนนิคม (`30_DEMO_COVERAGE_R9`, ตรวจ 10 พ.ย. 2569; นิคมที่มีหลายรูปวาดแยกกันและนับครั้งเดียว; คำกำกับแนว `display_label_th` อยู่ในแผงนิคม; พื้นที่บริบท 3 แห่งของ R9 ไม่แสดงใน Factory) ก่อนหน้านี้ 46 แห่งที่ทะเบียนวิจัยนิคมเลือกให้แสดงในเดโม (`DEMO_BOUNDARIES`, snapshot 25 ต.ค. 2569, © OpenStreetMap contributors, ODbL 1.0, ลดจุดที่ 6 ม.) เป็นเส้นบริบท ไม่ใช่ขอบเขตตามกฎหมาย · “โรงงานรอบนิคม ≤ 3 กม.” = ทะเบียนที่มีพิกัดเผยแพร่ห่างจากขอบเขตเป็นเส้นตรงไม่เกิน 3 กม. (จุดในขอบเขต = 0) วัดตอนสร้างข้อมูลกับขอบเขตเต็ม อ่านผ่านตัวกรองของหน้า (ยกเว้นจังหวัด) เป็นชุดตามระยะ ไม่ใช่สมาชิกนิคม · “ชื่อตรงกับทำเนียบ กนอ.” = ชื่อผู้ประกอบการของทะเบียนตรงกับรายชื่อในทำเนียบโรงงานในนิคมของ กนอ. (snapshot 4 พ.ย. 2569, `DEMO_FID_CANDIDATES`) จับคู่ด้วยชื่อเท่านั้น (`industrialestate/DATA_METHOD.md`) · 0.7.1: โลโก้และชื่ออังกฤษของนิคมตามรอบทบทวน R8 ของเดโมนิคม (เลิกใช้ภาพ Bluetech ที่เป็นของบริษัทอื่น) และ 15 กรอบที่พื้นที่ต่างจากพื้นที่ที่แหล่งระบุเกิน 15% อาจไม่ครบหรือรวมพื้นที่อื่น ชุดรอบนิคมของกรอบเหล่านั้นจึงอาจขาดหรือเกิน (ดู “เทียบพื้นที่” ในเดโมนิคม)
- **ผู้ประกอบการบุคคลธรรมดา** = ทะเบียนที่ชื่อเป็นชื่อบุคคล (6,755 ทะเบียน) แสดงโดยไม่มีชื่อและไม่มีจุด ยังนับในยอดของพื้นที่
- **โรงงานใกล้เคียง** = ทะเบียนหมวดอุตสาหกรรมเดียวกัน คนงานครึ่งเท่าถึงสองเท่า (ทุกขนาดเมื่อทะเบียนนั้นไม่มีตัวเลขคนงานหรือระบุ 0 คน) ในระยะตรง 3 กม. จากจุด เรียงใกล้ก่อน เป็นรายชื่อเริ่มต้นสำหรับเทียบ ไม่ใช่ห่วงโซ่อุปทานหรือคู่แข่งที่ยืนยันแล้ว
- **อาคาร** = อาคารบนแผนที่ (CityMETER Building V4 หรือ OpenStreetMap ตามพื้นที่) ความสูง “สูงราว” เป็นค่าประมาณ “โรงงานในอาคารนี้” = จุดของทะเบียนอยู่ในขอบอาคาร เมื่อจุดไม่อยู่ในอาคารใด มุมมองอาคารเปิดที่อาคารใกล้จุดที่สุด (≤ 300 ม. ไม่มีก็ ≤ 800 ม.) เป็นการเลือกมุมกล้องเท่านั้น
- **ทั้งโรงงาน N อาคาร (ไซต์, 0.7.0)** = อาคาร CityMETER Building V4 ในกรอบพื้นที่โรงงานของ OpenStreetMap (`man_made=works`) ที่จุดของทะเบียนนี้ตกอยู่ และไม่มีจุดของทะเบียนอื่นในชุดนี้ในกรอบ (ข้อมูล OSM ถึง 6 พ.ย. 2569, © OpenStreetMap contributors, ODbL) ตรวจด้วยกฎอัตโนมัติ แล้วสุ่มเทียบภาพดาวเทียม (ผิด 2 จาก 45) ไม่ใช่โฉนด เนื้อที่ หรือกรรมสิทธิ์ และไม่ได้บอกว่าในกรอบมีโรงงานกี่แห่ง ทะเบียนที่ไม่มีไซต์ใช้อาคารใกล้จุดเหมือนเดิม (§4.1)
- **ภูมิประเทศ** = พื้นดินรอบจุด (รัศมี 500 ม.) จาก SRTM 30 ม. (สำรวจปี 2543) และแผนที่ OSM ไม่ใช่การประเมินความเสี่ยงน้ำท่วมหรือความเหมาะสมของที่ดิน

## 1. Sources

| Input | What it is | Published here? |
|---|---|---|
| `02_FACTORIES` of “CityMETER Factory Thailand — Factory, Operator & Company Research Master 2026-11-04” (Google Sheets, registry id `research.TH.factory`; columns listed in `scripts/build-data.py`) | the rows of this product: the 74,047 core FIDs with name, operator label, district, subdistrict, functional class, DIW class, type code, MOI status and its date, core basis, duplicate flag, estate context, source point and its screen | derived fields only (`data/factories.json`); the sheet and its export are never committed |
| `คนงานรวม` of the DIW class 2 and class 3 open-data exports (`factype2.csv`, `factype3.csv`, [diw-dataset.diw.go.th](https://diw-dataset.diw.go.th/th/dataset/factype3), resource updated 2026-10-01) | the worker figure of each DIW-listed FID; both files read 2026-11-05 with the SHA-256 the research master registers (`99_SOURCE_FILES`) | the figure only (fid · workers); every other field of the exports stays out |
| `18_WORKERS_P90` (gid 2026110418, same sheet) | the 7,175 FIDs at or above the P90 of the worker figures | a parity check: every figure equals the DIW export, and the tab is exactly the FIDs with 95+ workers |
| `26_ICTC_METRICS` (same sheet; the ICTC enrichment checked 2026-11-16) | `TOTAL_WORKER` of the MOI “ข้อมูลโรงงานอุตสาหกรรม” complete CSV ([industry.gdcatalog.go.th ops_13_01](https://industry.gdcatalog.go.th/dataset/ops_13_01)) for the 30,921 exact core-FID matches, with capital, permitted horsepower and the row update date | release 0.9.0: the worker figure and its row date, only for the 2,923 FIDs without a DIW figure; capital (currency unconfirmed) and horsepower (outliers unreviewed) are not published |
| `02_TYPES` (same sheet, `02_FACTORIES` grouped by type code) | DIW type definition and official industry group per type code | code, definition and group |
| `99_SOURCE_FILES` (same sheet) | the source register: DIW class 2/3 exports (resource updated 2026-10-01), MOI location and permit exports (row updates through 2026-11-03), all checked 2026-11-04 | public https pages only |
| `01_ESTATES` of “CityMETER Industrial Estates — นิคม สวน และเขตอุตสาหกรรม 106 รายการ — Research Master 2026-10-25” | names, type, province and the official page of 106 industrial areas | the list only |
| CityMETER Industrial Estate (`data/estate-context.json`, from the same master's `DEMO_*` tabs and its R7 OpenStreetMap outlines; `industrialestate/DATA_METHOD.md`) | the outlines the estate demo may draw (since 0.9.1, R9: 64 estates from 66 source parts with the register's outline label; 46 before), the around-estate set per outlined estate, directory name matches | built with the estate demo's data in one run; ODbL attribution in the map and the provenance |
| `data/area-index.json`, `data/frames/`, `data/provinces.geojson`, `data/boundary-receipts.json` | CityMETER production district and province outlines and base info (read 2026-11-01), copied from `montri-th/hotel@177e592` | yes (display geometry, production codes) |
| English district names | OpenGISData-Thailand `districts.geojson` @ `fafcea1` (CC BY 4.0, DOPA-credited; SHA-256 in `data/area-index.json → metadata.englishNames`), joined by production district code; read on the English page and in search, never as a boundary | Yes (the names, in `data/area-index.json`) |
| `data/building-units/` | buildings per อปท./เขต by the 15 % rule, from `montri-th/hotel@177e592` (units that hold a hotel with a point); every other unit draws OpenStreetMap | yes |

SHA-256 of every input file read is in `meta.inputs` (the files themselves stay in the owner's research workspace).

## 2. One row, two measures

One row = one FID of `02_FACTORIES`. Its worker figure is `คนงานรวม` of its DIW export row; the build stops if a FID of the
exports is missing from the registry, if a DIW-listed FID has no export row, if a figure differs from `18_WORKERS_P90`, if the
P90 of the DIW figures is not 95, or if `18_WORKERS_P90` is not exactly the DIW FIDs with 95+ workers. Since release 0.9.0 a
FID without a DIW figure takes its MOI `TOTAL_WORKER` from `26_ICTC_METRICS` (`ws` 1 in `data/factories.json`, the row update
date in `wOn`); the build stops if the tab lists a FID twice or a figure is not a whole number. Nothing is merged, split, moved
or re-labelled. The page ranks the registrations by workers and builds the short label names itself (`js/model.js`).

Release 0.9.0 rebuilt from fresh exports of the live sheet (16 Nov 2026). With the 0.8.2 method (no MOI input) the rebuild
equals the published 0.8.2 `data/factories.json` in every row, column and count: the core registry is unchanged. The DIW
figures came from `workers-comparison-all-core.csv` of the research package of 16 Nov 2026 (`DIW_workers`), checked equal to
0.8.2's figures for all 74,047 FIDs (`meta.inputs.DIW_workers.via`). Display names keep one space between words (the sheet
holds some double and non-breaking spaces), as the 0.8.2 inputs did.

| Measure | Unit | Definition | LDS family |
|---|---|---|---|
| `workers` (default) | คน | Σ `workers` of the registrations with a figure: DIW first, MOI only where DIW has none (4,387,259 in all = DIW 3,755,632 + MOI 631,627) | `count` (a total, no denominator) |
| `count` | ทะเบียน | number of FIDs | `count` |

Both measures are totals: no per-km² or per-resident ratio is drawn, so no density family applies. A registration without a
figure (`workers = null`, 2,923) adds nothing to a worker total and is never estimated; where every registration of a district
or province in the selection lacks a figure, its worker total is EVID-05 no data (the hatch), never a measured 0.

Worker bands (ทะเบียน, release 0.9.0): 0–9 คน 23,609 · 10–49 33,857 · 50–94 7,854 · 95–199 4,600 · 200–499 2,839 ·
500–999 821 · 1,000–1,999 327 · 2,000–4,999 115 · 5,000+ 25 · ไม่มีตัวเลขคนงาน 0. The size filter offers “คนงาน 95 คนขึ้นไป”
(`p90`, 8,727), every band and “ไม่มีตัวเลขคนงาน” (`none`, empty since every registration has a figure); the band ids
`w1`…`w6` keep their release 0.1.0 meaning.

## 3. District membership (build time, never re-assigned on screen)

The registration's own district label (`02_FACTORIES.district`, DIW 2026 first, otherwise MOI) is matched by name to a
production district of its own province (`row.admin = name`, 74,045 rows). A label that names no district of its province
leaves the row at province level (`province`, 2 rows). The source point never decides membership.

## 4. Points

`latitude_observed` / `longitude_observed` are published only where `coordinate_quality` is `within_TH_bbox_unverified`
(17,392 registrations; the sources have no point for 55,772 and an unusable one for 883), rounded to 5 decimals, and only
when the point falls inside the registration's own district outline: 585 points in another district, 128 in another province
and 5 outside every outline are withheld (`row.off`, `meta.checks.pointWithheld`). Points of registrations known only by a
natural person's name (1,118 of them had one) are not published. 15,556 rows carry a point; the others count in their
district and are listed in panels and the table without a symbol.

## 4.1 Sites (release 0.7.0)

Owner 2026-11-10 08:17 approved boundary_source `osm_polygon_auto` for this dataset. Built from the Geofabrik extract
`thailand-261106.osm.pbf` (OSM data to 2026-11-06 21:21:21 UTC) and the 15,654 points published then:

1. **Area:** the smallest OpenStreetMap area holding the point that is `man_made=works`, `landuse=industrial` or
   `industrial=*`, not a building, not estate-wide (no estate word in its names; not the same area as one of the 46 estate
   outlines, IoU > 0.5), 1,000 m² – 5 km², holding no other published point of this dataset, and unnamed or named for the
   registration (the name rules of the skill `osm-area-site-join`). 550 points pass; 789 share their area with other
   points, 1,462 lie only in estate-wide areas, 11,773 have no area at all.
2. **Buildings:** CityMETER Building V4 read with the page's own code; a building belongs when its interior point lies in
   the area, one mostly outside is dropped and one mostly inside added, the building the point stands in is never
   dropped; two buildings or more make a site, within 1,000 m of the point. 448 sites (10,972 buildings); not built: 63
   points where the map draws OpenStreetMap buildings, 16 areas reaching past 1 km, 23 with no or one building.
3. **Sample against imagery** (30 random sites, then 30 more of `man_made=works` / `industrial=*`): all areas 3 wrong of 30
   (two `landuse=industrial` areas covering houses or several plants, one works area covering a whole block);
   `man_made=works` 2 wrong of 45. Only the `man_made=works` sites are published: **221 sites, 4,899 buildings** (mostly
   in Chon Buri, Rayong and Samut Prakan estates); the 227 others are held for a layout check.

`data/factory-sites.json` carries per registration the interior points of its site's buildings (6 decimals), the
OpenStreetMap element page, the count and the dates — never the area, the OSM names or the notes. A site is a group of
buildings for the map: not a deed, a land area, ownership, the number of factories in the area or their workers. Many
registrations without a published point may lie in the same areas; the rule only sees published points.

## 5. Industry, function and status

- **Type → group → family:** `factory_type_code_raw` → `official_industry_group_raw` (one group per code) → one of ten
  families (`FAMILIES`): food · electrical · vehicle (vehicles and machinery, which in the DIW grouping includes electronic
  computing devices such as type 06900) · textile · metal · polymer · wood · mineral · plant · other · and, since release
  0.9.0, `unstated` for the 3,114 rows with no group (until 0.8.2 they sat in `other`; they had no worker figure then, so only
  the registration count saw them — the MOI fills made them 641,727 workers). The family binds to an LDS categorical series
  and its shape cue by id (`js/cues.js#GROUP_SERIES`); `unstated` is no category: slot 11 outside the LDS series, the
  neutral state ink `--state-neutral-content` and an open circle of the full circle's size (the symbol area still carries
  the workers). It closes every family and group list, set apart, and never takes a rank in the first Aha (the research
  master's rule for industry shares, `28_PRODUCT_BENEFITS`: “คนงานของแต่ละกลุ่ม / คนงานทุกกลุ่มที่มีตัวเลข…; แยกกลุ่มไม่ระบุ”;
  its CLASS fill of 2,906 empty cells is review data and is not used).
- **Function:** `functional_class` of `02_FACTORIES` (manufacturing 54,229 · review 7,729 · other 6,967 · service 5,122).
  All classes stay in the legal-factory scope.
- **DIW class (จำพวก):** 3 for 67,778 rows, 2 for 3,348; the 2,921 MOI-only registrations have no DIW class.
- **MOI status:** `moi_location_status_raw` (ดำเนินการ 27,007 · ได้รับใบอนุญาต 3,621 · หยุดดำเนินการ 902 · จำหน่าย 9 ·
  not found 42,508) with its update date. A stopped or removed status is not read as a closure of the site.
- **Core basis:** listed in the DIW export of 2026-10-01 (47,040), listed and MOI-operating (24,086), MOI-operating only
  (2,921).

## 6. Context (build time)

- **Industrial areas:** 106 names in 21 provinces (84 นิคมอุตสาหกรรม · 16 สวนอุตสาหกรรม · 6 เขตอุตสาหกรรม), each with its
  official page (IEAT estate pages, developers' pages, government pages). The list never says which registration lies in an
  estate: the DIW-listed rows have `estate_context = outside_estate_source_scope_DIW_catalog`, the MOI-only rows
  `unknown_estate_context`, and every row `estate_verification_status = individual_membership_unverified`.
- The panels read the 95+ lens and the functional classes from the same rows; release 0.1.0's separate registry context is
  gone because the rows are now the registry.

## 6s. Subdistricts (แขวง/ตำบล)

A district opens into its subdistricts: `at=BKK/S/103902`. The codes, the names and the outlines are those CityMETER · Administrative Area publishes (`../administrativearea/data/subdistricts/<CODE>.json`, format `citymeter-subdistricts/1`), read by relative URL one province at a time and never copied here. They are frames for navigation and counting, not an official boundary certificate.

- **Where a record stands.** A registration stands in the subdistrict its register writes, when that is exactly an official name inside its own district (never a near spelling); without one, where its own point stands. Nothing is placed by the name of a place or by an address, and no record is moved to another district.
- **This release.** 73,741 of 74,047 registrations stand in a subdistrict (99.6%). The others: 306 have no usable point.
- **The sum.** The subdistricts of a district plus “ไม่ระบุแขวง/ตำบล” are the figure the page shows for the district, in each measure the level opens for (`tests/sublevel.test.js`).
- **Not known is not zero.** A subdistrict without a record reads as none only when every record of the district has a place; otherwise it is hatched, because one of them may stand there. Records whose value nobody recorded add nothing and are named apart.
- **Measures.** It opens for both measures, workers and registrations.
- **Colours and figures.** The page's own scale over the subdistricts of the open district (`js/sublevel.js` gives `buildAreaModel` and the district panel an index of subdistricts). No figure per square kilometre.

## 7. What the page computes

- **First Aha** (`js/area-insight.js`): the province holding the most of the measure among rows placed at district level;
  up to three of its districts with the most of it (never cutting a tie; never every district that holds the measure); their
  share of the province's whole total; the industry families of those rows with each share (numerator and denominator in
  the title and accessible text); the district with the most of the measure outside that province and its first family.
  Snapshot (release 0.9.0): 75 % of the workers of Samut Prakan (400,991 of 537,271; DIW 323,654 + MOI 77,337) are in
  Mueang Samut Prakan, Bang Phli and Bang Sao Thong; the families vehicles 16 % · plastics/rubber 13 % · textiles 11 %, then
  “not stated” 19 % set apart; with the 95+ lens 76 % (281,941 of 370,538). The DIW figures alone still read as releases
  0.1.0–0.8.2: 72 % (330,987 of 457,353) in Bang Phli, Mueang Samut Prakan and Phra Pradaeng; with the 95+ lens 74 %
  (220,980 of 299,796).
- **Ranks and charts:** districts ranked over `scopeRows` (filters before any area selection); the matrix of district ×
  family with equal cells; the official DIW groups ranked by the measure.
- **Nearby set** (`js/profile-model.js#nearbyOf`): same family, workers ½–2× (any size without a figure), straight line
  ≤ 3 km, every row of the dataset, nearest first; the count and workers of every registration within 3 km beside it.
- **Map colour:** the LDS `count` family, all 41 samples by rank among the measured nonzero values of the districts being read
  (`js/scales.js#buildRamp`); a district with no registration is a measured zero (sample 0 + the zero outline): 13 of 928
  districts unfiltered (12 without a registration, 1 whose registrations record 0 workers). Workers unknown for every
  registration of an area under the filters → no data (the 135° hatch), for districts and provinces alike.

## 8. Not published

Addresses, raw MOI operator names (ONAME), the 2025 operator label, operator context ids, legal operator and parent fields,
researcher notes and human review fields, evidence and conflict flags, source record ids, logo files and URLs, points outside
the screen or outside the registration's own district, names and points of natural-person operators, private Drive or Sheet
URLs, and every field of the DIW exports except the FID and `คนงานรวม` (`meta.excludedFields`). Estate boundaries are not
published. Of `26_ICTC_METRICS` only `TOTAL_WORKER` and its row date are used, for the FIDs without a DIW figure: MOI
capital (currency not confirmed in the source dictionary), permitted horsepower (outliers unreviewed; not production or use),
floor and building areas, the status-difference queue `29_ICTC_STATUS_REVIEW` and the monthly status aggregates (calendar and
stock/event meaning unconfirmed) are not published. MOI `TOTAL_WORKER` differs from the sum of its sex/skill components in
2,758 of the 2,923 filled rows; the research master keeps the total and derives no sex or skill figure, and so does the page.
60 of the filled FIDs share an exact name and address with another FID (the `dup` flag, counted once each as before). The
P90 of all 74,047 figures would be 110; the lens keeps 95. Operator labels (`operator_display_observed`) are shown only where they differ from the registration's name
beyond spacing and legal-form words (3,405 rows).

## 9. Research follow-ups (reported, not patched in `data/`)

1. **IEAT estates:** factories registered with IEAT (the sheet's IEAT portal tab holds 6,937 source records) are outside this
   product; a dated worker figure per IEAT factory would be needed to compare estate districts fairly.
2. **Worker date:** the DIW exports carry no date for the worker figure; a dated source would let the panel say “ณ ปี …”.
3. **Same-site registrations:** 3,328 rows share an exact name and address with another FID; a site key would let the map
   show one plant once.
4. **Company logos:** the sheet selects logos for 457 FIDs (`20_LOGO_USE`, supported company context); the files are in the
   research workspace and are not in this release.
5. **Estate boundaries:** only the OpenStreetMap outlines the estate master lets the demo draw are drawn — 46 from release 0.6.0, 64 (66 source parts) since 0.9.1 with the R9 review; they are not legal, current or whole-estate boundaries and prove no membership, and the other 42 records have none here (3 of them are context areas in the estate demo only).
6. **Building units:** the 15 % rule was decided for the units that hold a hotel; units holding factories only draw OpenStreetMap
   until `scripts/build-building-units.py` is run for them.
7. **Points:** the sources have no point for 75 % of the registrations; a geocoded point per FID (with its method) would put
   them on the map.

## 10. Rebuild

```sh
python3 -I scripts/build-data.py --csv <dir of tab CSV exports> --workers <fid,workers,class of the DIW exports> \
  --estates <dir of estate-master CSVs> --index data/area-index.json --frames data/frames \
  --out data/factories.json --report data/build-report.json --built-on YYYY-MM-DD
python3 -I scripts/build-sites.py --sites <site rows CSV: the research site tab's export>   # data/factory-sites.json (§4.1)
npm test
```

The CSV exports are read from the research master (tabs listed in §1) and the DIW open-data portal, and stay outside the
repository. Changes to names, links, statuses or classes are made in the research sheet itself, then re-exported and rebuilt —
never patched in `data/`.

## 11. Factories started and closed over time (0.11.0, time-series plan TS-65; first in 0.10.0, TS-11)

| File | Measure | Areas | Periods |
| --- | --- | --- | --- |
| `data/trend/factory-flows.json` | registrations started (above the line) and closed (below), and the net | the country and 77 provinces | months 2004-11 – 2026-12: started from 2006-04, closed from 2004-11; the latest month both kinds hold 2026-03, the started lists to 2026-06 |
| `data/trend/factory-flow-workers.json` | workers of the registrations started and closed, and the net | same | same |
| `data/trend/factory-flows-year.json` | the started and closed registrations per year | the country, 77 provinces, 928 districts | years 2005 – 2026 |
| `data/trend/factory-flow-workers-year.json` | their workers per year | same | same |
| `data/trend/factory-expansions.json` | registrations that expanded (bars of their own, never in the net) | the areas production names | months 2023-08 – 2025-04, unchanged since 0.10.0 |

- **Source (0.11.0).** The monthly lists of the Department of Industrial Works (กรมโรงงานอุตสาหกรรม, https://www.diw.go.th/webdiw/start-factory/ and /factory-closure/): factories that started operating (เริ่มประกอบกิจการ) and factories whose registration was cancelled (จำหน่ายทะเบียนโรงงาน), shown as “เลิก” on the owner's word (OD-T15). The research team entered them in tab `37_FACTORY_FLOWS_MONTHLY` of the factory research master (read from the department 12 Dec 2026, 18:45–19:08): one row per month and kind for the country and one per district with factories in the list; `factories` is the number of distinct registration numbers (RECONSTRUCTED), `workers` the sum of the list's worker figures. The build reads a CSV snapshot of that tab (42,325 rows, SHA-256 `1a4a45c0…3ec2ec`, saved 13 Dec 2026); every month's list file and its SHA-256 are in `data/trend/factory-trend-receipts.json`. The expansions are still production's register events (the department's expansion lists could not be opened).
- **Against production (owner's rule OD-T14).** August 2023 – April 2025 are in both: closed equal in all 21 months (1,819 registrations, 47,828 workers); started equal in 17 of 21, the other four one registration apart in pairs of neighbouring months (October and November 2023 and 2024), the same totals: 2,430 registrations, 85,449 workers. Within 1 % or 5 registrations, so the lists replace production's months as one series.
- **States.** A month whose list file could not be opened or holds only its header row is `no_data` everywhere, never 0: started 2004-11 – 2006-03; closed 2020-02 (no file) and 2020-08 (header only); started 2026-07 – 2026-11 and closed 2026-04 – 2026-11 (no list that opens: the archive links of 12 Dec 2026 do not open, and on 17 Dec 2026 the department's site lists the started to June 2026 and the closed to March 2026); 2026-12 is `not_yet`. The lists of February – June 2026 (started) and February – March 2026 (closed) were read from the department's site on 17 Dec 2026, at the owner's request; until then February and March held only their header row. The closed list of March 2026 is the file named `C3-2569-1.xls`, the only March file the site lists on 17 Dec 2026. Each month's list names the factories of the whole country, so a province or district without a factory in it is a measured zero.
- **Provinces and districts.** A district by its DOPA code (`province_code`, `district_code` in `data/area-index.json`), never by a name or by point-in-polygon; a province is the sum of its districts. In March and May 2005 and December 2006 four closed registrations could not be placed in a district, so the provinces add up to 1–2 fewer than the country in those months (and in the years 2005 and 2006). In December 2019 one row of the closed list in Songkhla has no registration number: that district and Songkhla are `no_data` for the closed count of the month (its 4 workers are counted). Where a row has no worker figure, its district, its province and the country are `no_data` for the workers of that month (started 9 months, closed 13).
- **Years.** A year is the sum of twelve measured months, else `no_data` (closed 2020 everywhere); 2026 is `not_yet`. A district reads years because a month of every district would make each file some 18 MB, most of its months 0; the country and the provinces keep their months.
- **Reading.** The started and the closed are each read by the shared trend module (the latest 12 months against the 12 before, or the latest year against the first of the window): one sentence and one badge per part, while the chart keeps the net line. The net's own percent change is not shown: over twenty years it crosses zero, and a percent of a net that changes sign says nothing (Chon Buri, Feb 2025 – Jan 2026: a net of −12 against 7 a year earlier would read “−271.4 %”; found issue P-T36, for the shared module). Starts minus closures is a change in the register, not jobs created or lost.
- **Not used.** Production's `active` status (a cohort, not a stock) and the research master's MOI monthly status aggregates (§8).
- **Rebuild.** Keep the snapshot as `.cache/factory-trend/tab37.csv.gz` with `tab37-read.json` beside it, and production's answers under `.cache/factory-trend/` (`--fetch`); then `python3 -I scripts/build-trend.py --crosswalk <hub>/.cache/crosswalk`, `--check` (byte for byte) and the hub's `scripts/check-trend.mjs` with `--areas data/area-index.json` on every file. The build stops when the snapshot differs from its record, a district code is not in the area index, the districts do not add up to the country outside the three months above, production's months differ beyond OD-T14, or the acceptance moves.

## Names, links, buildings and people round a point (release 0.11.15)

- **A name typed.** The list under the search box is made in the browser from the data of this page (`js/find.js`) and from the names of provinces, districts and subdistricts of CityMETER · Administrative Area (`data/market/names.json`). A name written another way, on the other keyboard layout or with a word one or two keys off is still found; a guess stands apart under its own heading. A press opens the view the name means, and nothing in the data changes.
- **The building of a pin.** While nothing is open, a close view colours the building each point stands in, else the nearest one within 25 m. Footprints are OpenStreetMap, or CityMETER Building V4 where the unit rules say so. It does not confirm that the place occupies that building. CityMETER’s buildings are waited for 2.5 seconds at most; until they come, or when the service does not answer, OpenStreetMap’s are drawn in their place.
- **People round a point.** About how many people live within a distance of a point comes from CityMETER · Resident: the registered people of November 2026, shared over the buildings that should be homes, in squares of about 180 m. It is an estimate, rounded to two figures. It says nothing about who passes by, who buys, or tenants and workers registered elsewhere.
- **Kept places.** A place kept with «เก็บ» stays in the reader's own browser; which place it is, is never sent.

## Counting the use of the page (release 0.11.16)

When the page is left, one line of numbers goes to citymeter.pages.dev itself: which page, its language, a small or a wide screen, opened from another page of the site, by a link or by itself, first time, again or often, the seconds it was on screen, and how many times something was opened, found by typing, shared, kept, compared or followed (`js/shell/tally.js` holds the whole list). There is no name of a place in it, no words typed, no address, no code for a reader or a device, and no cookie; nothing ties one line to another. The lines are kept for up to three months, and totals after that. A line under the answer says so and turns it off for that browser; a browser that asks not to be tracked is not counted, and neither is a copy of the page on another site.

## Clusters (release 0.11.17)

- **What a cluster is.** Subdistricts that touch, where one value chain's share of all factories is at least 1.5 times its share of the country (three standard errors or more): 400 clusters hold 22,062 of the 57,982 factories read as one of 19 chains. Workers are those on the register. The page of industrial estates shows the 63 that hold an estate. From `data/market/clusters/factory.json` of CityMETER · Administrative Area (its DATA_METHOD, section 30). The outline is that of the subdistricts themselves; the name is a draft, after the district that holds most of it.
- **What it does not say.** Standing near is an observation: nobody here is known to buy from anybody, and an address on a register is not always where the work is done. A cluster is no administrative or promotion area.

## How the published page receives the register (release 0.11.18)

- **The whole country first.** Every record with what a view of the country needs: its name, its area, its figures, and its point rounded to two decimals of a degree (about 1 km). Counts, lists, searches and shared links read this file alone.
- **The rest by province.** The exact point and what only the record's own panel says come when a reader opens a record, a province or a district, or moves the map close enough for a kilometre to be seen (zoom 9). A record opens on its exact point; subdistricts are counted on exact points.
- **Nothing is dropped.** The file in this repository is whole. Where the site is put together it is divided and proved to make the same register again; a part of another release is never mixed in.

## Names of private persons (release 0.11.19)

- **What is withheld.** A registration whose factory name is the name of a private person, or that has no name and a person as its operator: the page says “ผู้ประกอบการบุคคลธรรมดา” and shows no point. 6,755 of the 74,047 registrations; they still count in their district. A company, a shop or a foundation named after someone keeps its name.
- **The rule (widened on 1 January 2027).** `scripts/person_names.py` reads a title or a rank written onto a given name and, after a space, a surname. 143 names and operators without a title were found by reading and are listed by registration number in `scripts/withheld-names.json`, never by the name. `tests/person-names.js` holds the same patterns, and the tests fail when a label looks like a person's.
- **Again after a build.** `scripts/build-data.py` uses the same functions; `python3 -I scripts/withhold-names.py` applies them to the published files without the exports.
