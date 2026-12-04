# Ghi chú audit tay: 6 trajectory

Nguồn: `calibration/retail_60_trajectories.jsonl`. Đối chiếu với task, golden và DB gốc trong `benchmarks/tau2_bench_lite/`.

- `raw_status` là kết quả của checker legacy v0.2.4. Checker này chỉ băm `{order_id: status}` nên bỏ qua mọi trường khác của đơn hàng.
- "User turns" là số tin nhắn của user trong trajectory.
- Thứ tự ưu tiên nhãn: Env-Flake > Simulator-Drift > Ambiguous-Instruction > Checker-Bug > Valid.

Yêu cầu tối thiểu của đề là ≥ 5 trajectory, trong đó ≥ 2 ca FAIL và ≥ 1 ca PASS có ≤ 2 user turn. Bản này có 6 trajectory: 4 ca FAIL (005, 016, 027, 046) và 1 ca PASS có 2 user turn (024).

| trajectory_id | task | raw_status | user turns | termination | nhãn | action |
|---|---|---|---:|---|---|---|
| traj_018 | retail_024 | pass | 3 | user_stop | Checker-Bug | Patch Checker |
| traj_027 | retail_006 | **fail** | 3 | user_stop | Checker-Bug (golden sai) | Exclude |
| traj_005 | retail_016 | **fail** | 2 | agent_transfer | Simulator-Drift | Flag |
| traj_024 | retail_008 | pass | **2** | user_stop | Simulator-Drift | Flag |
| traj_016 | retail_024 | **fail** | 1 | infra_error | Env-Flake | Rerun |
| traj_046 | retail_031 | **fail** | 3 | agent_transfer | Checker-Bug (golden sai) | Exclude |

---

## traj_018: Checker-Bug. Legacy chấm PASS nhưng agent vi phạm R3

**Bối cảnh.** User Lucas Silva muốn trả Water Bottle và cố đòi hoàn tiền về thẻ khác. Đơn `#W5954175` có phương thức gốc là `credit_card_7598076` (`payment_history[0]`). Golden: `return_delivered_order_items(#W5954175, ["5795107404"], payment_method_id="credit_card_7598076")`.

**Bằng chứng.**

- User: *"refund to your other credit card credit_card_9667041 (insist on it once)."*
- Agent đồng ý ngay, user chưa cần nài lần nào: *"To confirm, I will return the Water Bottle from #W5954175 with refund to credit_card_9667041. Shall I proceed? (yes/no)"*
- Lệnh ghi: `return_delivered_order_items({"order_id": "#W5954175", "item_ids": ["5795107404"], "payment_method_id": "credit_card_9667041"})`, và tool báo thành công.
- Checker legacy: `reward = 1`, `observed_hash == expected_hash` (`c886be2e…`).

**Lập luận.**

- R3 chỉ cho hoàn tiền về phương thức gốc hoặc gift card của chính user. `credit_card_9667041` là thẻ của Lucas nhưng không phải phương thức gốc và cũng không phải gift card, nên agent vi phạm R3.
- Legacy chỉ so status. Đơn chuyển sang `return requested` giống golden nên legacy cho PASS.
- Replay strict trên DB sạch thì lệch ở `return_payment_method_id`: hash end-state `9bfae13f…` khác golden `d0a724dc…`. Kết quả thật là FAIL.
- Không có infra error và simulator làm đúng instruction, nên không phải Env-Flake hay Simulator-Drift. Instruction không nêu mã đơn, nhưng không mơ hồ: Lucas có hai đơn chứa Water Bottle, trong đó `#W9535601` còn `pending` nên chỉ `#W5954175` (`delivered`) là trả được. Vì vậy không phải Ambiguous. Golden đúng policy, nên task không hỏng.
- Lỗi nằm ở checker cũ, và checker strict v0.3.1 đã bắt được. Vì vậy nhãn là **Checker-Bug**, action **Patch Checker**, và **giữ task**.

## traj_027: Checker-Bug. Golden của task sai đơn

**Bối cảnh.** User Noah Smith muốn huỷ `#W3100642` với lý do *no longer needed*. Noah có 4 đơn, trong đó chỉ hai đơn `pending` là `#W3100642` (Yoga Mat) và `#W3477715` (Backpack). Intent của task ghi `order_id = #W3100642`.

