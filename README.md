# 🤖 Vision RPA — AI Automation Platform

> Cross-platform desktop bot sử dụng computer vision (template matching) để tự động điền form web và scrape data — điều khiển qua web dashboard, **không dùng Selenium hay browser driver**.

---

## 📋 Mục Lục

1. [Tổng quan hệ thống](#-1-tổng-quan-hệ-thống)
2. [Yêu cầu hệ thống](#-2-yêu-cầu-hệ-thống)
3. [Cài đặt](#-3-cài-đặt)
4. [Khởi động](#-4-khởi-động)
5. [Hướng dẫn sử dụng Dashboard](#-5-hướng-dẫn-sử-dụng-dashboard)
6. [Chạy Automation thật](#-6-chạy-automation-thật---từng-bước)
7. [Trang Demo](#-7-trang-demo-portfolio)
8. [Tạo Workflow mới](#-8-tạo-workflow-mới-cho-website-khác)
9. [Tạo Template Images](#-9-tạo-template-images)
10. [Cấu trúc CSV](#-10-cấu-trúc-csv-inputoutput)
11. [Xử lý lỗi](#-11-xử-lý-lỗi--manual-override)
12. [API Reference](#-12-api-reference)
13. [Cấu trúc thư mục](#-13-cấu-trúc-thư-mục)
14. [FAQ](#-14-faq)

---

## 🧠 1. Tổng Quan Hệ Thống

### Hệ thống làm gì?

Bot tự động hóa thao tác trên trình duyệt web **thật** (Chrome, Firefox, Brave, Opera) bằng cách:

1. **Chụp màn hình** máy tính (screen capture)
2. **Tìm UI elements** (nút, input, label) bằng so khớp ảnh mẫu (template matching)
3. **Click + Gõ text** bằng chuột/bàn phím ảo
4. **Kiểm tra kết quả** bằng so sánh ảnh trước/sau
5. **Xuất CSV** với dữ liệu đầu vào + đầu ra

### Điểm đặc biệt

- ❌ **KHÔNG** dùng Selenium, WebDriver, Playwright, DOM access
- ✅ **CHỈ** dùng: chụp màn hình + nhận diện ảnh + chuột/bàn phím
- ✅ Chạy trên **Windows, Linux, macOS**
- ✅ Hoạt động với **mọi browser** cài trên máy

### Sơ đồ hoạt động

```
┌─────────────────────────────────────────────────────────────┐
│                    OPERATOR (Người dùng)                    │
│                                                             │
│  1. Mở Dashboard → Nhập data (CSV hoặc Manual)             │
│  2. Chọn Browser + Workflow → Bấm Start                    │
│  3. Theo dõi realtime → Xử lý lỗi nếu có                  │
│  4. Download CSV kết quả                                    │
└─────────────┬───────────────────────────────────────────────┘
              │ REST API + WebSocket
              ▼
┌─────────────────────────────────────────────────────────────┐
│                    BACKEND (Python FastAPI)                  │
│                                                             │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐  ┌───────────┐  │
│  │ Screen   │→ │ OpenCV    │→ │ Action   │→ │ Workflow  │  │
│  │ Capture  │  │ Match     │  │ Engine   │  │ Engine    │  │
│  │ (mss)    │  │ Template  │  │ click,   │  │ step FSM  │  │
│  │          │  │ matching  │  │ type,    │  │ retry,    │  │
│  │          │  │           │  │ verify   │  │ pause     │  │
│  └──────────┘  └───────────┘  └──────────┘  └───────────┘  │
│                                                             │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐                 │
│  │ Browser  │  │ Event     │  │ CSV      │                 │
│  │ Control  │  │ Bus       │  │ Pipeline │                 │
│  │ (open,   │  │ (realtime │  │ (export) │                 │
│  │  focus)  │  │  notify)  │  │          │                 │
│  └──────────┘  └───────────┘  └──────────┘                 │
└─────────────────────────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────────────────────┐
│              BROWSER THẬT (Chrome/Firefox/...)               │
│                                                             │
│  Bot nhìn màn hình → tìm nút → click → gõ text → verify   │
└─────────────────────────────────────────────────────────────┘
```

---

## 💻 2. Yêu Cầu Hệ Thống

### Bắt buộc

| Thành phần | Phiên bản | Ghi chú |
|-----------|-----------|---------|
| Python | 3.10+ | Backend server |
| Node.js | 18+ | Frontend dashboard |
| npm | 9+ | Package manager |
| Browser | Bất kỳ | Chrome, Firefox, Brave, Opera |

### Tùy chọn (nâng cao)

| Thành phần | Dùng cho |
|-----------|----------|
| CUDA GPU | Tăng tốc YOLO AI detection |
| `xdotool` | Focus window trên Linux |

---

## 📦 3. Cài Đặt

### Bước 1: Clone project

```powershell
cd Desktop
git clone <repo-url> Freelance
cd Freelance
```

### Bước 2: Cài đặt Backend (Python)

```powershell
# Tạo virtual environment
python -m venv .venv

# Kích hoạt (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Kích hoạt (Linux/Mac)
# source .venv/bin/activate

# Cài dependencies chính
pip install -r requirements.txt
```

**Cài AI nâng cao (tùy chọn):**
```powershell
pip install -r requirements-ai.txt
```

### Bước 3: Cài đặt Frontend (Next.js)

```powershell
cd frontend
npm install
cd ..
```

### Bước 4: Tạo demo assets

```powershell
python scripts/generate_demo_assets.py
```

Lệnh này tạo ra 9 ảnh template trong `templates/demo-assets/`:
- `name-label.png`, `email-label.png`, `city-label.png` — ảnh label
- `name-ready.png`, `email-ready.png`, `city-ready.png` — ảnh "đã nhập"
- `submit-button.png` — ảnh nút Submit
- `success-badge.png`, `error-badge.png` — ảnh kết quả

---

## 🚀 4. Khởi Động

**Mở 2 terminal riêng biệt:**

### Terminal 1 — Backend

```powershell
cd Freelance
.\.venv\Scripts\Activate.ps1
python main.py
```

Kết quả:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
```

### Terminal 2 — Frontend

```powershell
cd Freelance\frontend
npm run dev
```

Kết quả:
```
▲ Next.js 16.2.3 (Turbopack)
- Local: http://localhost:3000
✓ Ready in 420ms
```

### Xác nhận hoạt động

| URL | Phải thấy |
|-----|-----------|
| `http://127.0.0.1:8000` | Trang web backend (có thể hiện JSON) |
| `http://127.0.0.1:8000/demo/form` | Form demo (trang web mà bot sẽ điền) |
| `http://localhost:3000` | Dashboard chính (dark mode, sidebar) |
| `http://localhost:3000/demo` | Trang demo animation |

---

## 🖥️ 5. Hướng Dẫn Sử Dụng Dashboard

Mở trình duyệt → vào **http://localhost:3000**

### 5.1 Giao diện chính

```
┌──────┬─────────────────────────────────────────┬──────────────┐
│      │                                         │              │
│  S   │        LIVE SCREEN VIEW                 │   EVENT      │
│  I   │   (Xem màn hình realtime)               │   TIMELINE   │
│  D   │                                         │              │
│  E   ├────────────────────┬────────────────────┤  (Log sự     │
│  B   │                    │                    │   kiện       │
│  A   │   METRICS PANEL    │   CONTROL PANEL    │   realtime)  │
│  R   │  (Thống kê)        │  (Điều khiển)      │              │
│      │                    │                    │              │
└──────┴────────────────────┴────────────────────┴──────────────┘
```

### 5.2 Sidebar (thanh bên trái)

3 nút chuyển trang:

| Icon | Trang | Chức năng |
|------|-------|-----------|
| ⚡ | **Dashboard** | Màn hình điều khiển chính |
| ▶️ | **Replay** | Xem lại automation đã chạy (timeline + frames) |
| 🧪 | **Debug** | Kiểm tra chi tiết từng step (before/after + scores) |

Phía dưới sidebar:
- 🟢 **Đèn xanh** = Backend đang kết nối
- 🔴 **Đèn đỏ** = Mất kết nối backend

### 5.3 Metrics Panel — Bảng thống kê

| Chỉ số | Ý nghĩa |
|--------|---------|
| **Total Inputs** | Tổng số dòng dữ liệu đã nạp (từ CSV hoặc Manual) |
| **Completed** | Số automation đã hoàn thành thành công |
| **Success Rate** | Tỷ lệ thành công (%) |
| **Failed Steps** | Tổng số bước bị lỗi |
| **Retries** | Tổng số lần retry (thử lại) |
| **Current Step** | Step đang thực thi (vd: "type_name") |

Badge trạng thái hệ thống:
- ⚪ **IDLE** — Chờ, chưa làm gì
- 🔵 **RUNNING** — Đang chạy automation
- 🟢 **DONE** — Hoàn thành
- 🟡 **WAIT_MANUAL** — Đang chờ operator xử lý thủ công
- 🔴 **ERROR** — Gặp lỗi

### 5.4 Control Panel — Bảng điều khiển

#### A. Chọn Browser + Workflow

```
┌─────────────────────┬─────────────────────┐
│ Browser             │ Workflow            │
│ ┌─────────────────┐ │ ┌─────────────────┐ │
│ │ chrome       ▼  │ │ │ demo_form    ▼  │ │
│ └─────────────────┘ │ └─────────────────┘ │
└─────────────────────┴─────────────────────┘
```

- **Browser**: Dropdown liệt kê browser có trên máy (chrome, firefox, brave, opera)
- **Workflow**: Dropdown liệt kê file `.yaml` trong thư mục `workflows/`

#### B. Nạp dữ liệu (2 cách)

**Cách 1: Upload CSV**
```
┌── CSV Intake ──────────────────────────────┐
│  [Choose File]  demo_input.csv             │
│  ✅ 2 rows loaded                          │
└────────────────────────────────────────────┘
```
- Bấm "Choose File" → chọn file `.csv`
- File CSV cần có header: `name,email,city`
- Hiện số dòng đã load

**Cách 2: Nhập thủ công**
```
┌── Manual Input ────────────────────────────┐
│  [  Name  ] [  Email  ] [  City  ]         │
│  [ Add Row ]                               │
└────────────────────────────────────────────┘
```
- Điền thông tin → bấm "Add Row"
- Có thể add nhiều row

#### C. Nút điều khiển

| Nút | Khi nào dùng | Tác dụng |
|-----|-------------|----------|
| **▶ Start Run** | Sau khi nạp data | Bắt đầu chạy automation |
| **⏸ Pause** | Khi đang chạy | Tạm dừng automation |
| **▶ Resume** | Khi đang pause | Tiếp tục chạy |
| **⚡ Override** | Khi lỗi (WAIT_MANUAL) | Bỏ qua bước lỗi, chạy tiếp |
| **↓ Download CSV** | Sau khi chạy xong | Tải file CSV kết quả |

### 5.5 Event Timeline — Log sự kiện

```
┌── EVENT STREAM ────────────────────────────┐
│  🔍 [ Filter events... ]                  │
│                                            │
│  🟢 step_completed  type_name    120ms     │
│  🟢 step_completed  type_email   95ms      │
│  🔵 step_started    type_city             │
│  🔴 step_failed     submit      timeout   │
│  🟡 state_changed   WAIT_MANUAL           │
│                                            │
│  Click vào event → xem JSON payload        │
└────────────────────────────────────────────┘
```

- Cập nhật realtime qua WebSocket
- Filter tìm kiếm event
- Click event → expand xem chi tiết

### 5.6 Live Screen View

- Stream MJPEG — xem màn hình máy tính đang làm gì
- Overlay detection boxes khi tìm thấy UI element
- Hiện tên step đang chạy

---

## ▶️ 6. Chạy Automation Thật — Từng Bước

### Bước 1: Đảm bảo cả 2 server đang chạy

```
Terminal 1: python main.py          → http://127.0.0.1:8000 ✅
Terminal 2: npm run dev (frontend)  → http://localhost:3000 ✅
```

### Bước 2: Mở Dashboard

Mở trình duyệt → `http://localhost:3000`

### Bước 3: Chọn Browser

Dropdown "Browser" → chọn `chrome` (hoặc browser bạn muốn)

### Bước 4: Chọn Workflow

Dropdown "Workflow" → chọn `demo_form` (workflow mẫu)

### Bước 5: Nạp dữ liệu

**Option A — CSV file:**
- Bấm "Choose File" → chọn `examples/input/demo_input.csv`
- Hiện "2 rows loaded"

**Option B — Manual:**
- Nhập Name: `Nguyen Van A`
- Nhập Email: `a@example.com`
- Nhập City: `Ha Noi`
- Bấm "Add Row"

### Bước 6: Bấm "▶ Start Run"

Hệ thống sẽ tự động:

```
1. 🌐 Mở Chrome → truy cập http://127.0.0.1:8000/demo/form
2. 🔍 Chờ form load (tìm ảnh name-label.png)
3. 👁️ Tìm label "Name" trên màn hình
4. 🖱️ Click vào ô input bên cạnh
5. ⌨️ Gõ tên (vd: "Nguyen Van A")
6. ✅ Kiểm tra đã gõ đúng
7. 👁️ Tìm label "Email" → Click → Gõ → Verify
8. 👁️ Tìm label "City" → Click → Gõ → Verify
9. 🖱️ Tìm nút Submit → Click
10. ✅ Kiểm tra badge "Success" xuất hiện
11. 📊 Ghi kết quả vào CSV
12. 🔄 Lặp lại cho row tiếp theo
```

### Bước 7: Theo dõi

- **Live Screen View**: Xem bot đang làm gì
- **Event Timeline**: Xem log step-by-step
- **Metrics**: Xem tiến độ (1/2 completed, v.v.)

### Bước 8: Xử lý lỗi (nếu có)

Nếu bot không tìm thấy element:
1. Trạng thái chuyển → **WAIT_MANUAL**
2. Event Timeline hiện 🔴 lỗi
3. **Bạn tự thao tác thủ công** trên browser để hoàn thành bước đó
4. Quay lại Dashboard → bấm **"⚡ Override"**
5. Bot tiếp tục từ bước tiếp theo

### Bước 9: Tải kết quả

Sau khi chạy xong (trạng thái DONE):
- Bấm **"↓ Download CSV"**
- File `automation_output.csv` được tải về

---

## 🎬 7. Trang Demo (Portfolio)

URL: **http://localhost:3000/demo**

Trang này **giả lập** animation automation — **KHÔNG cần backend**, dùng để demo cho recruiter/client.

### Cách dùng:
1. Mở `localhost:3000/demo`
2. Bấm **"Run Automation →"**
3. Xem animation:
   - 🔵 Cursor AI di chuyển tới từng field
   - ⌨️ Tự gõ text character-by-character
   - ✅ Badge "Verified" hiện lên
   - 📋 AI Activity Panel cập nhật realtime
4. Kết thúc → **"Automation Completed"** + thống kê
5. Bấm **"Run Again"** để chạy lại

---

## 📝 8. Tạo Workflow Mới (Cho Website Khác)

Tạo file `.yaml` trong thư mục `workflows/`. Ví dụ `workflows/my_site.yaml`:

```yaml
id: my_site_form
name: "My Website Automation"
description: "Điền form trên website XYZ"
target_url: https://example.com/form
output_columns:
  - result_status

steps:
  # Bước 1: Mở browser
  - id: launch
    action: launch_browser
    timeout: 8

  # Bước 2: Focus browser window
  - id: focus
    action: focus_browser
    timeout: 8
    retry_count: 3

  # Bước 3: Chờ form load (tìm ảnh nào đó trên trang)
  - id: wait_form
    action: wait_for
    template: [my-site/form-loaded.png]
    verify_template: [my-site/form-loaded.png]
    timeout: 15
    threshold: 0.7

  # Bước 4: Gõ vào field Name
  - id: type_name
    action: type
    template: [my-site/name-label.png]    # Ảnh label "Name" trên web
    verify_template: [my-site/name-filled.png]  # Ảnh sau khi đã nhập
    input_value: name                      # Lấy từ cột "name" trong CSV
    timeout: 8
    retry_count: 3
    threshold: 0.7
    params:
      offset_ratio_x: 1.5    # Click sang phải 1.5 lần width (vào ô input)
      offset_ratio_y: 0.0

  # Bước 5: Click nút Submit
  - id: submit
    action: click
    template: [my-site/submit-btn.png]
    verify_template: [my-site/success-msg.png]
    timeout: 8
    threshold: 0.7

  # Bước 6: Đọc kết quả
  - id: extract
    action: extract_text
    template: [my-site/success-msg.png, my-site/error-msg.png]
    verify_template: [my-site/success-msg.png, my-site/error-msg.png]
    timeout: 4
    params:
      output_key: result_status
      status_map:
        my-site/success-msg.png: "success"
        my-site/error-msg.png: "failed"
```

### Các action có sẵn:

| Action | Mô tả | Cần template? |
|--------|--------|---------------|
| `launch_browser` | Mở browser + truy cập target_url | Không |
| `focus_browser` | Focus vào cửa sổ browser | Không |
| `wait_for` | Chờ cho đến khi template xuất hiện | Có |
| `click` | Tìm template → click vào đó | Có |
| `type` | Tìm template → click bên cạnh → gõ text | Có |
| `scroll` | Cuộn trang | Không |
| `hotkey` | Nhấn tổ hợp phím (Ctrl+A, v.v.) | Không |
| `extract_text` | Đọc trạng thái bằng template matching | Có |

### Params quan trọng:

| Param | Mô tả | Mặc định |
|-------|--------|---------|
| `threshold` | Độ chính xác template matching (0.0 → 1.0) | 0.82 |
| `timeout` | Thời gian chờ tối đa (giây) | 10 |
| `retry_count` | Số lần thử lại | 3 |
| `on_fail` | Hành vi khi lỗi: `pause`, `skip`, `abort` | pause |
| `offset_ratio_x` | Dịch click sang phải bao nhiêu lần width | 0.0 |
| `offset_ratio_y` | Dịch click xuống bao nhiêu lần height | 0.0 |

---

## 📸 9. Tạo Template Images

Template là ảnh chụp một phần nhỏ của màn hình — dùng để bot nhận diện UI element.

### Quy trình:

1. **Mở target website** trên browser
2. **Chụp màn hình** (Win+Shift+S trên Windows)
3. **Cắt đúng phần** cần nhận diện (vd: chỉ chữ "Name", không lấy thừa)
4. **Lưu vào** `templates/<tên-workflow>/`

### Ví dụ:

```
Trang web thật:          Ảnh bạn chụp + cắt:
                          
┌──────────────────┐     ┌──────────┐
│ Name: [________] │ →   │   Name   │  ← name-label.png (chỉ chữ "Name")
│ Email:[________] │     └──────────┘
│ [  Submit  ]     │     ┌──────────┐
└──────────────────┘     │  Submit  │  ← submit-btn.png (chỉ nút Submit)
                         └──────────┘
```

### Tips chụp template tốt:

| ✅ Nên | ❌ Không nên |
|--------|-------------|
| Chụp chỉ text/icon cần thiết | Chụp cả vùng lớn xung quanh |
| Chụp ở zoom 100% | Chụp ở zoom khác 100% |
| Nền phải consistent | Chụp phần có animation/thay đổi |
| Kích thước 50-200px | Quá nhỏ (<20px) hoặc quá lớn (>500px) |
| File PNG, không nén | File JPEG bị nén mất chi tiết |

### Cấu trúc thư mục template:

```
templates/
├── demo-assets/          ← Cho workflow demo_form
│   ├── name-label.png
│   ├── email-label.png
│   ├── city-label.png
│   ├── submit-button.png
│   ├── success-badge.png
│   └── ...
├── my-site/              ← Cho workflow riêng
│   ├── login-btn.png
│   ├── username-field.png
│   └── ...
```

---

## 📊 10. Cấu Trúc CSV (Input/Output)

### Input CSV (operator cung cấp):

```csv
name,email,city
Alice Example,alice@example.com,Bangkok
Bob Test,bob@test.com,Ha Noi
Charlie Demo,charlie@demo.com,Da Nang
```

- Header phải khớp với `input_value` trong workflow YAML
- Mỗi dòng = 1 lần automation

### Output CSV (bot tạo ra):

```csv
name,email,city,result_status,error
Alice Example,alice@example.com,Bangkok,success,
Bob Test,bob@test.com,Ha Noi,success,
Charlie Demo,charlie@demo.com,Da Nang,manual_override_required,extract_visual_state_not_found
```

- Các cột input ở đầu (name, email, city)
- Các cột output ở sau (result_status)
- Cột `error` ghi lỗi nếu có

---

## ⚠️ 11. Xử Lý Lỗi & Manual Override

### Khi bot gặp lỗi:

```
Bot đang chạy step "type_email"
        │
        ▼
Không tìm thấy template "email-label.png"
        │
        ▼
Retry 3 lần → vẫn fail
        │
        ▼
Trạng thái → WAIT_MANUAL
        │
        ▼
Dashboard hiện 🔴 notification
        │
        ▼
┌──────────────────────────────────────────┐
│  Operator nhìn event log:                │
│  🔴 step_failed: type_email              │
│     error: target_not_found              │
│     screenshot: artifacts/error.png      │
│                                          │
│  → Operator mở browser                  │
│  → Tự tay gõ email vào                  │
│  → Quay lại Dashboard                   │
│  → Bấm "⚡ Override"                     │
│                                          │
│  Bot tiếp tục từ step tiếp theo          │
└──────────────────────────────────────────┘
```

### Các loại lỗi thường gặp:

| Lỗi | Nguyên nhân | Cách sửa |
|-----|-------------|----------|
| `target_not_found` | Template không match | Chụp lại template ở đúng zoom/resolution |
| `verification_failed` | Click/type xong nhưng verify fail | Chụp lại verify template |
| `browser_window_not_found` | Không focus được browser | Mở browser thủ công, bấm Override |
| `wait_condition_not_met` | Trang chưa load xong | Tăng timeout trong workflow YAML |
| `workflow_timeout` | Vượt quá thời gian tổng | Tăng `max_duration` trong workflow |

---

## 🔌 12. API Reference

Backend chạy tại `http://127.0.0.1:8000`

### Endpoints chính:

| Method | URL | Mô tả |
|--------|-----|-------|
| GET | `/api/browsers` | Danh sách browser có sẵn |
| GET | `/api/workflows` | Danh sách workflow có sẵn |
| POST | `/api/upload-csv` | Upload file CSV |
| POST | `/api/manual-input` | Nhập data thủ công |
| POST | `/api/start` | Bắt đầu automation |
| POST | `/api/pause` | Tạm dừng |
| POST | `/api/resume` | Tiếp tục |
| POST | `/api/manual-override` | Bỏ qua lỗi, chạy tiếp |
| GET | `/api/output` | Download CSV kết quả |
| GET | `/api/metrics` | Lấy thống kê realtime |
| GET | `/api/events/history` | Lịch sử events |
| GET | `/api/stream` | MJPEG live screen stream |
| GET | `/api/traces` | Danh sách traces (replay) |
| GET | `/api/traces/{id}` | Chi tiết 1 trace |
| GET | `/api/system` | Thông tin hệ thống |
| WS | `/ws` | WebSocket realtime events |

---

## 📂 13. Cấu Trúc Thư Mục

```
Freelance/
├── main.py                    ← Entry point (python main.py)
├── requirements.txt           ← Dependencies chính
├── requirements-ai.txt        ← Dependencies AI (tùy chọn)
│
├── templates/                 ← Ảnh template cho vision matching
│   └── demo-assets/           ← Templates cho demo workflow
│
├── workflows/                 ← File YAML định nghĩa automation
│   └── demo_form.yaml         ← Workflow mẫu
│
├── examples/                  ← File mẫu
│   └── input/
│       └── demo_input.csv     ← CSV mẫu
│
├── artifacts/                 ← Output: CSV kết quả, error screenshots
├── traces/                    ← Dữ liệu replay (frames + JSON)
│
├── vision_rpa/                ← Source code backend
│   ├── config.py              ← Cấu hình paths
│   ├── service.py             ← Service chính (kết nối mọi thứ)
│   ├── vision/                ← OpenCV template matching engine
│   ├── perception/            ← AI perception (YOLO + OCR + fusion)
│   ├── actions/               ← Click, type, verify, retry
│   ├── workflow/              ← FSM workflow engine
│   ├── capture/               ← Screen capture + MJPEG stream
│   ├── browser/               ← OS-level browser control
│   ├── platform/              ← Cross-platform adapters
│   ├── dashboard/             ← FastAPI REST + WebSocket API
│   ├── data/                  ← CSV pipeline
│   └── core/                  ← Events, logging, tracing
│
├── frontend/                  ← Next.js dashboard
│   └── src/
│       ├── app/
│       │   ├── page.tsx       ← Dashboard chính
│       │   └── demo/
│       │       └── page.tsx   ← Trang demo animation
│       ├── components/
│       │   ├── layout/        ← Sidebar
│       │   ├── dashboard/     ← LiveView, Metrics, Events, Controls
│       │   └── demo/          ← FloatingInput, Cursor, Success
│       ├── lib/               ← API client, types
│       ├── stores/            ← Zustand state management
│       └── hooks/             ← WebSocket hook
│
├── web/                       ← Static files served by FastAPI
│   └── static/
│       └── demo_form.html     ← Form HTML mà bot sẽ điền
│
└── scripts/                   ← Utility scripts
    └── generate_demo_assets.py
```

---

## ❓ 14. FAQ

### Q: Bot có cần mở camera không?
**A: Không.** Bot chụp màn hình máy tính (screen capture), không dùng webcam.

### Q: Bot có dùng Selenium không?
**A: Không.** Hoàn toàn dùng OpenCV template matching + PyAutoGUI. Không có DOM access.

### Q: Chạy được trên Mac/Linux không?
**A: Có.** Code detect OS tự động, dùng adapter phù hợp cho mỗi platform:
- Windows: `pygetwindow`
- Linux: `xdotool` (cần cài)
- macOS: `osascript` (có sẵn)

### Q: Nếu website thay đổi giao diện thì sao?
**A:** Chụp lại ảnh template mới, thay vào thư mục `templates/`. Hoặc bật YOLO AI detection (cài `requirements-ai.txt`).

### Q: Threshold bao nhiêu là tốt?
**A:**
- `0.9+` = Rất chính xác, nhưng dễ miss
- `0.7-0.85` = Cân bằng (khuyến nghị)
- `<0.6` = Dễ false positive

### Q: Bot có thể chạy nhiều browser cùng lúc không?
**A: Không.** Mỗi lần chạy 1 browser, 1 workflow. Bot điều khiển chuột/bàn phím thật nên không thể chạy song song.

### Q: Tại sao bot dừng ở WAIT_MANUAL?
**A:** Bot gặp lỗi (không tìm thấy element, timeout, v.v.). Bạn cần:
1. Tự thao tác thủ công trên browser
2. Bấm "⚡ Override" trên Dashboard
3. Bot sẽ tiếp tục

### Q: File CSV output ở đâu?
**A:** `artifacts/automation_output.csv`. Hoặc bấm "↓ Download CSV" trên Dashboard.

### Q: Làm sao chạy demo nhanh?
**A:**
```powershell
# Terminal 1
python main.py

# Terminal 2
cd frontend
npm run dev

# Mở browser → localhost:3000/demo → bấm "Run Automation"
```
