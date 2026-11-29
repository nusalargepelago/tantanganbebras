# 09 — Question Insights (Cognitive Load Analytics)

> Parent: [`00-master-overview.md`](00-master-overview.md)
> Scope: new domain `app/insights`, runner instrumentation (practice + event),
> read API for staff/teacher/admin, new "Insights" menu.
> Status: **APPROVED — Phase 1–7 selesai (backend + instrumen FE + menu & halaman Insights + pengayaan metrik CLT + overload multi-label + UI glosarium/tooltip/tour + Insights per Event + Insights per Siswa school-scoped).** **Tidak ada fase tersisa** — siap untuk verifikasi akhir & review working tree.

---

## 1. Tujuan

Membantu staff/teacher/admin **menulis ulang konten soal** berdasarkan perilaku
siswa nyata, bukan impresi. Semua metrik di sini adalah *proxy* beban kognitif
(CLT), bukan pengukuran psikometrik formal — cukup untuk keputusan konten:
"soal ini perlu disederhanakan / dipecah / opsinya direvisi".

## 1a. Landasan teori (Cognitive Load Theory)

CLT (Sweller) membedakan tiga jenis beban pada working memory yang terbatas:

| Jenis beban | Sumber | Implikasi konten |
|-------------|--------|------------------|
| **Intrinsic** | Interaktivitas elemen — banyak elemen yang harus dihubungkan sekaligus | Naikkan *scaffolding* / pecah jadi beberapa soal bertahap |
| **Extraneous** | Desain/tata letak yang tidak perlu (split-attention, redundansi, pencarian opsi) | Sederhanakan tampilan, satukan sumber info, ringkas teks |
| **Germane** | Upaya membangun skema (productive struggle) | **Jangan diubah** — ini tanda belajar |

Metrik telemetry tidak mengukur ketiganya secara langsung; ia memetakan *proxy*
perilaku ke tiap jenis beban:

| Proxy | Membaca beban |
|-------|---------------|
| Dwell lama **+ akurasi tinggi** | Germane / intrinsic wajar — pertahankan |
| Dwell lama **+ akurasi rendah** | Extraneous atau intrinsic berlebih — kandidat revisi |
| Dwell pendek + rapid-guess | Extraneous (salah baca/keliru baca opsi) |
| Flip-flop benar→salah | Miskonsepsi / distraktor menyesatkan (intrinsic) |
| Readership rendah | Konten tidak terbaca sampai habis — extraneous (tata letak/panjang) |
| Drop-off | Beban melebihi kapasitas saat mengerjakan — intrinsic/ekstraneous gabungan |

**Konsekuensi desain metrik (Phase 1):**

1. **Split dwell per kebenaran** — memisahkan germane (benar) dari extraneous
   (salah). Tanpa ini, dua fenomena berbeda terlihat identik.
2. **Reading vs deliberation** — `firstAnswerMs` ≈ waktu membaca/memahami soal;
   `dwell − firstAnswerMs` ≈ waktu berpikir/menimbang. Membedakan "salah baca"
   (extraneous) dari "salah berpikir" (intrinsic/miskonsepsi).
3. **Persentil p50/p90** — mean sensitif outlier (siswa idle, speed-runner).
   p90 menangkap "ekor" siswa yang benar-benar terbebani.
4. **Analytics tanpa staff test-mode** — attempt uji staff (`school_id = NULL`)
   dikeluarkan dari **semua** agregat (attempts, dwell, akurasi, baseline),
   agar keputusan konten bersandar perilaku siswa nyata, bukan uji penulis soal.

> Teori lanjutan (extraneous load spesifik: split-attention, redundansi,
> image-text integration) baru bisa diukur setelah Phase 4 menambah
> `word_count`/`block_count` & dwell-per-opsi.

## 2. Metrik yang dicatat (per siswa × per soal × per attempt)

Satu baris per `(kind, attempt_name, question_id)` — bukan event stream.

