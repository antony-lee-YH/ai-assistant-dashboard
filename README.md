# 環境名稱

`email_copilot_test`

# 環境功能

此環境主要用於 Cosmos 資料清整，並包含以下工作項目：
- **AIA Dashboard** 資料清整
- **Genio Dashboard** 資料清整
- **Email Copilot** 監控系列
- **Redis Vector Update** Redis 定期更新gcp上的向量
---

## 安裝

### 需求
請確保安裝以下工具或環境：
- **Python**：版本 == 3.9.13
- **pip**：Python 的套件管理工具

---

### 環境建立與安裝步驟

1. **建立 Conda 環境**：
   ```bash
   conda create -n email_copilot_test python=3.9.13 -y
   conda activate email_copilot_test
   ```

2. 安裝必要套件：
    ```bash
    pip install -r requirements.txt
    ```

3. 下載額外語言模型
    ```bash
    python -m spacy download en_core_web_sm
    ```

