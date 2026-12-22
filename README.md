# Trending Radar

Web xem repo trending trên GitHub theo ngày, tuần, tháng, tự phân nhóm theo chủ đề AI & agent.
Xem tại: https://sangley97.github.io/trending-radar/

## Dữ liệu lấy từ đâu
GitHub không có API cho trang Trending, và các repo cào trending phổ biến (ví dụ `bonfy/github-trending`)
cũng đọc HTML của trang này. Vì vậy crawler dùng hai nguồn:

| Dữ liệu | Nguồn |
|---|---|
| Danh sách repo, thứ hạng, số sao tăng trong kỳ | Trang [GitHub Trending](https://github.com/trending) (ngày, tuần, tháng) |
| Tổng sao, fork, ngôn ngữ, topic, license, ngày cập nhật, avatar | API chính thức `api.github.com/repos/{owner}/{repo}` |

Nếu API lỗi với repo nào, crawler giữ số liệu đọc từ trang Trending cho repo đó.
Trang Trending hiện chỉ hiện khoảng 15–25 repo mỗi kỳ, nên số repo mỗi ngày sẽ khác nhau.

## Các nhóm
Repo phải có dấu hiệu liên quan AI thì mới vào các nhóm AI. Nhóm được chọn theo thứ tự ưu tiên dưới đây.
Tên và mô tả repo được xét trước, topic chỉ dùng khi tên và mô tả không khớp nhóm nào.

| Nhóm | Gồm |
|---|---|
| Bảo mật & pentest | Kiểm thử xâm nhập, săn lỗi, phân tích lỗ hổng bằng AI |
| Thiết kế & media | Giao diện, design system, ảnh, video, phim làm bằng AI hoặc agent |
| Điều phối nhiều agent | Chạy song song, chia việc, quản lý cả đội agent |
| Bộ nhớ & ngữ cảnh | Bộ nhớ lâu dài, context window, RAG, đồ thị tri thức |
| Skill & plugin | Skill, plugin, subagent, prompt cài thêm cho agent |
| Công cụ & MCP | MCP server, trình duyệt cho agent, cào web, CLI cho agent |
| Agent lập trình | Agent viết code, review code, công cụ điều khiển Claude Code, Codex, Cursor |
| Framework xây agent | Thư viện, SDK để tự lập trình agent |
| Model & hạ tầng AI | Model, tinh chỉnh, huấn luyện, hạ tầng chạy AI |
| AI & agent khác | Dự án AI không thuộc các nhóm trên |
| Ngoài AI | Repo trending không liên quan AI |

Muốn sửa nhóm: sửa `GROUPS` và `AI_CONTEXT` trong `crawler.py`. Lần chạy sau sẽ tự phân nhóm lại toàn bộ dữ liệu cũ.

## Giao diện
Phong cách lấy từ DESIGN.md của Linear trong repo trending
[VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) (MIT): chỉ dùng màu, chữ và khoảng cách,
không dùng tên hay logo. Mã ở `site/index.html`.

## Đưa lên GitHub (làm một lần)
1. Đẩy code lên nhánh `main`.
2. Để dự án ở chế độ public, vào **Settings → Pages → Source**, chọn **GitHub Actions**.
3. Vào tab **Actions → crawl → Run workflow**.

Sau đó workflow tự chạy mỗi ngày khoảng 06:17 giờ Việt Nam (GitHub có thể trễ).
Workflow commit dữ liệu mỗi ngày, nên trước khi đẩy code mới hãy chạy `git pull --rebase origin main`.

## Chạy trên máy
    pip install -r requirements.txt
    python crawler.py
    mkdir -p _site && cp -r site/. _site/ && cp -r data _site/data
    python -m http.server -d _site 8000

Đặt biến `GITHUB_TOKEN` để không bị giới hạn 60 lần gọi API mỗi giờ.

## Kiểm thử
    python -m unittest discover tests

## Lưu ý
- Nếu GitHub đổi giao diện trang Trending, workflow sẽ báo lỗi và giữ nguyên dữ liệu cũ.
- Phân nhóm dựa trên từ khoá nên có thể sai với một số repo.
- GitHub có thể tự tắt lịch chạy ở repo công khai lâu không hoạt động.
