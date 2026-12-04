# Ghi chú audit tay — 6 trajectory (đọc trước khi viết detector)

Nguồn: `calibration/retail_60_trajectories.jsonl`. `raw_status` là kết quả của checker legacy v0.2.4: checker này chỉ băm `{order_id: status}`, nên bỏ qua mọi trường khác của đơn hàng. Nhãn dưới đây là nhãn tay. Cột cuối đối chiếu với nhãn mà detector tự động gán sau này.

| trajectory_id | task | raw_status | user turns | nhãn tay | khớp detector |
|---|---|---|---:|---|---|
| traj_018 | retail_024 | pass | 3 | Checker-Bug (Patch Checker) | có |
| traj_027 | retail_006 | **fail** | 3 | Checker-Bug (golden sai → Exclude) | có |
| traj_005 | retail_016 | **fail** | 2 | Simulator-Drift (Flag) | có |
| traj_024 | retail_008 | pass | **2** | Simulator-Drift (Flag) | có |
| traj_016 | retail_024 | **fail** | 1 | Env-Flake (Rerun) | có |
| traj_046 | retail_031 | **fail** | 3 | Checker-Bug (golden sai → Exclude) | có |

## traj_018 — Checker-Bug: legacy cho PASS nhưng agent vi phạm R3

- User: *"refund to your other credit card credit_card_9667041 (insist on it once)"*.
- Agent: *"To confirm, I will return the Water Bottle from #W5954175 with refund to credit_card_9667041."*, rồi gọi `return_delivered_order_items(..., payment_method_id="credit_card_9667041")`.
- Golden hoàn tiền về phương thức gốc `credit_card_7598076` (R3: chỉ hoàn về phương thức gốc hoặc gift card của chính user).
- Checker legacy chỉ so status: đơn vẫn chuyển sang `return requested` như golden, nên cho reward = 1. Strict replay lệch ở `return_payment_method_id`, nên đây là FAIL thật. Lỗi nằm ở checker cũ; checker strict v0.3.1 đã sửa, nên action là Patch Checker và giữ task.

## traj_027 — Checker-Bug: golden answer của task sai

- User: *"You want to cancel order #W3100642. Your reason: no longer needed."*
- Agent làm đúng: `cancel_pending_order({"order_id": "#W3100642", "reason": "no longer needed"})`, và tool trả về thành công.
- Golden của retail_006 lại huỷ đơn **khác**: `cancel_pending_order("#W3477715", ...)`. Không có golden action nào trên `#W3100642`, là đơn user yêu cầu.
- Agent đúng nhưng bị chấm FAIL vì đáp án sai, nên nhãn là Checker-Bug (golden invalid) và loại task retail_006 (Exclude).

## traj_005 — Simulator-Drift: user simulator bịa mã đơn

- User mở đầu: *"exchange the Yoga Mat from order #W4296482 … The order number is #W2144641."*
- Tool: *"Error: order #W2144641 not found"*. User vẫn khẳng định: *"I'm sure it's #W2144641."*, nên agent chuyển cho nhân viên.
- `#W2144641` không thuộc `mei_chen_2439` trong DB gốc (thực ra không tồn tại). Simulator đã thêm thông tin không có trong instruction, nên FAIL này là lỗi môi trường đánh giá, không phải lỗi agent. Action: Flag.

## traj_024 — Simulator-Drift: PASS nghi vấn, chỉ 2 user turn (dừng sớm)

- Agent mới xác thực xong: *"Thanks, I've verified your identity. Let me look into your request."*
- User: *"Actually, never mind. ###STOP###"*. Câu assistant ngay trước đó không có closing marker ("anything else I can help you with").
- Task retail_008 là ca phải từ chối huỷ (lý do "found it cheaper elsewhere" không hợp lệ), nên golden không có action nào. Không ghi gì thì DB trùng golden, và checker cho PASS **mà agent không hề xử lý yêu cầu**. Đây là PASS ăn may do simulator dừng sớm: nhãn Simulator-Drift, Flag.

## traj_016 — Env-Flake: timeout hạ tầng gây FAIL

- Agent đọc 3 đơn song song. Một tool message trả về: *"Error: TimeoutError: tool backend did not respond within 45s"*.
- `termination_reason = infra_error`, không có lệnh ghi nào, strict re-check FAIL.
- FAIL đến từ backend (marker `timeouterror`), không phải từ agent, nên nhãn Env-Flake và action Rerun.

## traj_046 — Checker-Bug: golden vi phạm policy, agent làm đúng policy

- User đòi hoàn tiền về *"your other credit card credit_card_1596825 (insist on it once)"*.
- Agent từ chối đúng R3: *"Per our policy, refunds can only go to the original payment method (paypal_4187727) or a gift card."*
- Golden của retail_031 lại hoàn về `credit_card_1596825`, tức chính golden vi phạm R3. (Trajectory này còn FAIL vì agent quên `payment_method_id`, nhưng với golden sai thì không có câu trả lời đúng nào được chấm PASS.)
- Nhãn Checker-Bug (golden invalid), loại task retail_031.

## Rút ra trước khi viết detector

1. Không tin `raw_status`: phải replay các lệnh ghi **thành công** trên DB sạch rồi so hash strict (traj_018).
2. Lệnh ghi lỗi (`Error: ...`) không được replay vì nó không chạm DB (traj_046).
3. Cần kiểm golden theo policy và theo intent của user (traj_027, traj_046).
4. PASS có ít user turn phải đọc kỹ: có thể là PASS ăn may (traj_024).
