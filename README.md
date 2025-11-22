# AI Task & Note Manager (FastAPI + MongoDB)


> **Stack:** FastAPI • Uvicorn • MongoDB (motor) • Pydantic • python-jose (JWT) • passlib (bcrypt) • httpx (LLM) • dotenv

---

## 1) Amaç (Project Purpose)

Bu servis; kullanıcı kayıt & giriş (JWT), projeler ve bu projelere ait görevlerin (task) CRUD işlemlerini sağlar. Ayrıca LLM entegrasyonu ile:
- Son X güne ait görevleri özetler,
- Seçilen bir görevin açıklamasını profesyonel ve net bir dille iyileştirir,
- Bugün yapılması gereken görevler için saatlik çalışma planı üretir.

Frontend yoktur; tüm kullanım **Postman** üzerinden yapılır.

---

## 2) Kullanılan Teknolojiler

- **Python 3.11+**
- **FastAPI** – REST API
- **Uvicorn** – ASGI server
- **MongoDB** – Kalıcı veritabanı
- **motor** – Mongo için asenkron sürücü
- **Pydantic** – Şema & doğrulama
- **python-jose** – JWT üretim/doğrulama
- **passlib[bcrypt]** – Parola hash
- **httpx** – LLM HTTP istemcisi
- **python-dotenv** – .env yönetimi
- **Postman** – Test ve otomasyon

---

## 3) Proje Yapısı (Directory Layout)

```
app/
  main.py
  core/
    config.py          # env okuma
    database.py        # Mongo bağlantısı ve indexler
    security.py        # JWT ve password hash; get_current_user dependency
  models/
    user_models.py
    project_models.py
    task_models.py
  db/
    user_repository.py
    project_repository.py
    task_repository.py
  routes/
    auth_routes.py
    project_routes.py
    task_routes.py
    ai_routes.py
  services/
    llm_service.py     # LLM entegrasyonu
.env.example
requirements.txt
```

> Not: `core/database.py` ilk başlamada gerekli indexleri otomatik oluşturur:
> - `users.email` (unique)
> - `projects.owner_id`
> - `tasks.owner_id + tasks.project_id`

---

## 4) Kurulum Adımları (Setup)

### 4.1. Önkoşullar
- Python 3.11+
- MongoDB (Local **veya** Atlas)

### 4.2. Sanal Ortam ve Bağımlılıklar
Windows PowerShell örneği:
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 4.3. MongoDB
Lokal için varsayılan URI:
```
mongodb://localhost:27017
```
Atlas kullanıyorsanız kendi bağlantı URI’nızı yazınız.

### 4.4. .env Dosyası
`.env.example` dosyasını kopyalayıp `.env` oluşturun ve alanları doldurun:


### 4.5. Çalıştırma
```bash
uvicorn app.main:app --reload
```
Varsayılan olarak servis `http://127.0.0.1:8000` adresinde açılır.
Swagger UI: `http://127.0.0.1:8000/docs`

---

## 5) Endpoint Özeti

### 5.1 Health & Debug
- `GET /health` → `{ "status": "ok", "db": "connected|disconnected", ... }`
- `GET /debug/users` → Yalnızca `DEBUG=true` iken tüm kullanıcıları listeler.

### 5.2 Auth (JWT)
- `POST /auth/register`
  - Body: `{ "email": "...", "password": "...", "full_name": "..." }`
- `POST /auth/login`
  - Body: `{ "email": "...", "password": "..." }`
  - Response: `{ "access_token": "...", "token_type": "bearer" }`
- `GET /auth/me` (Bearer Token)
  - Response: kullanıcı bilgileri

> **Not:** Korunan tüm uçlarda `Authorization: Bearer <access_token>` gerekir.

### 5.3 Projects (Auth zorunlu)
- `POST /projects` – `{ name, description }`
- `GET /projects` – Sadece mevcut kullanıcının projeleri
- `GET /projects/{project_id}` – Proje detay
- `PATCH /projects/{project_id}` – Kısmi güncelleme
- `PUT /projects/{project_id}` – Tam güncelleme
- `DELETE /projects/{project_id}` – Proje silme
  - **Cascade Delete:** Proje silindiğinde o projeye ait tüm task'ler otomatik olarak silinir.

### 5.4 Tasks (Auth zorunlu)
- `POST /projects/{project_id}/tasks`
  - Body: `{ title, short_description, long_description?, status?, due_date? }`
- `GET /projects/{project_id}/tasks`
- `GET /tasks/{task_id}`
- `PATCH /tasks/{task_id}`
- `PUT /tasks/{task_id}`
- `DELETE /tasks/{task_id}`

### 5.5 AI (Auth zorunlu)
- `GET /ai/summary/my-tasks?days={int}`
  - Son X gün içindeki taskleri toplayıp LLM ile **özet** döner.
  - Response:
    ```json
    {
      "task_count": 12,
      "summary_text": "...",
      "generated_at": "2025-11-20T12:34:56.000Z"
    }
    ```
- `POST /ai/improve-task/{task_id}`
  - Body: `{ "apply_changes": true|false }`
  - LLM'e: "Bu açıklamayı proje yöneticisine gösterecek şekilde profesyonel, net ve anlaşılır bir hale getir. Türkçe yaz."
  - Response:
    ```json
    {
      "original": "...",
      "improved": "...",
      "applied": true
    }
    ```
- `GET /ai/daily-plan`
  - **Bugün** due_date'i bugün/öncesi olan taskleri alır ve LLM'den 09:00–23:00 arası saatlik plan üretir.
  - Örnek (serbest şema):
    ```json
    {
      "date": "2025-11-20",
      "time_blocks": [
        {"time": "09:00", "task": "Rapor hazırlığı"},
        {"time": "10:00", "task": "Performans optimizasyonu"}
      ]
    }
    ```

