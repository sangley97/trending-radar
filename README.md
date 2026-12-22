# Trending Radar

Web xem repo trending trên GitHub theo ngày, tuần, tháng, có phân nhóm repo agent.

## Đưa lên GitHub (làm một lần)
1. Tạo repo mới, rồi trong thư mục này: `git init -b main && git add . && git commit -m init`, thêm remote và `git push -u origin main`.
2. Vào **Settings → Pages → Source**, chọn **GitHub Actions**.
3. Vào tab **Actions → crawl → Run workflow**.

Sau đó workflow tự chạy mỗi ngày khoảng 06:17 (GitHub có thể trễ).

## Chạy trên máy
    pip install -r requirements.txt
    python crawler.py
    mkdir -p _site && cp -r site/. _site/ && cp -r data _site/data
    python -m http.server -d _site 8000

## Kiểm thử
    python -m unittest discover tests

## Lưu ý
- GitHub không có API chính thức cho trang Trending, nên crawler đọc HTML. Nếu giao diện đổi, workflow sẽ báo lỗi và giữ nguyên dữ liệu cũ.
- Phân nhóm dựa trên từ khoá, có thể sai. Sửa danh sách `GROUPS` trong `crawler.py`.
- Trang Pages là công khai.
- GitHub có thể tự tắt lịch chạy ở repo công khai lâu không hoạt động.
