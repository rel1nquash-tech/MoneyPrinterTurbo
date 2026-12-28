# Start Smaller Studio (`@StartSmallerStudio`) — Üretim & Otomasyon Kiti

Bu klasör, **Start Smaller Studio** YouTube kanalının izlenmesini artırmak için üretilen tüm yayın varlıklarını, senaryoları, 1080p/9:16 video dosyalarını ve yerel YouTube Data API v3 otomasyon aracını içerir.

> **Önemli Not:** Bu ortamda kişisel YouTube Studio oturumu / OAuth token'ı bulunmadığından kanal içi ayarlar (liste dışı yapma, oynatma listeleri, thumbnail/MP4 yükleme, sabitlenmiş yorum ve topluluk anketleri) doğrudan buluttan değiştirilmez. Bunun yerine aşağıdaki **iki seçenekten biriyle** her şeyi hızlıca yayına alabilirsiniz:
> 1. **Tek Komut API Otomasyonu:** Kendi bilgisayarınızda `youtube_studio_sync.py` + Google Cloud `client_secret.json` ile (aşağıda).
> 2. **15 Dakikalık Manuel Kokpit:** `start_smaller_studio_cockpit.html` etkileşimli kontrol panelindeki tek tık kopyala butonlarıyla.

---

## 1. Hazır Yayın Varlıkları

### 10/10 Yüklemeye Hazır 9:16 Shorts MP4 (`renders/`)
Tüm videolar `1080x1920`, H.264 `yuv420p`, 30fps, AAC 192k 48kHz, `en-US-AndrewMultilingualNeural` (+8%) WordBoundary senkronlu kinetik altyazılı, üst amber ilerleme çubuklu ve ducked BGM'lidir.

| Bölüm | Takvim | Dosya |
| :--- | :--- | :--- |
| EP01 | Hafta 1 • Pzt | `start_smaller_studio/renders/ep01_your_todo_list_is_why_you_cant_start.mp4` |
| EP02 | Hafta 1 • Çar | `start_smaller_studio/renders/ep02_the_ugly_draft_rule.mp4` |
| EP03 | Hafta 1 • Cum | `start_smaller_studio/renders/ep03_why_ill_do_it_later_always_wins.mp4` |
| EP04 | Hafta 2 • Pzt | `start_smaller_studio/renders/ep04_delete_your_morning_routine.mp4` |
| EP05 | Hafta 2 • Çar | `start_smaller_studio/renders/ep05_stop_cleaning_your_desk.mp4` |
| EP06 | Hafta 2 • Cum | `start_smaller_studio/renders/ep06_the_3_word_file_name.mp4` |
| EP07 | Hafta 3 • Pzt | `start_smaller_studio/renders/ep07_why_you_doomscroll_before_hard_tasks.mp4` |
| EP08 | Hafta 3 • Çar | `start_smaller_studio/renders/ep08_never_end_workday_on_finished_task.mp4` |
| EP09 | Hafta 3 • Cum | `start_smaller_studio/renders/ep09_close_every_tab_except_one.mp4` |
| EP10 | Hafta 4 • Pzt | `start_smaller_studio/renders/ep10_i_timed_how_long_starting_takes.mp4` |

### 2/2 Yüklemeye Hazır 16:9 Uzun Video MP4 (`renders/`) + Ses/SRT Kitleri (`longform_audio/`)
`1920x1080`, 30fps, H.264 `yuv420p`, AAC 192k 48kHz, doğrulanmış SRT/chapter zaman damgalarına senkron animasyonlu sunum ve üst amber ilerleme çubuğu:

- **LF01 (`5:47`):** `start_smaller_studio/renders/lf01_tested_5_anti_procrastination_rules.mp4`
  - Senaryo: `longform_scripts/lf01_tested_5_anti_procrastination_rules.md`
  - Ses/SRT/Chapters: `longform_audio/lf01_voice_with_bgm.mp3`, `lf01_voice_clean.mp3`, `lf01_captions.srt`, `lf01_verified_chapters.txt`
  - Thumbnail: `thumbnails/thumb_only_1_worked.jpg`
- **LF02 (`3:33`):** `start_smaller_studio/renders/lf02_the_blank_page_cure.mp4`
  - Senaryo: `longform_scripts/lf02_the_blank_page_cure.md`
  - Ses/SRT/Chapters: `longform_audio/lf02_voice_with_bgm.mp3`, `lf02_voice_clean.mp3`, `lf02_captions.srt`, `lf02_verified_chapters.txt`
  - Thumbnail (A/B): `thumbnails/thumb_blank_page_5min.jpg` ve `thumbnails/thumb_ugly_draft_cure.jpg`

