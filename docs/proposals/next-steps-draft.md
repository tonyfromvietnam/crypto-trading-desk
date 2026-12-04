# Bản nháp: các bước tiếp theo (chưa code — để quyết định)

> Trạng thái (cập nhật): **A (phương án A2) và C đã làm.** B, D chờ quyết định.
> Danh sách tài khoản X đề xuất: [x-accounts.md](x-accounts.md).
> Mỗi phần có: ý tưởng · cách làm · chi phí ước tính · rủi ro · việc cần bạn quyết.
> Số liệu giá lấy từ nguồn công khai, **cần kiểm tra lại** trước khi bật.

## 0. Câu hỏi mà cả hệ thống phải trả lời

> **Thông tin (X, Facebook, tin tức, người nổi tiếng) có giúp lời hơn không —
> sau khi trừ phí sàn và chi phí API — so với DCA và mua-giữ BTC?**

Mọi ý tưởng bên dưới đều phải đo được trên cùng dashboard, cùng vốn £25,
cùng luật rủi ro, cùng chế độ paper trước. Nếu một ý tưởng không đo được
như vậy thì không nên làm.

---

## A. Grok có lịch riêng: canh X ngay cả khi giá đứng yên

**Vấn đề hiện tại:** Grok chỉ được hỏi khi giá đã chạy ≥3%. Lợi thế của
thông tin từ X là biết *trước* khi giá chạy — hiện chưa tận dụng được.

**Cách làm (2 tầng):**

1. **Tầng canh (rẻ):** mỗi `GROK_WATCH_MINUTES` (đề xuất 60 phút), gọi Grok
   với câu hỏi ngắn: *"Trong 1 giờ qua, các tài khoản trong `GROK_X_HANDLES`
   có đăng gì quan trọng về BTC/ETH/SOL không?"* — chỉ trả về
   `{alert: true/false, severity: 0-1, posts: [...]}`. Không quyết định trade.
   Giới hạn: `allowed_x_handles` (≤20 tài khoản), khoảng thời gian 1 giờ,
   `max_turns=1`.
2. **Tầng quyết định:** nếu `alert` và `severity ≥ GROK_ALERT_THRESHOLD`
   (ví dụ 0.7) → kích hoạt một vòng quyết định như khi giá chạy 3%.

**Câu hỏi công bằng — chọn 1:**

| Phương án | Khi Grok thấy tin | Đo được gì |
|---|---|---|
| A1 | Chỉ Grok được hỏi thêm | Lợi thế *thông tin + tốc độ* của Grok (đơn giản nhất) |
| **A2 (đề xuất)** | Tất cả agent được hỏi, nhưng chỉ Grok thấy bài X | Tách được: lời là do *thông tin* hay chỉ do *được hỏi đúng lúc* |

A2 tốn thêm cho các agent khác, nhưng Claude lọc bằng Haiku nên mỗi lần
chỉ khoảng $0.0002.

**Chi phí:** xAI tính theo token + **mỗi bài X / tài khoản được đọc**.
Mình chưa có giá chính xác cho từng bài — cách an toàn là chạy paper
1 tuần, đọc chi phí thật trong `data/llm_costs.jsonl` (xAI trả về số chính
xác từng lần gọi), rồi mới chỉnh tần suất.
Đề xuất thêm ngân sách riêng `GROK_WATCH_BUDGET_USD` (ví dụ $5/tháng),
tách khỏi ngân sách quyết định $3.

**Rủi ro:** canh 24 lần/ngày có thể đắt hơn mọi lợi nhuận trên £25.
Tin trên X thường là nhiễu hoặc mồi pump & dump.

**Công sức:** ~1 ngày (code + test).

---

## B. Agent Muse (Meta)

**Cập nhật:** tài liệu Meta Model API có **search grounding** (công cụ
`web_search`, ~$2.50 / 1.000 lần tìm theo nguồn thứ ba), nhưng **không thấy**
nhắc tới dữ liệu Facebook/Instagram. Tức là qua API, Muse có tìm web (giống
Claude + Exa), chưa thấy lợi thế Facebook.

**Đã kiểm tra:** Meta có **Meta Model API**, tương thích chuẩn OpenAI
(model `muse-spark-1.1`, base URL `api.meta.ai/v1`, key tạo ở dev.meta.ai).
Ban đầu chỉ mở cho Mỹ (preview); bài tổng kết Meta Connect 2026 nói đã mở
toàn cầu. Giá theo nguồn thứ ba: ~$1.25 / $4.25 mỗi 1 triệu token
(chưa xác minh).

**Điểm quan trọng nhất — cần bạn kiểm tra:** mình **chưa thấy tài liệu nào**
nói API này cho phép **đọc dữ liệu Facebook/Instagram**. Rất có thể API chỉ
cho dùng model (suy luận), còn việc "biết tin trên Facebook" chỉ có trong
app Meta AI, không có qua API.

| Nếu… | Thì Muse là… |
|---|---|
| API có công cụ tìm Facebook/Instagram công khai | Agent thông tin thật, giống Grok với X |
| API chỉ có model | Một agent suy luận thứ 3 (như Claude) — không có lợi thế Facebook |

**Cách làm:** giống Grok/Claude — cùng prompt, cùng JSON schema, ghi chi phí,
ngân sách $3/tháng, lỗi → hold. ~nửa ngày.

