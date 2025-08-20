# VFS Global Otomasyon Scripti

Bu script VFS Global visa başvuru sitesine otomatik giriş yapmak için geliştirilmiştir.

## Kurulum

1. **Gereken paketleri yükleyin:**
```bash
pip install -r requirements.txt
```

2. **Chrome WebDriver'ı indirin:**
   - [ChromeDriver](https://chromedriver.chromium.org/) sitesinden Chrome versiyonunuza uygun driver'ı indirin
   - Driver'ı PATH'e ekleyin veya script ile aynı klasöre koyun

## Kullanım

### 1. Script'i Düzenleyin

`vfs_automation.py` dosyasında şu değerleri kendi bilgilerinizle değiştirin:

```python
EMAIL = "sizin-email@example.com"
PASSWORD = "sizin-sifreniz"
```

### 2. SMS API Konfigürasyonu (Opsiyonel)

SMS kodunu otomatik almak için SMS API kullanıyorsanız:

```python
SMS_API_CONFIG = {
    'url': 'https://api.sms-saglayici.com/messages',
    'api_key': 'api-anahtariniz',
    'phone_number': '+90XXXXXXXXXX'
}
```

SMS API kullanmıyorsanız `SMS_API_CONFIG = None` yapın, kod manuel girilecektir.

### 3. Script'i Çalıştırın

```bash
python vfs_automation.py
```

## Özellikler

- ✅ Otomatik email/şifre girişi
- ✅ 2FA kod desteği (SMS API veya manuel)
- ✅ Anti-bot koruma bypass
- ✅ Hata yönetimi ve retry logic
- ✅ Detaylı logging
- ✅ Başarılı giriş kontrolü

## Güvenlik Notları

⚠️ **Önemli Uyarılar:**

1. **Yasal Kullanım:** Bu script sadece kendi hesabınız için kullanılmalıdır
2. **Rate Limiting:** Çok sık kullanmayın, IP'niz engellenebilir
3. **Güvenlik:** Email/şifre bilgilerinizi güvenli tutun
4. **ToS:** VFS Global kullanım şartlarını ihlal etmemeye dikkat edin

## Sorun Giderme

### Chrome Driver Hatası
```
WebDriver executable needs to be in PATH
```
**Çözüm:** ChromeDriver'ı PATH'e ekleyin veya `webdriver-manager` kullanın:

```python
from webdriver_manager.chrome import ChromeDriverManager

self.driver = webdriver.Chrome(ChromeDriverManager().install(), options=chrome_options)
```

### Element Bulunamadı Hatası
**Çözüm:** VFS Global sitesi güncellenmiş olabilir. Element selector'ları kontrol edin.

### 403 Forbidden Hatası
**Çözüm:** Anti-bot koruması tetiklenmiş olabilir. VPN kullanın veya farklı bir IP'den deneyin.

## Destek

Sorunlarınız için GitHub Issues kullanın.

## Lisans

Bu proje eğitim amaçlıdır. Kullanım sorumluluğu kullanıcıya aittir.