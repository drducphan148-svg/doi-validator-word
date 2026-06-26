# DOI Validator for Word

**Công cụ tự động kiểm tra, đánh số và tạo danh mục tài liệu tham khảo trong Microsoft Word, tích hợp với Crossref API.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

---

## Tính năng

| Tính năng | Mô tả |
|-----------|-------|
| **🔍 Kiểm tra CrossRef** | Tra cứu DOI qua Crossref API — xác thực tài liệu tham khảo có thật hay không |
| **🔢 Đánh số tự động** | Đánh số thứ tự tài liệu tham khảo từ [1] đến [n] theo đúng thứ tự xuất hiện |
| **📚 Tạo danh mục** | Tự động sinh danh mục tài liệu tham khảo chuẩn ICMJE (Vancouver) |
| **📄 Phân tích .docx** | Đọc file Word, tìm citation, phân tích reference section |
| **📊 Báo cáo** | Xuất báo cáo chi tiết: số DOI hợp lệ, thiếu DOI, lỗi format |
| **🎯 Hỗ trợ nhiều format** | Nhận diện Vancouver (ICMJE), APA, Harvard, MLA |
| **🧩 VBA Add-in** | Tích hợp trực tiếp vào Microsoft Word (thanh ribbon) |

---

## Yêu cầu hệ thống

- **Python 3.8** trở lên
- **pip** (trình quản lý gói Python)
- **Microsoft Word** (2016 trở lên, cho VBA integration)

## Cài đặt

### 1. Clone repo

```bash
git clone https://github.com/your-username/doi-validator-word.git
cd doi-validator-word
```

### 2. Cài dependencies

```bash
pip install -r requirements.txt
```

Hoặc cài qua setup.py:

```bash
pip install -e .
```

### 3. Kiểm tra cài đặt

```bash
python -m src.cli doi 10.1007/s12105-012-0359-2
```

Nếu thành công, bạn sẽ thấy thông tin bài báo được trả về từ Crossref.

---

## Sử dụng

### 🔹 Dòng lệnh (CLI)

#### Kiểm tra tài liệu

```bash
python -m src.cli check baiviet.docx
python -m src.cli check baiviet.docx --crossref   # kèm xác thực Crossref
```

#### Xác thực CrossRef

```bash
python -m src.cli validate baiviet.docx
python -m src.cli validate baiviet.docx --json    # xuất JSON
```

#### Đánh số tự động

```bash
python -m src.cli number baiviet.docx                       # tạo file mới
python -m src.cli number baiviet.docx --inplace             # ghi đè file gốc
python -m src.cli number baiviet.docx -o baiviet_final.docx # chỉ định output
```

#### Báo cáo

```bash
python -m src.cli report baiviet.docx
```

#### Tra cứu DOI

```bash
python -m src.cli doi 10.1007/s12105-012-0359-2
```

#### Tìm kiếm trên Crossref

```bash
python -m src.cli search "paranasal sinus mucocele"
python -m src.cli search "paranasal sinus mucocele" --limit 10
```

### 🔹 Scripts

#### Kiểm tra toàn bộ

```bash
python scripts/check_document.py baiviet.docx
python scripts/check_document.py baiviet.docx --crossref
```

#### Đánh số + tạo danh mục

```bash
python scripts/auto_number_refs.py baiviet.docx -o baiviet_numbered.docx
```

### 🔹 Microsoft Word (VBA)

1. Mở Word → **View** → **Macros** → **View Macros**
2. Chọn **Organizer** → Import file `word_addin/ReferenceManager.bas`
3. Chạy macro `ReferenceManagerUI` để mở giao diện
4. Hoặc gán vào ribbon (xem hướng dẫn trong file .bas)

---

## Cấu trúc thư mục

```
doi-validator-word/
│
├── src/                          # Mã nguồn Python
│   ├── __init__.py
│   ├── crossref_checker.py       # Tra cứu CrossRef API
│   ├── reference_parser.py       # Phân tích & format tài liệu tham khảo
│   ├── numbering.py              # Đánh số tự động
│   ├── word_integration.py       # Tích hợp .docx (python-docx)
│   └── cli.py                    # Giao diện dòng lệnh
│
├── scripts/                      # Script tiện ích
│   ├── check_document.py         # Kiểm tra tài liệu
│   └── auto_number_refs.py       # Đánh số tự động
│
├── word_addin/                   # VBA Add-in cho Word
│   └── ReferenceManager.bas
│
├── tests/                        # Unit tests
│   └── test_crossref.py
│
├── example/                      # File mẫu (trống, chờ bổ sung)
├── requirements.txt
├── setup.py
├── LICENSE
└── README.md
```

---

## API Cross-domain

Công cụ sử dụng **Crossref REST API** miễn phí:

- **Endpoint**: `https://api.crossref.org/works`
- **Rate limit**: ~50 request/giây (mặc định chờ 0.5s giữa các request)
- **Không cần API key**
- Dữ liệu trả về: DOI, title, authors, journal, year, volume, issue, pages

Tài liệu: https://api.crossref.org/swagger-ui/index.html

---

## Workflow đề xuất

```mermaid
flowchart TD
    A[Viết báo cáo trong Word] --> B[Chạy check document]
    B --> C{Có lỗi không?}
    C -->|Có| D[Sửa citation / thiếu DOI]
    D --> B
    C -->|Không| E[Chạy auto-number]
    E --> F[Kiểm tra danh mục]
    F --> G[Chạy validate Crossref]
    G --> H[Báo cáo cuối cùng]
```

---

## Phát triển

Chạy unit test:

```bash
python -m pytest tests/ -v
# hoặc
python tests/test_crossref.py
```

Mở rộng:

- Thêm format citation mới → sửa `reference_parser.py`
- Thêm nguồn dữ liệu khác ngoài Crossref (PubMed, Google Scholar) → thêm checker mới
- Cải thiện VBA add-in → sửa `word_addin/ReferenceManager.bas`

---

## License

MIT License — xem file [LICENSE](LICENSE).

---

## Tác giả

Dự án được phát triển cho mục đích hỗ trợ viết tổng quan y văn và báo cáo khoa học.

---

*Hỗ trợ: arXiv, bioRxiv, Google Scholar (coming soon)*