### 5 Adet 16:9 Özel Thumbnail (`thumbnails/`)
- `thumb_60sec_reset.jpg` (`RLKxsX7w5yc` A/B Varyant A — `JUST 60 SEC`)
- `thumb_why_you_freeze.jpg` (`RLKxsX7w5yc` A/B Varyant B — `WHY YOU FREEZE`)
- `thumb_only_1_worked.jpg` (`LF01` — `ONLY 1 WORKED`)
- `thumb_blank_page_5min.jpg` (`LF02` A/B Varyant A — `0 WORDS` / `5 MIN DRAFT`)
- `thumb_ugly_draft_cure.jpg` (`LF02` A/B Varyant B — `WRITE FASTER`)

### Metadata, Kontrol Listeleri ve Anketler
- `channel_cleanup_checklist.md` — 7 liste dışı video ID'si, Bio, Anahtar Kelimeler, Ana Sayfa rafları, 2 oynatma listesi, `RLKxsX7w5yc` yenilemesi ve 12 Shorts başlık temizliği
- `community_polls_and_longform.md` — 8 hazır Topluluk Anketi ve uzun video rehberi
- `shorts_10_pack.json` & `upload_queue.md` — 10 Shorts'un senaryo, açıklama, sabit yorum ve CLI verisi
- `preset.json` & `prompts/system_prompt.txt` — MoneyPrinterTurbo kanal stil ayarları

---

## 2. `youtube_studio_sync.py` — Yerel API Otomasyon Aracı

Varsayılan mod **dry-run**'dır (hiçbir değişiklik yapmaz, yalnızca stdlib kullanır).

```bash
# 1) Önizleme (hiçbir veri değişmez, tüm dosya ve ID'leri doğrular)
python3 start_smaller_studio/youtube_studio_sync.py --schedule-start 2026-12-21

# 2) İsteğe bağlı JSON plan çıktısı
python3 start_smaller_studio/youtube_studio_sync.py --schedule-start 2026-12-21 --export-plan /tmp/sss_plan.json

# 3) Kendi bilgisayarınızda Google Cloud Desktop OAuth ile canlı uygulama
pip install google-api-python-client google-auth-oauthlib
python3 start_smaller_studio/youtube_studio_sync.py \
  --apply --client-secret client_secret.json \
  --schedule-start 2026-12-21 --post-comments
```

**Otomatize edilen adımlar:** 7 niş dışı videoyu `unlisted` yapma (silmeden), `RLKxsX7w5yc` başlık/açıklama/etiket/thumbnail güncelleme, 12 Shorts başlığından `#Shorts` kaldırma, 2 oynatma listesini oluşturup videoları ekleme, 10 Shorts MP4'ü Pzt/Çar/Cum `publishAt` ile yükleme, LF01 ve LF02 1080p MP4 + özel thumbnail + `.srt` altyazı yükleme ve üst düzey yorum gönderme.

**Google API'nin açmadığı 4 manuel YouTube Studio adımı:**
1. Kanal Bio, Anahtar Kelimeler ve Ana Sayfa (Home) sekme rafları
2. Thumbnail A/B `Test & Compare` (`RLKxsX7w5yc` ve `LF02` ikinci varyantları)
3. Shorts videolarında `İlgili Video (Related Video)` -> `RLKxsX7w5yc` bağlantısı
4. Üst yorumları `Sabitleme (Pin)` ve 8 Topluluk Anketini yayınlama

---

## 3. Üretim Scriptleri ve Testler

Ana MoneyPrinterTurbo çekirdeğine (`app/`, `webui/`, `cli.py`, `test/`) dokunulmamıştır. Render sanal ortamı depo dışındadır: `/home/antigravity/.venv-sss-render`.

```bash
# Stdlib testleri (produce_short + youtube_studio_sync)
python3 -m unittest start_smaller_studio/test_produce_short.py start_smaller_studio/test_youtube_studio_sync.py -v

# Render testleri (kinetic Shorts + longform ses + longform video)
/home/antigravity/.venv-sss-render/bin/python -m unittest \
  start_smaller_studio/test_render_kinetic_short.py \
  start_smaller_studio/test_render_longform_audio.py \
  start_smaller_studio/test_render_longform_video.py -v

# Uzun video yeniden render (isteğe bağlı)
/home/antigravity/.venv-sss-render/bin/python start_smaller_studio/render_longform_video.py --target lf01
/home/antigravity/.venv-sss-render/bin/python start_smaller_studio/render_longform_video.py --target lf02
```
