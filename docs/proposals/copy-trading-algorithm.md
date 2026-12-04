# Thuật toán tối ưu copy trading (không cần đọc tin tức)

> Trạng thái: **thiết kế, chưa code**. Quyết định ngày 2026-12-04: copy trading
> là đủ, không cần đọc tin tức / bài đăng trên X, Facebook để ra quyết định.
> Lead trader đã đọc tin và ra lệnh thay mình. Việc cần tối ưu là: chọn đúng
> nhóm trader, chia vốn đúng tỉ lệ, và cắt đúng lúc.
>
> Nguồn chính: **Binance Copy Trading (D3)** — lead trader có lịch sử công
> khai trong app Binance. Cùng thuật toán này cũng áp dụng được cho ví
> on-chain (D2) nếu có dữ liệu lệnh thật, nhưng D3 làm trước vì không cần
> code nguồn dữ liệu mới, chỉ cần nhập CSV lịch sử lệnh.

## 0. Bài toán

Cho vốn test £100 (đổi sang USDT một lần theo `USD_PER_GBP`), chọn và theo
dõi một nhóm lead trader sao cho lợi nhuận ròng sau mọi chi phí là cao nhất,
trong giới hạn drawdown toàn danh mục tối đa 20%.

```
Lợi nhuận ròng = lợi nhuận trader
               - phí chia lợi nhuận cho lead trader
               - phí sàn
               - trượt giá do copy chậm
```

Không tối đa hoá ROI gộp. Một trader lãi 100% nhưng drawdown 50% thì không
được chọn. Lãi quá khứ không bảo đảm lãi tương lai.

## 1. Dữ liệu đầu vào

Với mỗi lead trader, thu thập tối thiểu:

| Trường | Dùng để làm gì |
|---|---|
| Lịch sử lệnh chi tiết (ngày, coin, hướng, giá vào/ra, khối lượng, đòn bẩy) | Tính Sharpe, Calmar, martingale, tương quan |
| ROI 30 / 60 / 90 ngày, PnL | Chấm điểm, ưu tiên gần đây |
| Max drawdown 90 ngày | Lọc cứng và chấm điểm rủi ro |
| Win rate, số lệnh, thời gian giữ lệnh trung bình | Độ ổn định, tần suất |
| Đòn bẩy trung bình và lớn nhất | Lọc trader quá hung hăng |
| Phí chia lợi nhuận (%) | Trừ vào lợi nhuận ròng |
| Số người copy, AUM | Cảnh báo quá đông (trượt giá) |

Nguồn: trang lead trader trên Binance, xuất CSV lịch sử lệnh trong app.
Nếu không lấy được lệnh chi tiết của một trader thì trader đó không được
chấm điểm, chỉ được theo dõi trong danh sách chờ.

## 2. Bước 1 — Lọc cứng

Loại trước, chấm điểm sau. Trader nào trượt một điều kiện thì loại ngay:

- Lịch sử ít nhất 90 ngày, ít nhất 50 lệnh.
- Max drawdown 90 ngày dưới 20%.
- Không dùng martingale: sau một lệnh thua, khối lượng lệnh sau không tăng
  gấp đôi trở lên một cách có hệ thống. Kiểm tra bằng tương quan giữa
  thua lỗ lệnh trước và khối lượng lệnh sau.
- Đòn bẩy trung bình dưới 5x, không all-in một coin trong một lệnh.
- Phí chia lợi nhuận dưới 20%.
- Có lịch sử lệnh chi tiết để kiểm chứng, không chỉ có con số ROI tổng.

## 3. Bước 2 — Chấm điểm

Dùng dữ liệu 90 ngày, nhưng lệnh 30 ngày gần nhất nặng gấp đôi lệnh cũ
(trọng số giảm dần theo thời gian, half-life khoảng 30 ngày), vì trader
giỏi 6 tháng trước chưa chắc còn giỏi bây giờ.