| Kolom | Tipe | Arti |
|-------|------|------|
| `kind` | `String(10)` | `practice` \| `event` |
| `attempt_name` | `String(140)` | natural key attempt (practice / event attempt name) |
| `question_id` | FK → `questions.name` | soal yang dikerjakan (mengikuti konvensi `practice_questions` / `event_*`, bukan `questions.id`) |
| `user_id` | FK → `users.id` | akun siswa/staff yang mencoba |
| `school_id` | FK → `schools.id`, nullable | denormalisasi dari baris `students` (untuk scope teacher); null bila bukan siswa (test mode) |
| `dwell_ms` | `Integer` | waktu dari soal tampil sampai siswa pindah/submit |
| `first_answer_ms` | `Integer` nullable | waktu dari soal tampil sampai jawaban pertama dipilih |
| `answer_changes` | `Integer` default 0 | berapa kali pilihan berubah |
| `answer_sequence` | `String(64)` nullable | jejak pilihan, mis. `"B>A>B"` — tanpa tahu jawaban benar; dipakai flip-flop analysis |
| `max_scroll_pct` | `Integer` nullable (0–100) | scroll terdalam di konten soal (null bila konten tidak scrollable) |
| `blocks_seen` | `Integer` nullable | jumlah blok top-level rich-text (`.rich-text > *`) yang pernah masuk viewport |
| `blocks_total` | `Integer` nullable | jumlah blok top-level saat render |
| `position_in_attempt` | `Integer` nullable | indeks soal (0-based) dalam attempt — dasar analisis fatigue/urutan |
| `blocks_seen_idx` | `String(128)` nullable | indeks blok yang pernah visible (CSV, mis. `"0,1,3"`) — dasar heatmap per-blok |

Tidak ada kolom `dropped` — **drop-off diturunkan saat baca**: attempt yang
punya baris interactions tapi tidak punya hasil tersimpan (practice/event tidak
di-`store`) = ditinggalkan; soal terakhir yang punya baris = titik abandonment.

### 2.1 Metrik turunan (dihitung di read API, tidak disimpan)

| Metrik | Rumus / definisi | Sinyal |
|--------|------------------|--------|
| Akurasi per soal | benar / terjawab (join `practice_answers` / `event_attempt_answers`) | difficulty empiris |
| Avg dwell | `avg(dwell_ms)` keseluruhan | beban total (membaca + berpikir) |
| Avg dwell (benar) | `avg(dwell_ms)` atas attempt yang **benar** (join `is_correct`) | germane / productive struggle |
| Avg dwell (salah) | `avg(dwell_ms)` atas attempt yang **salah** | extraneous / intrinsic berlebih — kandidat revisi |
| Reading time | `avg(first_answer_ms)` — waktu sampai jawaban pertama | beban membaca/memahami soal (extraneous bila tinggi) |
| Deliberation | `avg(dwell_ms − first_answer_ms)` | beban berpikir/menimbang (intrinsic / miskonsepsi) |
| Dwell p50 / p90 | persentil-50 / -90 dari `dwell_ms` (interpolasi linear) | p90 = ekor siswa terbebani; mean saja menyesatkan |
| Rapid-guess % | dari baris dengan `firstAnswerMs ≠ null`: share dengan `dwell_ms < 4000`; null bila belum ada yang menjawab | misread / guessing — masalah *readability*, bukan difficulty |
| Flip-flop % | dari `answer_sequence`: transisi jawaban benar → salah (butuh `correct_answer`, server-side); share dari baris ber-sekuens ≥2; null bila tidak ada | miskonsepsi / distractor menyesatkan |
| Distractor distribution | count per opsi final (A/B/C/D, normalized uppercase) + benar | revisi opsi pengecoh |
| Dwell by option | `avg(dwell_ms)` per opsi final (join `question_interactions` × jawaban per attempt+soal) | distraktor "menggoda" (dwell lama di opsi salah) |
| Scroll depth | `avg(max_scroll_pct)` + bucket `<25 / 25–50 / 50–75 / ≥75%`; konten tidak scrollable = null | seberapa jauh soal digulir — bukan bukti dibaca |
| Block heatmap | dari `blocks_seen_idx`: frekuensi tiap indeks blok pernah visible ÷ attempts | tidak lagi dikumpulkan; field backend dipertahankan untuk data lama |
| Word count | jumlah kata stem + description + opsi (HTML di-strip, `html.unescape`) | panjang konten — proxy *reading load* |
| Dwell per 100 words | `avg_dwell × 100 / word_count` | beban dinormalisasi panjang — bandingkan lintas soal |
| Drop-off rate | dari attempts (set interaksi ter-scope) yang **tidak selesai** (`finished_at IS NULL`), soal ini = soal terakhir yang diinteraksikan (via `max(updated_at)`); **`abandoned_at_q ÷ attempts[q]`** — page-independent, bukan share dari total abandoned | soal "pembunuh sesi" |
| Block readership | `avg(blocks_seen / blocks_total)` per soal | sampai mana konten dibaca — tidak lagi dikumpulkan; field backend dipertahankan untuk data lama |
| Multi-label flags | `attempts ≥ 5` → label di bawah; `overload = bool(flags)` | remediasi spesifik per jenis beban |
| ↳ `hard_content` | akurasi < 50 **dan** `avg_dwell ≥ 1.25 ×` baseline | intrinsic berlebih — pecah / scaffolding |
| ↳ `poor_readability` | rapid-guess ≥ 40% | extraneous — sederhanakan tampilan / opsi |
| ↳ `misconception` | flip-flop ≥ 30% | distraktor menyesatkan / miskonsepsi |
| Productive struggle | dwell ≥ 1.25× avg global scope **dan** benar | positif — jangan diubah |