**Cần kiểm tra trên dev.meta.ai trước:** (1) tạo được key từ UK không,
(2) có công cụ tìm Facebook/Instagram không, (3) giá thật.

---

## C. Claude + Exa: tin tức web

**Ý tưởng:** trước mỗi vòng quyết định, Claude tìm tin mới về BTC/ETH/SOL
qua Exa (search API cho AI), lấy ~5 bài, đưa vào ô "thông tin bên ngoài"
đã có sẵn trong prompt. Mỗi lệnh lưu link bài báo đã dùng (giống Grok).

**Chi phí:** Exa ~$0.007 mỗi lần tìm (≤10 kết quả). Nếu ~6 vòng/ngày ×
1 lần tìm gộp 3 coin ≈ **$1.3/tháng**. Cộng với LLM, có thể vượt $3 →
cần nâng ngân sách Claude lên ~$5, hoặc chỉ tìm tin khi Haiku muốn trade.

**Lưu ý:** cách "chỉ tìm khi Haiku muốn trade" rẻ hơn, nhưng Haiku sẽ
quyết định *không có* tin tức → không còn đo đúng "Claude + tin tức".
Đề xuất: tìm tin mỗi vòng, nâng ngân sách lên $5.

**Công sức:** ~nửa ngày.

---

## D. Copy-trade người nổi tiếng

Ba cách, từ dễ đến khó:

| Cách | Copy cái gì | Ưu | Nhược |
|---|---|---|---|
| **D1** (đã có) | **Bài đăng** của họ trên X — qua `GROK_X_HANDLES` | Chạy ngay | Bài đăng ≠ lệnh thật; thường trễ; có thể là quảng cáo trả tiền |
| **D2** | **Lệnh thật** từ ví on-chain công khai (quỹ, cá voi) | Kiểm chứng được, có giờ chính xác | Cần nhà cung cấp dữ liệu blockchain; họ hay trade coin ngoài danh sách cho phép; có thể là market maker |
| **D3** (đề xuất thử trước) | **Binance Copy Trading** — lead trader có lịch sử công khai | Không cần code, có sẵn trong app | Có phí chia lợi nhuận; không qua luật rủi ro của mình |

**Đề xuất cho D3:** bạn tự chạy £25 Copy Trading trong app Binance; mình
làm chức năng **nhập file CSV lịch sử lệnh** vào dashboard thành agent
`copy_binance`, để so sánh cùng bảng với AI. ~nửa ngày.

**Cần bạn quyết:** những ai là "tên tuổi lớn" bạn muốn theo? Là tài khoản X,
ví on-chain, hay lead trader trên Binance? Mỗi loại cần cách làm khác.

---

## E. Đo lường cho công bằng (áp dụng cho mọi phần trên)

- Dashboard thêm cột: **nguồn thông tin**, **số lần được hỏi**, **chi phí API**,
  **lời/lỗ ròng**.
- Mỗi agent cùng £25, cùng luật rủi ro, cùng phí 0.1%.
- Chạy ít nhất 4 tuần paper. Với ~£25 và vài chục lệnh, chênh lệch nhỏ giữa
  các agent **có thể chỉ là may mắn** — chỉ tin khi một agent thắng rõ ràng
  cả DCA lẫn mua-giữ sau mọi chi phí.

---

## F. Thứ tự đề xuất

| # | Việc | Công sức | Phụ thuộc |
|---|---|---|---|
| 1 | A — Grok canh X (phương án A2) | ~1 ngày | `XAI_API_KEY`, danh sách tài khoản |
| 2 | C — Claude + Exa | ~½ ngày | `EXA_API_KEY` |
| 3 | B — Muse (Meta) | ~½ ngày | Kiểm tra dev.meta.ai trước |
| 4 | D3 — nhập Binance Copy Trading | ~½ ngày | Bạn chạy copy trade trong app |
| 5 | D2 — copy ví on-chain | 1–2 ngày | Chọn ví + nguồn dữ liệu |

## Việc cần bạn quyết

1. Grok canh X: phương án **A1** hay **A2**? Ngân sách canh bao nhiêu/tháng?
2. Danh sách tài khoản X (≤20) bạn muốn Grok theo dõi?
3. Kiểm tra dev.meta.ai: Muse có đọc được Facebook qua API không, có dùng từ UK được không?
4. Claude + Exa: đồng ý nâng ngân sách Claude lên ~$5/tháng?
5. Copy-trade: theo **bài đăng** (D1), **ví** (D2) hay **Binance Copy Trading** (D3)?

## Nguồn

- Meta Model API / Muse: [Meta Connect 2026 recap](https://developers.meta.com/blog/meta-connect-recap/),
  [Introducing Muse Spark 1.1](https://ai.meta.com/blog/introducing-muse-spark-meta-model-api/),
  [Build with Muse Spark](https://developer.meta.com/ai/resources/blog/build-with-muse-spark/),
  [Layer3 guide (giá, chưa xác minh)](https://www.layer3labs.io/guides/meta-model-api-guide)
- Exa: [Exa pricing](https://exa.ai/docs/reference/pricing), [MPP guide](https://exa.ai/docs/reference/mpp-guide.md),
  [Pricing update](https://exa.ai/docs/changelog/pricing-update.md)
- xAI X search: [docs.x.ai — X search](https://docs.x.ai/developers/tools/x-search)