```
Score = 0.35 x Sharpe + 0.25 x Calmar + 0.20 x Độ ổn định - 0.20 x Drawdown
```

- `Sharpe = lợi nhuận trung bình / độ biến động` — lãi trên mỗi đơn vị rủi ro.
- `Calmar = lợi nhuận năm / max drawdown`.
- `Độ ổn định = số tháng lãi / tổng số tháng` — lãi 3/3 tháng nhỏ đều tốt
  hơn lãi 1 tháng lớn rồi thua 2 tháng.
- `Drawdown` là max drawdown 90 ngày, đã chuẩn hoá.

Mọi chỉ số chuẩn hoá về 0-1 (min-max trên nhóm trader đã qua lọc cứng)
trước khi cộng, để không một chỉ số nào lấn át các chỉ số còn lại.

## 4. Bước 3 — Chia vốn

Không chia đều, không all-in trader top 1. Phân bổ theo điểm trên rủi ro:

```
w_i = (Score_i / Volatility_i) / tổng_j (Score_j / Volatility_j)
```

Rồi giới hạn:

- Mỗi trader tối thiểu 5%, tối đa 25% vốn.
- Tổng 5-8 trader.
- Ví dụ vốn £100, chọn 5 trader: trader điểm cao, biến động thấp có thể
  nhận £25, trader điểm thấp hơn chỉ nhận £10-15.

Phiên bản chặt hơn, dùng khi đã có đủ dữ liệu tương quan giữa các trader:

```
Tối đa hoá: tổng(w_i x lợi nhuận kỳ vọng_i) - lambda x rủi ro danh mục
Ràng buộc: tổng w_i = 1, 0.05 <= w_i <= 0.25
```

Trong đó rủi ro danh mục tính từ ma trận hiệp phương sai lợi nhuận các
trader. Hai trader cùng trade BTC theo cùng một hướng thì tính như một
trader, không chia đôi được rủi ro.

Cỡ lệnh dùng Kelly phân đoạn: tính Kelly đầy đủ rồi chỉ dùng 1/4 Kelly,
vì Kelly đầy đủ quá hung hăng với vốn nhỏ và ước tính lợi nhuận kỳ vọng
luôn có sai số.

## 5. Bước 4 — Luật copy và cắt lỗ

### Khi copy

- Copy theo tỉ lệ vốn đã chia, không copy theo số tiền cố định của lead
  trader.
- Bỏ qua lệnh copy khi trễ quá lâu hoặc trượt giá vượt ngưỡng cho phép,
  vì copy chậm là mất lợi thế của lead trader. Ngưỡng trượt giá cụ thể
  đặt sau khi đo thực tế 1 tuần paper.
- Không copy lệnh của trader ngoài danh sách đã chọn, kể cả khi trader
  đó đang lãi lớn trong ngày.

### Khi cắt một trader

Cắt ngay khi một trong các điều kiện xảy ra:

- Drawdown từ lúc bắt đầu copy vượt 10-15%.
- Lợi nhuận 30 ngày gần nhất dưới -10%.
- Điểm Score rớt khỏi top 8 trong nhóm đang theo dõi.
- Phát hiện đổi chiến lược: đòn bẩy trung bình tăng đột ngột, hoặc bắt
  đầu trade coin ngoài danh sách đã thống nhất.

### Khi cắt toàn bộ danh mục

- Danh mục lỗ 20% từ đỉnh: dừng copy 1 tuần, đánh giá lại rồi mới quyết
  có copy tiếp hay không.
- Kill switch chung của repo vẫn áp dụng: `touch data/STOP` dừng mọi
  giao dịch ngay lập tức.

## 6. Bước 5 — Vòng lặp tối ưu hàng tuần

```
mỗi tuần:
    chấm điểm lại mọi trader đang copy + danh sách chờ
    trader rớt hạng -> đưa vào danh sách thay thế
mỗi tháng:
    chia vốn lại theo Score mới
    thay trader bị cắt bằng trader tốt nhất trong danh sách chờ
```