## 3. Model & constraint

Tabel baru `question_interactions`:

- PK `String(36)` UUIDv7; `created_at` timezone-aware (konsisten §Wire format/plan keputusan 9).
- `UNIQUE (kind, attempt_name, question_id)` → re-beacon = **upsert**, tidak menggandakan.
- Index: `(question_id)`, `(user_id)`, `(school_id, question_id)`, `(kind, attempt_name)`.
- FK `question_id` `ondelete=CASCADE` — hard purge soal menghapus analytics-nya; soal di-soft-delete tidak tersentuh. `user_id` `ondelete=CASCADE` (purge student menghapus analytics-nya — sejalan permintaan privasi).
- Retensi: **selamanya** (keputusan reviewer) — data kecil, master soal stabil.
- Tidak menyimpan keystroke, teks yang diketik, atau isi jawaban essay.

## 4. Endpoints (kontrak wire)

| Method | Endpoint | Gate | Deskripsi |
|--------|----------|------|-----------|
| POST | `/api/v1/insights/interactions` | session (siswa/staff test mode) | Ingest **batch** `{kind, attempt, interactions[]}`; upsert per `(kind, attempt, questionId)`; 204 |
| GET | `/api/v1/insights/questions` | staff/teacher/admin | List paginated agregat per soal; filter `q`, `category`, `difficulty`; teacher → scope sekolah sendiri |
| GET | `/api/v1/insights/questions/:name` | staff/teacher/admin | Detail satu soal: semua metrik §2.1 + distractor distribution + dwell histogram (bucket) |

Wire format mengikuti kontrak repo: list `{items,total,page,perPage}`, objek
telanjang, error `{message}` snake_case. Presenter camelCase
(`dwellMs`, `firstAnswerMs`, `answerChanges`, `answerSequence`, `maxScrollPct`,
`blocksSeen`, `blocksTotal`, `dropOffPct`, `flipFlopPct`, `rapidGuessPct`,
`blockReadership`, `avgDwellCorrectMs`, `avgDwellWrongMs`, `avgDeliberationMs`,
`dwellP50Ms`, `dwellP90Ms`, `wordCount`, `avgDwellPer100Words`, `optionDwell`,
`blockHeatmap`, `blockCount`, `flags`, …). Field null diomit dari response (`exclude_none`). `overload` = `bool(flags)` (ada ≥1 label); label: `hard_content` / `poor_readability` / `misconception`.

