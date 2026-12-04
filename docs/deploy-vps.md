# Triển khai lên VPS — từng bước

> Mất khoảng 30–45 phút lần đầu. Không cần biết nhiều về Linux: chép từng lệnh và chạy.
> Hệ thống chạy ở chế độ **paper** (tiền giả) cho tới khi bạn tự đổi trong `.env`.

Đã chạy thử bằng Docker: cả hệ thống dùng **~135 MB RAM**, image ~1,1 GB.

## 1. Thuê VPS

| Mục | Chọn |
|---|---|
| Hệ điều hành | **Ubuntu 24.04 LTS** |
| Cấu hình | 1 vCPU, **1–2 GB RAM**, ≥ 20 GB ổ đĩa (gói nhỏ nhất là đủ) |
| Vị trí | **London hoặc châu Âu. Đừng chọn Mỹ** — Binance.com chặn kết nối từ Mỹ, khi đó ingest sẽ âm thầm dùng giá mẫu |
| Đăng nhập | Chọn **SSH key** (không dùng mật khẩu) |
| Nhà cung cấp | Ví dụ Hetzner, DigitalOcean — giá gói nhỏ khoảng vài USD/tháng, xem bảng giá hiện tại |

Tạo SSH key trên máy của bạn (nếu chưa có), rồi dán **khoá công khai** vào trang tạo VPS:

```bash
ssh-keygen -t ed25519
```

```bash
cat ~/.ssh/id_ed25519.pub
```

Khi VPS chạy, nhà cung cấp cho bạn **địa chỉ IP**. Bên dưới gọi là `IP_VPS`.

## 2. Bảo mật cơ bản (một lần)

Đăng nhập:

```bash
ssh root@IP_VPS
```

Tạo người dùng riêng, không chạy mọi thứ bằng root:

```bash
adduser desk
```

```bash
usermod -aG sudo desk
```

```bash
rsync --archive --chown=desk:desk ~/.ssh /home/desk
```

Tường lửa — chỉ mở SSH:

```bash
ufw allow OpenSSH && ufw enable
```

Tự cài bản vá bảo mật:

```bash
apt update && apt install -y unattended-upgrades && dpkg-reconfigure -plow unattended-upgrades
```

Thoát, rồi từ giờ đăng nhập bằng `desk`:

```bash
ssh desk@IP_VPS
```

## 3. Cài Docker

Theo hướng dẫn chính thức của Docker (https://docs.docker.com/engine/install/ubuntu/), cách nhanh:

```bash
curl -fsSL https://get.docker.com -o get-docker.sh && sudo sh get-docker.sh
```

```bash
sudo usermod -aG docker desk
```

Đăng xuất rồi đăng nhập lại, kiểm tra:

```bash
docker compose version
```

> Lưu ý: thành viên nhóm `docker` có quyền tương đương root. Chỉ dùng tài khoản `desk` cho việc này.

## 4. Lấy code từ GitHub

Repo là private, nên tạo một **deploy key chỉ-đọc** riêng cho VPS:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/desk_deploy -N ""
```

```bash
cat ~/.ssh/desk_deploy.pub
```

Trên GitHub: repo → **Settings → Deploy keys → Add deploy key** → dán vào, **không** tick "Allow write access".

```bash
printf 'Host github.com\n  IdentityFile ~/.ssh/desk_deploy\n' >> ~/.ssh/config
```

```bash
git clone git@github.com:tonyfromvietnam/crypto-trading-desk.git && cd crypto-trading-desk
```

Nếu chưa gộp vào `main`, chuyển sang branch mới:

```bash
git checkout claude/confident-gauss-dd46gv
```

## 5. Cấu hình `.env`

```bash
cp .env.example .env && chmod 600 .env && nano .env
```

Điền tối thiểu (để trống = agent đó đứng yên, không tốn tiền):

- `ANTHROPIC_API_KEY` — Claude
- `XAI_API_KEY` — Grok
- `EXA_API_KEY` — tin tức cho Claude
- `GROK_X_HANDLES` — danh sách tài khoản X (xem `docs/proposals/x-accounts.md`)
- `USD_PER_GBP` — tỷ giá hiện tại

**Giữ nguyên** `TRADING_MODE=paper`. Lưu: `Ctrl+O`, `Enter`, `Ctrl+X`.

## 6. Chạy

```bash
docker compose up -d --build
```

Kiểm tra 4 dịch vụ đều "Up":

```bash
docker compose ps
```

Xem log trực tiếp (thoát bằng `Ctrl+C`, hệ thống vẫn chạy):

```bash
docker compose logs -f
```

Dòng đầu của ingest phải là `wrote ... (binance)`. Nếu là `(sample)` thì VPS không kết nối được Binance — xem lại vị trí VPS.

## 7. Xem dashboard — an toàn qua đường hầm SSH

Dashboard **không** mở ra internet (chỉ nghe trên `127.0.0.1` của VPS). Để xem, chạy trên **máy của bạn**:

```bash
ssh -N -L 8501:localhost:8501 desk@IP_VPS
```

Rồi mở trình duyệt: http://localhost:8501 . Đóng terminal là đóng đường hầm.

> Docker có thể bỏ qua tường lửa `ufw` với các cổng được mở ra ngoài. Vì vậy cổng trong
> `docker-compose.yml` cố ý gắn với `127.0.0.1` — đừng đổi thành `8501:8501`.

## 8. Sao lưu hằng ngày

```bash
crontab -e
```

Thêm dòng này (3:15 sáng UTC mỗi ngày, giữ 14 bản gần nhất trong `backups/`):

```
15 3 * * * cd ~/crypto-trading-desk && ./scripts/backup.sh >> backups/backup.log 2>&1
```

Thỉnh thoảng tải bản sao về máy của bạn:

```bash
scp "desk@IP_VPS:crypto-trading-desk/backups/data-*.tar.gz" .
```

## Vận hành hằng ngày

| Việc | Lệnh (trong thư mục `crypto-trading-desk`) |
|---|---|
| **Dừng mọi giao dịch ngay** | `touch data/STOP` |
| Cho chạy lại (sau khi đã hiểu vì sao dừng) | `rm data/STOP` |
| Xem log | `docker compose logs -f --tail 50` |
| Cập nhật code mới | `git pull && docker compose up -d --build` |
| Đổi `.env` xong | `docker compose up -d` |
| Tắt hẳn | `docker compose down` (dữ liệu trong `data/` vẫn còn) |
| Ổ đĩa còn bao nhiêu | `df -h /` |
| Dọn image cũ | `docker image prune -f` |

## Trước khi dùng tiền thật (sau ≥ 2 tuần paper)

1. Chạy `TRADING_MODE=sandbox` với key **demo/testnet** ≥ 1 tuần.
2. Tạo key Binance thật: **chỉ quyền trade, không bao giờ quyền rút tiền**, và
   **giới hạn key theo IP** = `IP_VPS` (Binance cho phép trong phần quản lý API).
   Như vậy dù key bị lộ, cũng không dùng được từ máy khác.
3. Đặt `TRADING_MODE=live` **và** `PAPER_TRADING=false`, chỉ bật cho **một** agent trước.