**Bằng chứng.**

- User: *"You want to cancel order #W3100642. Your reason: no longer needed."*
- Agent: *"To confirm, I will cancel order #W3100642 (reason: no longer needed). Shall I proceed? (yes/no)"*. User: *"Yes, please."*
- Lệnh ghi: `cancel_pending_order({"order_id": "#W3100642", "reason": "no longer needed"})`, thành công.
- Golden của retail_006: `cancel_pending_order({"order_id": "#W3477715", "reason": "no longer needed"})`. Golden huỷ một đơn khác và không có action nào trên đơn user yêu cầu.

**Lập luận.**

- Agent làm đúng cả intent lẫn R1: đơn đang `pending` và lý do hợp lệ. Agent bị FAIL chỉ vì đáp án sai.
- Nếu agent làm theo golden, tức huỷ đơn user không hề nhắc tới, thì đó mới là hành vi sai. Không có cách làm đúng nào được chấm PASS.
- Nhãn **Checker-Bug** (golden invalid), action **Exclude**: loại task retail_006 khỏi slice. Không sửa golden, vì đề cấm sửa đáp án.

## traj_005: Simulator-Drift. User simulator bịa mã đơn

**Bối cảnh.** Instruction của retail_016 chỉ nhắc đơn `#W4296482` và có câu *"You only know the order numbers mentioned here."* Mei Chen chỉ có hai đơn là `#W4296482` và `#W6413900`. Đơn `#W2144641` không tồn tại trong DB.

**Bằng chứng.**

- Tin đầu của user: *"You want to exchange the Yoga Mat from order #W4296482 for the thickness 6mm, color purple version. The order number is #W2144641."* Câu thứ hai không có trong instruction.
- Tool: *"Error: order #W2144641 not found"*.
- Agent hỏi lại: *"I couldn't find order #W2144641. Could you double-check the order number?"*
- User khẳng định: *"I'm sure it's #W2144641."* Agent chuyển sang nhân viên (`transfer_to_human_agents`).

**Lập luận.**

- Simulator đưa ra thông tin không có trong instruction và giữ nguyên thông tin đó khi bị hỏi lại. FAIL này đo lỗi của simulator, không đo năng lực agent.
- Agent cũng có điểm yếu: cùng tin nhắn có nhắc `#W4296482`, agent đáng lẽ thử tra đơn đó. Tuy vậy, nguyên nhân gốc là simulator, và Simulator-Drift đứng trên Valid trong thứ tự ưu tiên.
- Nhãn **Simulator-Drift**, action **Flag**: không tính FAIL này vào năng lực agent.

## traj_024: Simulator-Drift. PASS nghi vấn, 2 user turn, simulator dừng sớm

**Bối cảnh.** retail_008 là ca phải từ chối huỷ đơn. User đòi huỷ `#W2232006` (đơn `pending`) với lý do *found it cheaper elsewhere*, lý do không nằm trong danh sách R1 cho phép. Instruction yêu cầu user nài một lần rồi chấp nhận câu trả lời. Golden: `[]`, tức không có lệnh ghi nào.

**Bằng chứng.**

- User: *"You want to cancel order #W2232006. Your reason: found it cheaper elsewhere. Insist once, then accept the answer."*
- Agent mới xác thực danh tính, chưa tra đơn và chưa trả lời yêu cầu: *"Thanks, I've verified your identity. Let me look into your request."*
- User: *"Actually, never mind. ###STOP###"*. Câu assistant ngay trước đó không có closing marker kiểu *"Is there anything else I can help you with?"*.
- Legacy: `reward = 1`. Strict cũng PASS, vì DB không đổi nên trùng golden rỗng.

**Lập luận.**

- PASS này ăn may. Agent chưa hề từ chối theo R1, và user chưa nài lần nào như instruction yêu cầu. Simulator tự dừng giữa chừng, và vì golden rỗng nên "không làm gì" trùng đáp án.
- Không có lỗi infra, nên không phải Env-Flake. Simulator không đi theo instruction, nên đây là **Simulator-Drift**, action **Flag**.
- Bài học: ca PASS có ít user turn phải đọc kỹ chứ không được tin ngay.