Gate detail:
- Ingest: siapa pun dengan session aktif; `school_id` diisi server dari baris `students` (null untuk staff test-mode attempts) — **tidak** dari client.
- Baca: `require_student_manager()`-like helper baru `require_insights_access()` = admin → unscoped; semua non-admin wajib role `Insights`; teacher (baris `teachers`) → `school_id` = sekolahnya; bukan itu → 403. (Keputusan reviewer: menu Insights = Staff + Teacher + Admin; teacher school-scoped mengikuti pola §Teacher student management.)
- **Test-mode exclusion:** baris `school_id = NULL` (practice `test-*` milik admin) tidak dihitung sebagai siswa — dikeluarkan dari agregat saat unscoped (admin/staff) maupun baseline. Scope teacher sudah otomatis mengecualikannya (filter `school_id == sekolahnya`).

## 5. Instrumentasi frontend (`QuizRunnerShell.vue`, dipakai practice & event)

- Timer dwell mulai saat index soal efektif berubah; `firstAnswerMs` = **active time** sampai jawaban pertama (bukan wall-clock, jadi away-time tidak dihitung).
- **Pause/resume (Phase 3):** dwell di-*pause* saat `document.hidden` (visibilitychange) dan saat idle (tanpa input >60s); resume saat ada aktivitas / tab kembali. Mencegah waktu pergi-meningkat menggelembungkan `dwell_ms` & `firstAnswerMs`. Ambang idle = konstanta `IDLE_PAUSE_MS` (60s), bisa dikalibrasi.
- Observasi blok rich-text sudah dihapus; `blocksSeen`/`blocksTotal`/`blocksSeenIdx` tidak lagi dikirim. `max_scroll_pct` tetap dari container scroll handler.
- `answerChanges` + `answerSequence` (append huruf opsi, dipangkas 64 char).
- Flush: **per soal saat pindah** + `pagehide` flush (`fetch(..., {keepalive: true})` — **bukan** `navigator.sendBeacon` polos, karena ingest di-CSRF-protect dan perlu header `X-CSRFToken`; endpoint 204).
- Fire-and-forget: kegagalan ingest **tidak mengganggu** pengerjaan (toast tidak muncul; log console saja).
- Tidak ada elemen UI tambahan di runner; tidak mengubah alur autosave yang ada (`answer-temp` tetap).

## 6. Menu & halaman Insights

- Nav item tunggal `Insight` (`lucide-scan-eye`), posisi setelah `PracticeAdminList`, roles: staff + teacher + admin. **Navigasi antar sub-halaman via tab** `InsightsTabs.vue` (Soal · Event · Siswa) di setiap list page — bukan 3 menu terpisah. Semua sub-halaman (questions/events/students) tetap di-gate `require_insights_access()` (admin unscoped, non-admin wajib role `Insights`, teacher school-scoped, siswa 403).
- Halaman `/insights`: list soal dengan kolom Akurasi, Avg dwell, Rapid-guess %, Drop-off %, badge **flag** (label pertama) bila terdeteksi. **Sort** (default **Paling sering**/`attempts`): `attempts` (default), `updated` (terbaru diperbarui), `name`. Tiap header metrik punya ikon **?** (Tooltip) + tombol **Glosarium** di header.
- Detail `/insights/:name`: distractor distribution (BarChart frappe-ui), dwell histogram, **dwell per opsi final** (bar horizontal), **distribusi kedalaman gulir**, **badge multi-label** (`hard_content` / `poor_readability` / `misconception`), ringkasan rekomendasi ("Simplify / revise distractor B / OK"). Stat grid menampilkan avg dwell keseluruhan, split **benar/salah**, **deliberation**, **p50/p90**, **word count**, dan **dwell/100 kata** — supaya germane vs extraneous load & efek panjang konten terlihat eksplisit. Tiap label stat punya ikon **?** (Tooltip).
- **Glosarium & tooltip (Phase 1 UI):** komponen `MetricLabel.vue` (label + Tooltip `?`) dipakai di list & detail; `GlossaryDialog.vue` = dialog glosarium (pengantar CLT 3 beban + definisi tiap metrik & flag). Sumber teks: `insights.help.*` & `insights.glossary.*` (EN+ID). Definisi metrik terpusat di `features/insights/metrics.ts`.
- **Tour (Phase 1 UI):** `tour.insights` (roles `['staff','teacher']`) — overview list, penjelasan metrik, tombol glosarium, cara buka detail. Target `data-tour`: `insights-list`, `insights-help`, `insights-detail`.

