# Chạy nhà máy trên Kaggle (miễn phí) khi GitHub Actions hết phút

GitHub Free cho kho riêng tư ~2.000 phút/tháng; hết phút thì mọi lượt lồng tiếng bị chặn tới kỳ sau.
Kaggle cho notebook CPU miễn phí (phiên tối đa 12 giờ), làm được từ Safari trên iPhone.

## Cài một lần
1. Vào kaggle.com, đăng ký, xác minh số điện thoại (cần để bật Internet trong notebook).
2. GitHub (Safari) → Settings → Developer settings → Fine-grained tokens → Generate:
   chỉ chọn kho `cinevandor-factory`, quyền **Contents: Read and write**. Chép token.
3. Kaggle → Create → New Notebook. Mục Settings: **Internet ON**, Accelerator: None.
4. Add-ons → Secrets: thêm `GH_TOKEN` (token ở bước 2), `GEMINI_API_KEY`, `GROQ_API_KEY`,
   `OPENROUTER_API_KEY`, `HF_TOKEN` (cùng giá trị như trong GitHub Secrets). Bật cả 5 cho notebook.
5. Dán vào ô code duy nhất:

```python
import requests
from kaggle_secrets import UserSecretsClient
tok = UserSecretsClient().get_secret("GH_TOKEN")
src = requests.get("https://api.github.com/repos/tranngocduy17102006-dot/cinevandor-factory/contents/kaggle/run_factory.py?ref=main",
                   headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github.raw"}).text
exec(compile(src, "run_factory.py", "exec"))
```

## Mỗi lần chạy
Bấm **Save Version → Save & Run All**, đóng Safari được. Notebook lồng mọi `jobs/<tập>` chưa có
`out/<tập>/report.json` (bỏ qua tập `"hold": true`) rồi lưu kết quả về kho với `[skip ci]`.
Muốn chạy 1 tập: thêm dòng `import os; os.environ["JOB"]="jobs/sq1"` lên đầu ô code.
