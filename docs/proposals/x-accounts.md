# Đề xuất 20 tài khoản X cho Grok theo dõi

> Mục đích: **thông tin cụ thể, có thể kiểm chứng** — không phải lời khuyên mua bán.
> Mình cố ý **không** chọn KOL "gọi kèo": họ thường được trả tiền quảng bá,
> hoặc bán ra đúng lúc người theo dõi mua vào.
>
> ⚠️ **Kiểm tra từng tài khoản trên X trước khi dùng** (đúng tên, có tích xác
> minh, còn hoạt động). Chỉ 2 tài khoản đã được xác nhận qua nguồn bên ngoài
> (đánh dấu ✅). Tài khoản giả mạo rất phổ biến trong crypto.

## 1. Ví lớn / on-chain — gần nhất với "copy lệnh thật của cá voi"

Các tài khoản này đăng **giao dịch thật trên blockchain** (ví quỹ, cá voi
chuyển hoặc mua lớn). Đây là cách rẻ nhất để "theo người lớn" mà không cần
tự theo dõi ví (phương án D2).

| Handle | Là gì |
|---|---|
| `whale_alert` ✅ | Bot tự động báo giao dịch rất lớn trên các blockchain chính |
| `lookonchain` ✅ | Theo dõi dòng tiền của cá voi, quỹ, ví nổi tiếng |
| `spotonchain` | Phân tích on-chain, cảnh báo ví lớn mua/bán |

## 2. Tin nhanh

| Handle | Là gì | Lưu ý |
|---|---|---|
| `WuBlockchain` | Tin crypto, đặc biệt châu Á | |
| `tier10k` | Tin tài chính/crypto rất nhanh | |
| `WatcherGuru` | Tiêu đề tin cực nhanh | **Hay giật tít** — prompt đã dặn Grok bỏ qua tin không cụ thể |
| `CoinDesk` | Báo crypto lớn | |
| `TheBlock__` | Báo crypto lớn | |

## 3. Dòng tiền tổ chức / ETF

| Handle | Là gì |
|---|---|
| `FarsideUK` | Số liệu dòng tiền vào/ra ETF bitcoin & ether hằng ngày |
| `EricBalchunas` | Chuyên gia ETF (Bloomberg) |
| `JSeyff` | Chuyên gia ETF (Bloomberg) |
| `saylor` | Strategy (MicroStrategy) — thông báo các đợt mua BTC lớn |

## 4. Sàn & dự án chính thức (niêm yết, sự cố, nâng cấp)

| Handle | Là gì |
|---|---|
| `binance` | Thông báo niêm yết/huỷ niêm yết, sự cố |
| `coinbase` | Như trên |
| `cz_binance` | Nhà sáng lập Binance — vẫn ảnh hưởng thị trường |
| `solana` | Tài khoản chính thức Solana |
| `VitalikButerin` | Nhà sáng lập Ethereum |

## 5. Dữ liệu thị trường

| Handle | Là gì |
|---|---|
| `glassnode` | Dữ liệu on-chain |
| `cryptoquant_com` | Dữ liệu sàn & on-chain |
| `santimentfeed` | Dữ liệu tâm lý mạng xã hội & on-chain |

## Đã loại

- **Arkham**: nguồn nói `@arkham`, nguồn khác nói `@ArkhamIntel` — chưa chắc tài khoản nào chính thức.
- **Elon Musk**: ảnh hưởng mạnh tới DOGE và meme coin, nhưng rất nhiễu với BTC/ETH/SOL. Có thể thêm khi thử meme coin.

## Cách dùng

Trong `.env` (dòng đã có sẵn, bỏ dấu `#`):

```
GROK_X_HANDLES=whale_alert,lookonchain,spotonchain,WuBlockchain,tier10k,WatcherGuru,CoinDesk,TheBlock__,FarsideUK,EricBalchunas,JSeyff,saylor,binance,coinbase,cz_binance,solana,VitalikButerin,glassnode,cryptoquant_com,santimentfeed
```

Muốn rẻ hơn: giữ nhóm 1 + 3 (7 tài khoản) — ít bài hơn, ít tiền đọc hơn, tín hiệu cụ thể hơn.