> **Catatan telemetry blok:** observasi blok dan heatmap sudah dihapus dari FE karena tidak dapat membedakan "terlihat" dari "dibaca". Kolom/field backend dipertahankan agar data lama dan kontrak API tidak berubah.
- i18n EN+ID penuh (`insights.*`, `nav.insights`, `route.Insights*`).
- Teacher melihat data sekolahnya saja (agregat di-scope `school_id`); staff/admin semua sekolah.

## 6a. Insights per Event (Fase 6)

Event = kumpulan soal + **batas waktu** (menit). Group by event menambah dimensi CLT yang tak terlihat di level soal: **tekanan waktu** (extraneous) & **kelelahan kumulatif**.

| Endpoint | Gate | Deskripsi |
|----------|------|-----------|
| `GET /api/v1/insights/events` | staff/teacher/admin | List event: attempts, completion %, avg score, accuracy %, avg dwell, rapid-guess %, flags. Teacher school-scoped (via attempt→student). |
| `GET /api/v1/insights/events/:name` | staff/teacher/admin | Detail event: stat + **per-question breakdown** (akurasi & avg dwell per soal) + **fatigue curve** (drop-off per `position_in_attempt`). |

Metrik & flag event:
- **completionPct** = selesai ÷ attempts (dropout tinggi = overload).
- **rapidGuessPct** = tekanan waktu (jawab <4 dtk).
- **flags**: `hard_content` (akurasi<50), `time_pressure` (rapid≥40%), `high_dropout` (completion<60%). `overload = bool(flags)`.
- **fatigue curve**: sebaran attempt ditinggalkan per posisi → lonjakan di akhir = kelelahan.

Presenter: `EventInsightOut` / `EventInsightDetailOut` (camelCase, null diomit). UI: tab **Events** (di dalam menu Insight) → list + detail. **Sort** (default `attempts`): `attempts` / `updated` / `name`.

## 6b. Insights per Siswa (Fase 7)

Staff & guru **saja** — siswa tidak pernah melihatnya. Guru **school-scoped** (siswa sekolahnya) untuk memberi **dukungan**; admin/staff semua. Kolom `user_id` di `question_interactions` = `students.user_id` (= `users.id`).

| Endpoint | Gate | Deskripsi |
|----------|------|-----------|
| `GET /api/v1/insights/students` | staff/teacher/admin | List siswa: attempts (practice+event), accuracy %, avg dwell, flag `needs_support`. Guru school-scoped; search nama/email; filter `schoolId` (admin/staff — guru mengabaikannya, scope tetap menang). |
| `GET /api/v1/insights/students/:userId` | staff/teacher/admin | Detail: profil + **trend** (akurasi paruh awal vs akhir → improving/declining/stable) + **struggling questions** (soal salah, terburuk dulu). Guru hanya sekolahnya (404 bila lain). |

Metrik & flag siswa:
- **attempts** = jumlah practice + event attempt.
- **accuracyPct** = benar / terjawab (practice + event).
- **strugglingCount** = jumlah soal ber-<50% ( ascending → terburuk dulu).
- **trend** = `improving` bila paruh akhir ≥5% lebih tinggi; `declining` bila ≥5% lebih rendah; else `stable`. (Expertise reversal: skema terbentuk → beban turun.)
- **flag `needs_support`**: attempts ≥3 **dan** akurasi <50.
- **Privasi:** agregat + list per-siswa hanya untuk staff/guru; **siswa 403** (`require_insights_access`). Tidak ada keystroke/essay (lihat §7).

Presenter: `StudentInsightOut` / `StudentInsightDetailOut`. UI: tab **Students** (di dalam menu Insight) → `/insights/students` + `/insights/students/:userId`. **Sort** (default `attempts`): `attempts` / `updated` / `name`. **Filter sekolah**: Select di toolbar list hanya untuk admin/staff (guru sudah school-scoped, Select disembunyikan); memilih sekolah mengirim `schoolId` & metrik (dwell) ikut ter-scope ke sekolah itu.

