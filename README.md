# Hướng Dẫn Sử Dụng Server Giải Captcha (Gemini + Capsieure)

Dự án này là một API Server dùng để giải mã Captcha hình ảnh thông qua **Gemini AI**, đồng thời có hệ thống dự phòng (fallback) tự động chuyển sang giải bằng **Capsieure** nếu Gemini không đọc được hoặc gặp lỗi.

## 1. Cài đặt môi trường
1. Cài đặt **Python 3.8+** trở lên.
2. Mở terminal/CMD tại thư mục `d:\Capcha` và cài đặt các thư viện cần thiết:
   ```bash
   pip install -r requirements.txt
   ```

## 2. Cấu hình API Key
Server hỗ trợ cơ chế xoay vòng tự động (rotation) nhiều key Gemini để tránh bị chặn (Rate Limit).
- **Cấu hình Gemini:** Tạo hoặc mở file `api_keys.txt` trong thư mục gốc. Mỗi dòng điền 1 mã API Key của Gemini. Server sẽ tự động luân phiên sử dụng các key này.
- **Cấu hình Capsieure & Port:** Mở file `.env` (nếu chưa có thì copy từ `.env.example`) và cấu hình:
  ```env
  GEMINI_API_KEY=key_cua_ban_neu_khong_dung_file_txt
  CAPSIEURE_API_KEY=key_capsieure_cua_ban
  PORT=8000
  HOST=0.0.0.0
  ```

## 3. Khởi động Server
Để bật server, chạy lệnh:
```bash
python main.py
```
> **Lưu ý:** Server đã được cấu hình chạy đa luồng (`workers=4`) và tối ưu hóa Event Loop trên Windows để bạn có thể gọi từ GPM nhiều luồng song song mà không bị nghẽn/rớt kết nối.

## 4. Cách gọi API (Sử dụng cho tool GPM/HTTP Request)

- **Đường dẫn (URL):** `http://127.0.0.1:8000/solve`
- **Method:** `POST`
- **Body Format:** `JSON`

**Ví dụ Payload (Body):**
```json
{
  "image_url": "https://example.com/captcha.png",
  "owner": "Profile_01" 
}
```

### Các trường dữ liệu (Parameters):
- `image_url` **(Bắt buộc)**: Có thể truyền link ảnh trực tiếp (`http://...`) hoặc chuỗi dữ liệu ảnh **Base64**.
- `owner` *(Tùy chọn)*: ID của luồng hoặc profile GPM hiện tại (VD: `Profile_01`). Khuyên dùng để theo dõi: Nếu 1 profile giải sai 3 lần trong 60 giây, server sẽ tự động bỏ qua Gemini và ưu tiên gửi thẳng cho Capsieure để tiết kiệm thời gian.
- `prompt` *(Tùy chọn)*: Câu lệnh gửi cho AI. Mặc định server đã thiết lập sẵn câu lệnh đọc mã Captcha 5 ký tự.
- `model` *(Tùy chọn)*: Mặc định là `gemini-2.5-flash`.

### Kết quả trả về (Response):
Khi giải thành công, server sẽ trả về JSON như sau:
```json
{
  "status": "success",
  "code": "AB39D",
  "provider": "gemini" 
}
```
*(Trường `provider` giúp bạn biết captcha vừa được giải bởi `gemini` hay `capsieure`)*.

Nếu lỗi không thể giải được:
```json
{
  "status": "error",
  "code": ""
}
```

## 5. Test nhanh
Bạn có thể chạy file `test_server.py` bằng lệnh `python test_server.py` để kiểm tra thử server đã nhận diện thành công hay chưa mà không cần thông qua GPM.