Các tham số cần tối ưu, không đoán mò:

| Tham số | Các giá trị thử |
|---|---|
| Cửa sổ nhìn lại | 30, 60, 90 ngày |
| Trọng số Score | Sharpe nặng hơn hay Calmar nặng hơn |
| Số trader | 5, 7, 8 |
| Tần suất chia vốn lại | 1 tuần, 2 tuần, 1 tháng |
| Ngưỡng cắt 1 trader | drawdown 10% hay 15% |

Tối ưu bằng **backtest walk-forward**, không tối ưu trên toàn bộ lịch sử
một lần vì sẽ overfit:

1. Train 90 ngày, test 30 ngày tiếp theo.
2. Lăn cửa sổ về phía trước, lặp lại.
3. Chỉ giữ bộ tham số nào thắng ở cả train lẫn test, và thắng cả DCA
   lẫn mua-giữ BTC sau khi trừ mọi phí.

Mục tiêu tối ưu là Sharpe ròng sau phí, với ràng buộc max drawdown
dưới 20%. Không chọn bộ tham số chỉ lãi cao trong 1 giai đoạn.

## 7. Đo lường công bằng

Agent `copy_binance` phải đo bằng cùng một bảng với các agent còn lại:

- Cùng vốn £25 cho mỗi agent so sánh, cùng phí sàn 0.1% mỗi lệnh.
- Dashboard thêm cột: nguồn thông tin (ở đây là lệnh lead trader),
  số lần được hỏi / số lệnh đã copy, chi phí API và phí chia lợi nhuận,
  lợi nhuận ròng.
- Chạy ít nhất 4 tuần paper trước khi dùng tiền thật. Với vốn nhỏ và
  vài chục lệnh, chênh lệch nhỏ giữa các agent có thể chỉ là may mắn.
  Chỉ tin khi một agent thắng rõ ràng cả DCA lẫn mua-giữ sau mọi chi phí.

## 8. Thứ tự làm trong repo

1. Nhập lịch sử lệnh Binance Copy Trading bằng CSV thành agent
   `copy_binance` trong dashboard, để so sánh cùng bảng với Claude,
   Grok và DCA. Không cần đọc tin tức cho agent này.
2. Code module `libs/copytrade/` gồm 3 phần: `scoring.py` (lọc cứng +
   chấm điểm), `allocation.py` (chia vốn theo Score / biến động, giới
   hạn 5-25%), `exit.py` (luật cắt 1 trader và cắt toàn danh mục).
3. Backtest walk-forward 3-6 tháng trên dữ liệu cũ trước, rồi mới paper
   trading 4 tuần với £100 ảo.
4. Chỉ sau khi paper thắng DCA và mua-giữ sau phí mới xét tiền thật,
   bắt đầu với 1 nhóm nhỏ, vẫn giữ kill switch và giới hạn 25%/trader.

## 9. Rủi ro cần nói thẳng

- Lead trader có thể đổi chiến lược bất cứ lúc nào; điểm Score cao
  trong quá khứ không bảo đảm tương lai.
- Quá nhiều người copy cùng một trader sẽ làm giá trượt, lợi nhuận
  thực tế thấp hơn lợi nhuận trader công bố.
- Phí chia lợi nhuận và phí sàn ăn vào vốn nhỏ rất nhanh; với £100,
  một tháng phí có thể tương đương vài phần trăm vốn.
- Copy trading không tạo ra lợi nhuận chắc chắn. Phần cắt lỗ và giới
  hạn 25%/trader quan trọng không kém phần chọn trader.

## Liên quan

- Đề xuất D (copy-trade): `docs/proposals/next-steps-draft.md`, mục D.
  Tài liệu này là thiết kế chi tiết cho phương án **D3 — Binance Copy
  Trading**, thay cho việc đọc tin tức (phương án A và C).
- Luật rủi ro chung của repo: `docs/risk-rules.md`.
- Kiến trúc chung: `docs/architecture.md`.