## 7. Privasi & etika (siswa = minor)

- Tidak ada keystroke logging, tidak ada isi essay, tidak ada identitas selain `user_id` (FK, diperlukan untuk scope & purge cascade).
- Agregat saja di UI; tidak ada halaman "lihat detail siswa X".
- Purge student (yang sudah ada) menghapus baris interactions-nya.
- Sebelum go-live: 1 baris notice di halaman practice/event ("Perilaku menjawab dicatat secara anonim untuk perbaikan soal") — **butuh keputusan copy & penempatan dari reviewer**.

## 8. Non-goals MVP

- Bukan event stream mentah; analytics realtime; A/B testing konten; ML/klasifikasi otomatis; integrasi LMS luar. Semua bisa ditambah nanti di atas skema ini.

## 9. Migrasi

Fitur baru (bukan alpha) → **revision baru** `20261115_1_insights.py` (`down_revision` = head `20261114_9`), eksplisit (tanpa autogenerate), sesuai aturan `AGENTS.md` §Migrations. `0001_initial.py` tidak disentuh. Sudah divalidasi: `flask db upgrade` hijau di DB scratch, dan indeks migrasi selaras dengan model (`ix_question_interactions_*`).

## 10. Testing & dokumentasi

- `tests/test_insights.py`: ingest upsert, gate (403 non-staff/teacher), teacher scoping (tidak lihat sekolah lain), agregasi akurasi/dwell/flip-flop/drop-off, **split dwell benar/salah + reading/deliberation + persentil p50/p90**, **baseline mengecualikan staff test-mode**.
- `tests/test_docs.py`: 7 baris endpoint di tabel §API Endpoints `AGENTS.md`.
- `tests/test_contract.py`: camelCase + error keys.
- FE: typecheck + build; i18n parity EN/ID.

## 11. Pertanyaan terbuka (keputusan reviewer)

1. Notice privasi di runner — setuju teks & lokasi seperti §7?
2. Ambang `overload flag` (≥1.25× avg global scope + akurasi < 50 + readership < 0.7) — boleh default dulu, dikalibrasi belakangan?
3. Threshold rapid-guess `4000 ms` — cocok untuk soal bergambar/baca panjang? (alternatif: relatif terhadap median kategori)
4. `answer_sequence` — setuju disimpan (opsi saja, tanpa tahu jawaban benar) untuk flip-flop analysis?
5. Insights menu di-order di mana? Usulan: setelah Practice Review.

---

**Fase pengayaan metrik CLT (semua menunggu approval):**

| Fase | Isi | Migration / breaking |
|------|-----|----------------------|
| 1b (selesai) | Split dwell benar/salah, reading vs deliberation, p50/p90, baseline tanpa staff test-mode | Kontrak presenter (aditif) |
| 2 (selesai) | Distribusi kedalaman baca (dihentikan; field backend dipertahankan) | Kontrak (aditif) |
| 3 (selesai) | Idle-pause / visibility + `firstAnswerMs` jadi active-time (fix `firstSeenAt`) di runner FE | Instrumen FE |
| 4a (selesai) | Word count + dwell/100 kata + **dwell per opsi** (semua read-time, tanpa kolom baru) | Kontrak (aditif) |
| 4b (selesai) | `position_in_attempt` + `blocks_seen_idx` (heatmap dihentikan di FE; field backend dipertahankan) — migrasi `20261116_2` | Migration + kontrak (aditif) |
| 5 (selesai) | Overload multi-label (`hard_content` / `poor_readability` / `misconception`) + `flags`; `overload = bool(flags)` | Kontrak (aditif) |
| 6 (selesai) | Insights per **Event**: `/insights/events` + `/insights/events/:name` (per-question breakdown + fatigue) + nav | Kontrak (aditif) |
| 7 (selesai) | Insights per **Siswa** (staff+guru only, school-scoped) — `/insights/students` + `/insights/students/:userId` (trend + struggling) + nav | Kontrak (aditif) + privasi |