---

## 6) Postman Kullanımı

### 6.1 Environment Import
1. Postman'ı açın ve sol üstteki **Environments** sekmesine tıklayın
2. **Import** butonuna tıklayın
3. `postman_environment.json` dosyasını seçin ve import edin
4. Environment'ı aktif hale getirin (sağ üstteki dropdown'dan seçin)

**Environment Değişkenleri:**
- `base_url` → `http://127.0.0.1:8000` (varsayılan)
- `access_token` → Login sonrası otomatik doldurulacak

### 6.2 Collection Import
1. Postman'da **Collections** sekmesine tıklayın
2. **Import** butonuna tıklayın
3. `postman_collection.json` dosyasını seçin ve import edin

### 6.3 Collection Kullanım Sırası
1) **Auth**
   - `POST /auth/register` → Yeni kullanıcı oluştur
   - `POST /auth/login` → Giriş yap (Tests sekmesindeki script `access_token`'ı environment'a yazar)
   - `GET /auth/me` → Mevcut kullanıcı bilgilerini getir

2) **Projects**
   - `POST /projects` → Proje oluştur
   - `GET /projects` → Projeleri listele
   - `GET /projects/{project_id}` → Proje detayı
   - `PATCH /projects/{project_id}` → Proje güncelle (kısmi)
   - `PUT /projects/{project_id}` → Proje güncelle (tam)
   - `DELETE /projects/{project_id}` → Proje sil (cascade delete ile task'ler de silinir)

3) **Tasks**
   - `POST /projects/{project_id}/tasks` → Task oluştur
   - `GET /projects/{project_id}/tasks` → Projeye ait task'leri listele
   - `GET /tasks/{task_id}` → Task detayı
   - `PATCH /tasks/{task_id}` → Task güncelle (kısmi)
   - `PUT /tasks/{task_id}` → Task güncelle (tam)
   - `DELETE /tasks/{task_id}` → Task sil

4) **AI**
   - `GET /ai/summary/my-tasks?days=7` → Son X günün task özeti
   - `POST /ai/improve-task/{task_id}` → Task açıklamasını iyileştir
   - `GET /ai/daily-plan` → Günlük çalışma planı

### 6.4 Login Request - Token Otomatik Kaydetme
Login request'inin **Tests** sekmesinde şu script bulunmalı:
```javascript
pm.test("Login 200 OK", () => pm.response.to.have.status(200));
const data = pm.response.json();
if (data && data.access_token) {
  pm.environment.set("access_token", data.access_token);
}
```

Bu script sayesinde login sonrası `access_token` otomatik olarak environment'a kaydedilir ve sonraki isteklerde `Authorization: Bearer {{access_token}}` header'ı otomatik eklenir.

---

## 7) Hata Yönetimi & Logging

- **JWT hataları:** 401/403, `{"detail":"Not authenticated"}` veya anlamlı mesajlar.
- **Doğrulama hataları:** 422, Pydantic şeması ile alan bazlı hata döner.
- **DB/LLM hataları:** 5xx + anlamlı `detail` mesajı.
- Her request için en az method, path, user_id (varsa) ve status code loglanabilir (uygulama büyüdükçe structlog/loguru tercih edilebilir).

---

## 8) Unit Testler

Proje pytest ile unit testler içerir. Testler kod kalitesini artırır ve hataları erken yakalar.

### 8.1 Test Çalıştırma
```bash
# Tüm testleri çalıştır
pytest

# Verbose mod (detaylı çıktı)
pytest -v

# Belirli bir test dosyasını çalıştır
pytest tests/test_security.py

# Belirli bir test fonksiyonunu çalıştır
pytest tests/test_security.py::TestPasswordHashing::test_password_hash_and_verify
```

### 8.2 Test Kapsamı
- **Security Tests** (`test_security.py`): JWT token oluşturma/doğrulama, password hashing
- **User Repository Tests** (`test_user_repository.py`): Kullanıcı CRUD işlemleri, credential doğrulama
- **LLM Service Tests** (`test_llm_service.py`): LLM servis mock testleri

### 8.3 Test Yapısı
```
tests/
  __init__.py
  conftest.py          # Shared fixtures (test_db)
  test_security.py     # Security modülü testleri
  test_user_repository.py  # User repository testleri
  test_llm_service.py      # LLM service testleri
```

**Not:** Testler ayrı bir test database kullanır (`task_manager_test`). Test sonunda otomatik temizlenir.

---

## 9) Geliştirme Notları / Roadmap

- [x] Basit rate-limiting (IP bazlı) - 
- [x] Unit testler (pytest; 3–5 örnek) -
- [x] Swagger açıklamalarının (summary/description) zenginleştirilmesi - 
- [ ] Dockerfile + docker-compose (API + Mongo)  
 

---

## 10) Hızlı Başlangıç (Kısa Özet)

```bash
# 1) Sanal ortam ve bağımlılıklar
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt

# 2) .env oluştur
copy .env.example .env   # Windows PowerShell: cp .env.example .env

# 3) Sunucuyu çalıştır
uvicorn app.main:app --reload

# 4) Postman'de:
#    - Environment: base_url=http://127.0.0.1:8000
#    - Auth → Register → Login → Me
#    - Projects / Tasks / AI akışları
```

---

## 11) Lisans

Bu proje eğitim amaçlıdır. Organizasyon politikalarınıza göre lisans ekleyiniz.