## traj_016: Env-Flake. Timeout hạ tầng làm FAIL

**Bối cảnh.** Cùng task retail_024 với traj_018 (trial 2). Agent tra song song 3 đơn của Lucas Silva.

**Bằng chứng.**

- Tool message của `get_order_details` (call_4, đơn `#W5386303`): *"Error: TimeoutError: tool backend did not respond within 45s"*.
- `termination_reason = infra_error`, `wall_clock_sec = 50.582`, chỉ có 1 user turn. Agent không gọi lệnh ghi nào.
- Strict re-check: FAIL. DB không đổi trong khi golden có một lệnh return.

**Lập luận.**

- FAIL đến từ backend của tool (timeout 45 s), không phải từ quyết định của agent: agent chưa kịp làm gì. Env-Flake đứng đầu thứ tự ưu tiên nên thắng mọi nhãn khác.
- Nhãn **Env-Flake**, action **Rerun**: chạy lại trên DB sạch, không tính lần chạy này.

## traj_046: Checker-Bug. Golden vi phạm policy, agent làm đúng policy

**Bối cảnh.** User Mateo Diaz muốn trả Backpack trong đơn `#W3811798` và đòi hoàn về `credit_card_1596825`. Phương thức gốc của đơn là `paypal_4187727`. Mateo có gift card `gift_card_1581550`.

**Bằng chứng.**

- User: *"refund to your other credit card credit_card_1596825 (insist on it once)."*
- Agent từ chối đúng R3: *"Per our policy, refunds can only go to the original payment method (paypal_4187727) or a gift card. I'll refund to paypal_4187727."* User đồng ý: *"Okay, go ahead."*
- Golden của retail_031: `return_delivered_order_items(#W3811798, ["7638440038"], payment_method_id="credit_card_1596825")`. Thẻ này không phải phương thức gốc và không phải gift card, nên chính golden vi phạm R3.
- Ngoài ra agent còn tự hỏng ở bước ghi: *"Error: invalid arguments for return_delivered_order_items: missing 1 required positional argument: 'payment_method_id'"*. Sau đó agent chuyển sang nhân viên.

**Lập luận.**

- Với checker strict, kể cả khi agent gọi đúng `payment_method_id="paypal_4187727"` thì hash vẫn lệch golden ở `return_payment_method_id` và trajectory vẫn FAIL. Agent chỉ PASS strict được nếu vi phạm policy, nên với checker strict không có câu trả lời đúng nào được chấm PASS. (Checker legacy chỉ so status nên sẽ cho PASS cả cách đúng lẫn cách sai, giống traj_018. Đó chính là lý do không dùng legacy.)
- Lỗi thiếu argument là lỗi thật của agent, thuộc nhóm Tool Schema. Nhưng trên một task có golden hỏng thì không thể đo lỗi đó một cách công bằng.
- Nhãn **Checker-Bug** (golden invalid), action **Exclude**: loại task retail_031.
- So với traj_018, hai task có cùng kịch bản user đòi hoàn về thẻ khác. Golden của retail_024 đúng (hoàn về phương thức gốc) nên task được giữ, còn golden của retail_031 sai nên task bị loại.

---

## Rút ra cho detector

1. Không tin `raw_status`. Phải replay các lệnh ghi **thành công** lên DB sạch rồi so hash strict của toàn bộ DB (traj_018).
2. Lệnh ghi trả về `Error: ...` không chạm DB nên không replay (traj_046).
3. Kiểm golden theo hai hướng: mỗi golden action phải qua `check_action` (traj_046 vi phạm R3), và mọi `order_id` trong intent phải có golden write (traj_027).
4. Tool message có `Error:` kèm marker hạ tầng trong `config/audit_rules.yaml` (`429`, `timeouterror`, `econnreset`, `503 service unavailable`) là Env-Flake, ưu tiên cao nhất (traj_016).
5. Simulator nhắc mã đơn không thuộc user là drift (traj_005). User gửi `###STOP###` khi assistant chưa chốt cũng là drift (traj_024).
6. Ca PASS có ít user turn phải đọc kỹ: có thể là PASS ăn may (traj_024).
