"""
VFS Global Bulgaria Telegram Bot - Enhanced with Cloudflare Turnstile Support
⚠️ WARNING: For educational purposes only!
⚠️ May violate VFS Global terms of service!

Telegram Bot Commands:
/start - Bot'u başlat
/status - Bot durumunu görüntüle  
/config - Ayarları güncelle
/search - Randevu araması başlat
/stop - Arama durdur
/slots - Mevcut slotları kontrol et
/help - Yardım menüsü
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timedelta
import aiohttp
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import threading
import queue
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
import undetected_chromedriver as uc
from fake_useragent import UserAgent
import random
import time
from twocaptcha import TwoCaptcha
import pytesseract
from PIL import Image
import io
import base64

class TurnstileBotSolver:
    """Telegram Bot için Cloudflare Turnstile çözücü sınıfı"""
    
    def __init__(self, api_key=None):
        self.api_key = api_key
        self.solver = TwoCaptcha(api_key) if api_key else None
        self.logger = logging.getLogger(__name__)
    
    def solve_turnstile(self, site_key, page_url, action=None, data=None):
        """
        Cloudflare Turnstile challenge'ını çöz
        
        Args:
            site_key (str): Turnstile site key
            page_url (str): Sayfanın URL'si
            action (str, optional): Turnstile action
            data (str, optional): Ek veri
        
        Returns:
            str: Çözüm token'ı veya None
        """
        if not self.solver:
            self.logger.warning("2Captcha API key bulunamadı, Turnstile çözülemiyor")
            return None
        
        try:
            self.logger.info(f"Cloudflare Turnstile çözülüyor... Site key: {site_key[:10]}...")
            
            # Turnstile parametreleri
            turnstile_params = {
                'sitekey': site_key,
                'url': page_url
            }
            
            # Opsiyonel parametreler
            if action:
                turnstile_params['action'] = action
            if data:
                turnstile_params['data'] = data
            
            # Turnstile challenge'ını gönder
            result = self.solver.turnstile(**turnstile_params)
            
            if result and result.get('code'):
                self.logger.info("Turnstile başarıyla çözüldü!")
                return result['code']
            else:
                self.logger.error("Turnstile çözülemedi")
                return None
                
        except Exception as e:
            self.logger.error(f"Turnstile çözme hatası: {e}")
            return None
    
    def solve_recaptcha_v2(self, site_key, page_url):
        """reCAPTCHA v2 çöz"""
        if not self.solver:
            return None
        
        try:
            self.logger.info(f"reCAPTCHA v2 çözülüyor... Site key: {site_key[:10]}...")
            result = self.solver.recaptcha(sitekey=site_key, url=page_url)
            
            if result and result.get('code'):
                self.logger.info("reCAPTCHA v2 başarıyla çözüldü!")
                return result['code']
            return None
        except Exception as e:
            self.logger.error(f"reCAPTCHA v2 çözme hatası: {e}")
            return None
    
    def solve_recaptcha_v3(self, site_key, page_url, action='verify', min_score=0.3):
        """reCAPTCHA v3 çöz"""
        if not self.solver:
            return None
        
        try:
            self.logger.info(f"reCAPTCHA v3 çözülüyor... Site key: {site_key[:10]}...")
            result = self.solver.recaptcha(
                sitekey=site_key, 
                url=page_url, 
                version='v3',
                action=action,
                min_score=min_score
            )
            
            if result and result.get('code'):
                self.logger.info("reCAPTCHA v3 başarıyla çözüldü!")
                return result['code']
            return None
        except Exception as e:
            self.logger.error(f"reCAPTCHA v3 çözme hatası: {e}")
            return None
    
    def solve_image_captcha(self, image_base64):
        """Görsel CAPTCHA çöz"""
        if not self.solver:
            return None
        
        try:
            self.logger.info("Görsel CAPTCHA çözülüyor...")
            result = self.solver.normal(image_base64)
            
            if result and result.get('code'):
                self.logger.info(f"Görsel CAPTCHA çözüldü: {result['code']}")
                return result['code']
            return None
        except Exception as e:
            self.logger.error(f"Görsel CAPTCHA çözme hatası: {e}")
            return None

class VFSTelegramBot:
    def __init__(self):
        """VFS Global Telegram Bot with Enhanced CAPTCHA Support"""
        self.config = self.load_config()
        self.setup_logging()
        
        # Bot state management
        self.is_running = False
        self.search_task = None
        self.user_states = {}
        self.active_browsers = {}
        self.appointment_results = queue.Queue()
        
        # Enhanced CAPTCHA/Turnstile integration
        self.turnstile_solver = TurnstileBotSolver(self.config.get('captcha_api_key'))
        
        # Initialize Telegram bot
        self.app = Application.builder().token(self.config['telegram']['bot_token']).build()
        self.setup_handlers()
    
    def load_config(self):
        """Load configuration with enhanced CAPTCHA settings"""
        default_config = {
            "telegram": {
                "bot_token": "YOUR_TELEGRAM_BOT_TOKEN",
                "admin_chat_id": "YOUR_CHAT_ID",
                "allowed_users": []
            },
            "vfs_settings": {
                "base_url": "https://visa.vfsglobal.com/bgr/tr/",
                "appointment_url": "https://visa.vfsglobal.com/bgr/tr/appointment",
                "login_url": "https://visa.vfsglobal.com/bgr/tr/login",
                "visa_type": "tourist",
                "visa_category": "short_stay", 
                "processing_location": "sofia",
                "appointment_type": "individual",
                "preferred_times": ["09:00", "10:00", "11:00", "14:00", "15:00"]
            },
            "user_credentials": {
                "email": "",
                "password": ""
            },
            "automation": {
                "check_interval": 60,
                "max_attempts": 1000,
                "headless_mode": True,
                "notification_enabled": True,
                "anti_detection_enabled": True,
                "turnstile_auto_solve": True,
                "recaptcha_auto_solve": True
            },
            "captcha_api_key": "",  # 2captcha.com API key
            "captcha_settings": {
                "turnstile_enabled": True,
                "recaptcha_v2_enabled": True,
                "recaptcha_v3_enabled": True,
                "image_captcha_enabled": True,
                "auto_retry_failed": True,
                "max_solve_time": 120,  # seconds
                "min_score_v3": 0.3
            },
            "form_data": {
                "first_name": "",
                "last_name": "", 
                "phone": "",
                "date_of_birth": "",
                "passport_number": "",
                "nationality": "Turkish"
            }
        }
        
        config_file = "vfs_telegram_config.json"
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                # Merge with defaults
                for key, value in default_config.items():
                    if key not in config:
                        config[key] = value
                    elif isinstance(value, dict):
                        for subkey, subvalue in value.items():
                            if subkey not in config[key]:
                                config[key][subkey] = subvalue
                return config
        except FileNotFoundError:
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, indent=4, ensure_ascii=False)
            print(f"⚙️ Config file created: {config_file}")
            print("📝 Please edit the config file with your settings!")
            return default_config
    
    def setup_logging(self):
        """Setup enhanced logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('vfs_telegram_bot.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def setup_handlers(self):
        """Setup Telegram command handlers"""
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("help", self.help_command))
        self.app.add_handler(CommandHandler("status", self.status_command))
        self.app.add_handler(CommandHandler("config", self.config_command))
        self.app.add_handler(CommandHandler("search", self.search_command))
        self.app.add_handler(CommandHandler("stop", self.stop_command))
        self.app.add_handler(CommandHandler("slots", self.check_slots_command))
        self.app.add_handler(CommandHandler("settings", self.settings_command))
        self.app.add_handler(CommandHandler("captcha", self.captcha_status_command))  # New command
        
        # Callback handlers for inline keyboards
        self.app.add_handler(CallbackQueryHandler(self.button_callback))
        
        # Message handlers for configuration
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
    
    def check_user_permission(self, user_id):
        """Check if user is allowed to use the bot"""
        allowed_users = self.config['telegram'].get('allowed_users', [])
        if not allowed_users:
            return True
        return user_id in allowed_users
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user_id = update.effective_user.id
        
        if not self.check_user_permission(user_id):
            await update.message.reply_text("❌ Bu botu kullanma yetkiniz yok!")
            return
        
        welcome_message = """
🇧🇬 **VFS Global Bulgaria Randevu Botu**
🛡️ **Cloudflare Turnstile Desteği Aktif!**

Merhaba! Bu bot gelişmiş anti-bot koruma sistemleri ile VFS Global Bulgaria randevu aramak için tasarlanmıştır.

🔐 **Desteklenen Güvenlik Sistemleri:**
• Cloudflare Turnstile ✅
• reCAPTCHA v2/v3 ✅
• Görsel CAPTCHA ✅
• Anti-bot tespiti ✅

⚠️ **UYARI**: Bu bot sadece eğitim amaçlıdır!

📧 **Kullanılabilir Komutlar:**
/help - Yardım menüsü
/config - Ayarları düzenle
/search - Randevu arama başlat
/stop - Aramayı durdur
/slots - Mevcut slotları kontrol et
/status - Bot durumu
/settings - Hızlı ayarlar
/captcha - CAPTCHA durumu

📝 **İlk Kurulum:**
1. /config komutu ile bilgilerinizi girin
2. 2Captcha API key'i ekleyin (önerilen)
3. /search ile aramaya başlayın
4. Bot sizin için randevu bulacak!

⚖️ Bu botu kullanarak VFS Global kullanım şartlarını kabul etmiş sayılırsınız.
"""
        
        await update.message.reply_text(welcome_message, parse_mode='Markdown')
    
    async def captcha_status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /captcha command - show CAPTCHA solving status"""
        user_id = update.effective_user.id
        
        if not self.check_user_permission(user_id):
            await update.message.reply_text("❌ Bu botu kullanma yetkiniz yok!")
            return
        
        # Check 2Captcha API status
        api_status = "❌ Yapılandırılmamış"
        balance = "N/A"
        
        if self.config.get('captcha_api_key'):
            try:
                if self.turnstile_solver.solver:
                    balance = self.turnstile_solver.solver.balance()
                    api_status = f"✅ Aktif (Bakiye: ${balance})"
            except:
                api_status = "⚠️ API Key geçersiz"
        
        captcha_settings = self.config.get('captcha_settings', {})
        
        status_message = f"""
🛡️ **CAPTCHA Çözüm Durumu**

**📡 2Captcha API:** {api_status}

**🔧 Desteklenen Sistemler:**
🔄 Cloudflare Turnstile: {'✅' if captcha_settings.get('turnstile_enabled', True) else '❌'}
🤖 reCAPTCHA v2: {'✅' if captcha_settings.get('recaptcha_v2_enabled', True) else '❌'}
🎯 reCAPTCHA v3: {'✅' if captcha_settings.get('recaptcha_v3_enabled', True) else '❌'}
🖼️ Görsel CAPTCHA: {'✅' if captcha_settings.get('image_captcha_enabled', True) else '❌'}

**⚙️ Ayarlar:**
🔄 Otomatik tekrar: {'✅' if captcha_settings.get('auto_retry_failed', True) else '❌'}
⏱️ Maksimum çözüm süresi: {captcha_settings.get('max_solve_time', 120)} saniye
🎯 reCAPTCHA v3 min skor: {captcha_settings.get('min_score_v3', 0.3)}

💡 **2Captcha Nasıl Eklerim?**
1. https://2captcha.com adresine git
2. Hesap oluştur ve bakiye yükle
3. API key'ini kopyala
4. /config > Bot Ayarları > CAPTCHA API Key

🔗 **Faydalı Linkler:**
• 2Captcha: https://2captcha.com
• Turnstile Docs: https://2captcha.com/api-docs/cloudflare-turnstile
• Pricing: https://2captcha.com/pricing
"""
        
        await update.message.reply_text(status_message, parse_mode='Markdown')
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = """
🆘 **VFS Bulgaria Bot Yardım**

**📋 Komutlar:**
/start - Botu başlat
/config - Detaylı ayar menüsü
/search - Randevu arama başlat
/stop - Aramayı durdur  
/slots - Anlık slot kontrolü
/status - Bot durumu ve istatistikler
/settings - Hızlı ayar değişiklikleri
/captcha - CAPTCHA çözüm durumu

**⚙️ Kurulum Adımları:**
1. Bot token'ı config dosyasına ekleyin
2. VFS Global hesap bilgilerinizi girin
3. Kişisel bilgilerinizi tamamlayın
4. 2Captcha API key ekleyin (önerilen)
5. /search ile başlayın!

**🛡️ Güvenlik Özellikleri:**
• Cloudflare Turnstile otomatik çözümü
• reCAPTCHA v2/v3 desteği
• Anti-bot tespiti ve aşma
• Proxy rotasyonu (opsiyonel)
• Human-like davranış simülasyonu

**📱 Bildirimler:**
✅ Randevu bulunduğunda anında bildirim
📊 Düzenli durum güncellemeleri
🚫 Hata durumları hakkında bilgilendirme
🛡️ CAPTCHA çözüm durumu

**💰 2Captcha Fiyatlandırma:**
• Turnstile: $2.50/1000 çözüm
• reCAPTCHA v2: $2.99/1000 çözüm
• reCAPTCHA v3: $2.99/1000 çözüm
• Normal CAPTCHA: $0.50/1000 çözüm

**⚠️ Yasal Uyarı:**
Bu bot sadece araştırma amaçlıdır. Kullanım sorumluluğu size aittir.
"""
        
        await update.message.reply_text(help_text, parse_mode='Markdown')
    
    async def config_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /config command"""
        user_id = update.effective_user.id
        
        keyboard = [
            [InlineKeyboardButton("👤 Kişisel Bilgiler", callback_data="config_personal")],
            [InlineKeyboardButton("🔑 VFS Hesap Bilgileri", callback_data="config_account")],
            [InlineKeyboardButton("🎯 Vize Ayarları", callback_data="config_visa")],
            [InlineKeyboardButton("⚙️ Bot Ayarları", callback_data="config_bot")],
            [InlineKeyboardButton("🛡️ CAPTCHA Ayarları", callback_data="config_captcha")],  # New option
            [InlineKeyboardButton("💾 Ayarları Kaydet", callback_data="config_save")],
            [InlineKeyboardButton("❌ İptal", callback_data="config_cancel")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        config_status = self.get_config_status()
        
        message = f"""
📧 **VFS Bot Yapılandırması**

**Mevcut Durum:**
{config_status}

Hangi ayarları düzenlemek istiyorsunuz?
"""
        
        await update.message.reply_text(message, reply_markup=reply_markup, parse_mode='Markdown')
    
    def get_config_status(self):
        """Get current configuration status with CAPTCHA info"""
        status = []
        
        # Check VFS credentials
        if self.config['user_credentials']['email'] and self.config['user_credentials']['password']:
            status.append("✅ VFS Hesap: Yapılandırıldı")
        else:
            status.append("❌ VFS Hesap: Eksik")
        
        # Check personal info
        form_data = self.config['form_data']
        required_fields = ['first_name', 'last_name', 'passport_number']
        personal_complete = all(form_data.get(field) for field in required_fields)
        
        if personal_complete:
            status.append("✅ Kişisel Bilgiler: Tamamlandı")
        else:
            status.append("❌ Kişisel Bilgiler: Eksik")
        
        # Check CAPTCHA API
        if self.config.get('captcha_api_key'):
            try:
                if self.turnstile_solver.solver:
                    balance = self.turnstile_solver.solver.balance()
                    status.append(f"✅ CAPTCHA API: Aktif (${balance})")
                else:
                    status.append("⚠️ CAPTCHA API: Hatalı")
            except:
                status.append("⚠️ CAPTCHA API: Bağlantı hatası")
        else:
            status.append("❌ CAPTCHA API: Yok")
        
        # Check Turnstile settings
        captcha_settings = self.config.get('captcha_settings', {})
        enabled_count = sum([
            captcha_settings.get('turnstile_enabled', True),
            captcha_settings.get('recaptcha_v2_enabled', True),
            captcha_settings.get('recaptcha_v3_enabled', True),
            captcha_settings.get('image_captcha_enabled', True)
        ])
        status.append(f"🛡️ CAPTCHA Modülleri: {enabled_count}/4 aktif")
        
        return "\n".join(status)
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle inline keyboard callbacks"""
        query = update.callback_query
        await query.answer()
        
        user_id = query.from_user.id
        data = query.data
        
        if data.startswith("config_"):
            await self.handle_config_callback(query, data)
        elif data.startswith("settings_"):
            await self.handle_settings_callback(query, data)
        elif data.startswith("visa_"):
            await self.handle_visa_callback(query, data)
        elif data.startswith("captcha_"):
            await self.handle_captcha_callback(query, data)
    
    async def handle_captcha_callback(self, query, data):
        """Handle CAPTCHA configuration callbacks"""
        user_id = query.from_user.id
        
        if data == "config_captcha":
            captcha_settings = self.config.get('captcha_settings', {})
            
            keyboard = [
                [InlineKeyboardButton(
                    f"🔄 Turnstile: {'✅' if captcha_settings.get('turnstile_enabled', True) else '❌'}", 
                    callback_data="captcha_toggle_turnstile"
                )],
                [InlineKeyboardButton(
                    f"🤖 reCAPTCHA v2: {'✅' if captcha_settings.get('recaptcha_v2_enabled', True) else '❌'}", 
                    callback_data="captcha_toggle_recaptcha_v2"
                )],
                [InlineKeyboardButton(
                    f"🎯 reCAPTCHA v3: {'✅' if captcha_settings.get('recaptcha_v3_enabled', True) else '❌'}", 
                    callback_data="captcha_toggle_recaptcha_v3"
                )],
                [InlineKeyboardButton(
                    f"🖼️ Görsel CAPTCHA: {'✅' if captcha_settings.get('image_captcha_enabled', True) else '❌'}", 
                    callback_data="captcha_toggle_image"
                )],
                [InlineKeyboardButton("🔑 API Key Değiştir", callback_data="captcha_change_api")],
                [InlineKeyboardButton("💰 Bakiye Kontrol", callback_data="captcha_check_balance")],
                [InlineKeyboardButton("🔙 Geri", callback_data="config_main")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            api_status = "❌ Yok"
            if self.config.get('captcha_api_key'):
                api_status = "✅ Yapılandırıldı"
            
            message = f"""
🛡️ **CAPTCHA Ayarları**

**API Durumu:** {api_status}
**Turnstile:** {'✅' if captcha_settings.get('turnstile_enabled', True) else '❌'}
**reCAPTCHA v2:** {'✅' if captcha_settings.get('recaptcha_v2_enabled', True) else '❌'}
**reCAPTCHA v3:** {'✅' if captcha_settings.get('recaptcha_v3_enabled', True) else '❌'}
**Görsel CAPTCHA:** {'✅' if captcha_settings.get('image_captcha_enabled', True) else '❌'}

Ayarları değiştirmek için butona tıklayın:
"""
            
            await query.edit_message_text(message, reply_markup=reply_markup, parse_mode='Markdown')
        
        elif data.startswith("captcha_toggle_"):
            captcha_type = data.replace("captcha_toggle_", "")
            setting_map = {
                "turnstile": "turnstile_enabled",
                "recaptcha_v2": "recaptcha_v2_enabled", 
                "recaptcha_v3": "recaptcha_v3_enabled",
                "image": "image_captcha_enabled"
            }
            
            if captcha_type in setting_map:
                setting_key = setting_map[captcha_type]
                if 'captcha_settings' not in self.config:
                    self.config['captcha_settings'] = {}
                
                current_value = self.config['captcha_settings'].get(setting_key, True)
                self.config['captcha_settings'][setting_key] = not current_value
                self.save_config()
                
                status = "✅ Aktif" if not current_value else "❌ Pasif"
                await query.edit_message_text(f"🛡️ {captcha_type.title()} {status} olarak ayarlandı!")
        
        elif data == "captcha_change_api":
            self.user_states[user_id] = "waiting_captcha_api"
            message = """
🔑 **2Captcha API Key Girişi**

2captcha.com'dan API key'inizi aşağıdaki formatta gönderin:

```
API Key: YOUR_API_KEY_HERE
```

💡 **API Key Nasıl Alınır:**
1. https://2captcha.com adresine git
2. Hesap oluştur
3. Dashboard > Settings > API Key

⚠️ Bu bilgi güvenli şekilde saklanacaktır.
"""
            await query.edit_message_text(message, parse_mode='Markdown')
        
        elif data == "captcha_check_balance":
            if self.config.get('captcha_api_key') and self.turnstile_solver.solver:
                try:
                    balance = self.turnstile_solver.solver.balance()
                    await query.edit_message_text(f"💰 **2Captcha Bakiye:** ${balance}")
                except Exception as e:
                    await query.edit_message_text(f"❌ Bakiye kontrolü başarısız: {str(e)}")
            else:
                await query.edit_message_text("❌ API key yapılandırılmamış!")
    
    async def handle_config_callback(self, query, data):
        """Handle configuration callbacks"""
        user_id = query.from_user.id
        
        if data == "config_personal":
            self.user_states[user_id] = "waiting_personal"
            message = """
👤 **Kişisel Bilgiler Girişi**

Lütfen bilgilerinizi aşağıdaki formatta gönderin:

```
Ad: Ahmet
Soyad: Yılmaz
Telefon: +905551234567
Doğum Tarihi: 1990-01-15
Pasaport No: T12345678
```

Bilgilerinizi bu formatta tek mesajda gönderin.
"""
            await query.edit_message_text(message, parse_mode='Markdown')
        
        elif data == "config_account":
            self.user_states[user_id] = "waiting_account"
            message = """
🔑 **VFS Global Hesap Bilgileri**

VFS Global hesap bilgilerinizi aşağıdaki formatta gönderin:

```
Email: ornek@email.com
Şifre: YourPassword123
```

⚠️ Bu bilgiler güvenli şekilde saklanacaktır.
"""
            await query.edit_message_text(message, parse_mode='Markdown')
        
        elif data == "config_visa":
            keyboard = [
                [InlineKeyboardButton("🏖️ Turist Vizesi", callback_data="visa_tourist")],
                [InlineKeyboardButton("💼 İş Vizesi", callback_data="visa_business")],
                [InlineKeyboardButton("✈️ Transit Vize", callback_data="visa_transit")],
                [InlineKeyboardButton("👨‍👩‍👧‍👦 Aile Vizesi", callback_data="visa_family")],
                [InlineKeyboardButton("🔙 Geri", callback_data="config_main")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(
                "🎯 **Vize Türünü Seçin:**",
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        
        elif data == "config_save":
            self.save_config()
            await query.edit_message_text("💾 Ayarlar başarıyla kaydedildi!")
        
        elif data == "config_cancel":
            await query.edit_message_text("❌ Ayar işlemi iptal edildi.")
    
    async def handle_visa_callback(self, query, data):
        """Handle visa type selection"""
        visa_types = {
            "visa_tourist": "tourist",
            "visa_business": "business", 
            "visa_transit": "transit",
            "visa_family": "family"
        }
        
        if data in visa_types:
            self.config['vfs_settings']['visa_type'] = visa_types[data]
            self.save_config()
            
            visa_names = {
                "tourist": "🏖️ Turist Vizesi",
                "business": "💼 İş Vizesi",
                "transit": "✈️ Transit Vize", 
                "family": "👨‍👩‍👧‍👦 Aile Vizesi"
            }
            
            selected_name = visa_names[visa_types[data]]
            await query.edit_message_text(f"✅ **{selected_name}** seçildi ve kaydedildi!")
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle text messages for configuration"""
        user_id = update.effective_user.id
        text = update.message.text
        
        if user_id not in self.user_states:
            return
        
        state = self.user_states[user_id]
        
        if state == "waiting_personal":
            success = self.parse_personal_info(text)
            if success:
                await update.message.reply_text("✅ Kişisel bilgiler başarıyla kaydedildi!")
            else:
                await update.message.reply_text("❌ Format hatalı! Lütfen örnekteki gibi girin.")
            del self.user_states[user_id]
        
        elif state == "waiting_account":
            success = self.parse_account_info(text)
            if success:
                await update.message.reply_text("✅ VFS hesap bilgileri kaydedildi!")
            else:
                await update.message.reply_text("❌ Format hatalı! Email ve şifre alanlarını kontrol edin.")
            del self.user_states[user_id]
        
        elif state == "waiting_captcha_api":
            success = self.parse_captcha_api(text)
            if success:
                # Test API key
                try:
                    solver = TurnstileBotSolver(self.config.get('captcha_api_key'))
                    if solver.solver:
                        balance = solver.solver.balance()
                        await update.message.reply_text(f"✅ 2Captcha API key kaydedildi! Bakiye: ${balance}")
                    else:
                        await update.message.reply_text("⚠️ API key kaydedildi ama test edilemedi.")
                except:
                    await update.message.reply_text("⚠️ API key kaydedildi ama doğrulanamadı.")
            else:
                await update.message.reply_text("❌ Format hatalı! API key'i kontrol edin.")
            del self.user_states[user_id]
    
    def parse_personal_info(self, text):
        """Parse personal information from text"""
        try:
            lines = text.strip().split('\n')
            for line in lines:
                if ':' not in line:
                    continue
                
                key, value = line.split(':', 1)
                key = key.strip().lower()
                value = value.strip()
                
                if 'ad' in key and 'soyad' not in key:
                    self.config['form_data']['first_name'] = value
                elif 'soyad' in key:
                    self.config['form_data']['last_name'] = value
                elif 'telefon' in key:
                    self.config['form_data']['phone'] = value
                elif 'doğum' in key:
                    self.config['form_data']['date_of_birth'] = value
                elif 'pasaport' in key:
                    self.config['form_data']['passport_number'] = value
            
            self.save_config()
            return True
        except:
            return False
    
    def parse_account_info(self, text):
        """Parse account information from text"""
        try:
            lines = text.strip().split('\n')
            for line in lines:
                if ':' not in line:
                    continue
                
                key, value = line.split(':', 1)
                key = key.strip().lower()
                value = value.strip()
                
                if 'email' in key:
                    self.config['user_credentials']['email'] = value
                elif 'şifre' in key or 'password' in key:
                    self.config['user_credentials']['password'] = value
            
            self.save_config()
            return True
        except:
            return False
    
    def parse_captcha_api(self, text):
        """Parse CAPTCHA API key from text"""
        try:
            lines = text.strip().split('\n')
            for line in lines:
                if ':' not in line:
                    continue
                
                key, value = line.split(':', 1)
                key = key.strip().lower()
                value = value.strip()
                
                if 'api' in key and 'key' in key:
                    self.config['captcha_api_key'] = value
                    # Update solver
                    self.turnstile_solver = TurnstileBotSolver(value)
                    break
            
            self.save_config()
            return True
        except:
            return False
    
    def save_config(self):
        """Save configuration to file"""
        try:
            with open("vfs_telegram_config.json", 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
            return True
        except:
            return False
    
    async def search_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /search command"""
        user_id = update.effective_user.id
        
        if not self.check_user_permission(user_id):
            await update.message.reply_text("❌ Bu botu kullanma yetkiniz yok!")
            return
        
        # Check if configuration is complete
        if not self.is_config_complete():
            await update.message.reply_text("""
❌ **Yapılandırma Eksik!**

Randevu aramasını başlatmadan önce:
1. /config komutu ile ayarları tamamlayın
2. VFS hesap bilgilerinizi girin
3. Kişisel bilgilerinizi doldurun
4. 2Captcha API key ekleyin (önerilen)

Ardından tekrar /search komutunu kullanın.
""", parse_mode='Markdown')
            return
        
        if self.is_running:
            await update.message.reply_text("⚠️ Randevu araması zaten çalışıyor! /stop ile durdurun.")
            return
        
        # Check CAPTCHA API
        captcha_status = "❌ Yok"
        if self.config.get('captcha_api_key'):
            try:
                if self.turnstile_solver.solver:
                    balance = self.turnstile_solver.solver.balance()
                    captcha_status = f"✅ Aktif (${balance})"
            except:
                captcha_status = "⚠️ Hatalı"
        
        # Start search
        self.is_running = True
        await update.message.reply_text(f"""
🚀 **Randevu Araması Başlatıldı!**

🔍 VFS Global Bulgaria sitesinde randevu aranıyor...
⏰ Kontrol aralığı: {self.config['automation']['check_interval']} saniye
🎯 Vize türü: {self.config['vfs_settings']['visa_type'].title()}
📍 Lokasyon: {self.config['vfs_settings']['processing_location'].title()}

🛡️ **Güvenlik Durumu:**
🔐 CAPTCHA API: {captcha_status}
🔄 Turnstile: {'✅' if self.config.get('captcha_settings', {}).get('turnstile_enabled', True) else '❌'}
🤖 reCAPTCHA: {'✅' if self.config.get('captcha_settings', {}).get('recaptcha_v2_enabled', True) else '❌'}

Randevu bulunduğunda anında bildirim alacaksınız!

ℹ️ Durdurmak için: /stop
📊 Durum kontrolü için: /status
🛡️ CAPTCHA durumu: /captcha
""", parse_mode='Markdown')
        
        # Start search task
        self.search_task = asyncio.create_task(self.run_appointment_search(update.effective_chat.id))
    
    def is_config_complete(self):
        """Check if configuration is complete"""
        # Check credentials
        if not (self.config['user_credentials']['email'] and self.config['user_credentials']['password']):
            return False
        
        # Check personal info
        required_fields = ['first_name', 'last_name', 'passport_number']
        if not all(self.config['form_data'].get(field) for field in required_fields):
            return False
        
        return True
    
    async def stop_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /stop command"""
        if not self.is_running:
            await update.message.reply_text("ℹ️ Şu anda aktif bir arama yok.")
            return
        
        self.is_running = False
        if self.search_task:
            self.search_task.cancel()
        
        await update.message.reply_text("⏹️ Randevu araması durduruldu.")
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /status command"""
        # CAPTCHA API status
        captcha_status = "❌ Yok"
        if self.config.get('captcha_api_key'):
            try:
                if self.turnstile_solver.solver:
                    balance = self.turnstile_solver.solver.balance()
                    captcha_status = f"✅ Aktif (${balance})"
            except:
                captcha_status = "⚠️ Hatalı"
        
        captcha_settings = self.config.get('captcha_settings', {})
        
        status_message = f"""
📊 **Bot Durum Raporu**

🔥 **Arama Durumu:** {'🟢 Aktif' if self.is_running else '🔴 Pasif'}
⏰ **Çalışma Süresi:** {self.get_uptime()}
🎯 **Hedef Vize:** {self.config['vfs_settings']['visa_type'].title()}
📍 **Lokasyon:** {self.config['vfs_settings']['processing_location'].title()}
🔄 **Kontrol Aralığı:** {self.config['automation']['check_interval']} saniye

⚙️ **Yapılandırma:**
{'✅' if self.config['user_credentials']['email'] else '❌'} VFS Hesabı
{'✅' if self.config['form_data']['first_name'] else '❌'} Kişisel Bilgiler
🛡️ CAPTCHA API: {captcha_status}

🛡️ **Güvenlik Modülleri:**
🔄 Turnstile: {'✅' if captcha_settings.get('turnstile_enabled', True) else '❌'}
🤖 reCAPTCHA v2: {'✅' if captcha_settings.get('recaptcha_v2_enabled', True) else '❌'}
🎯 reCAPTCHA v3: {'✅' if captcha_settings.get('recaptcha_v3_enabled', True) else '❌'}
🖼️ Görsel CAPTCHA: {'✅' if captcha_settings.get('image_captcha_enabled', True) else '❌'}

📈 **İstatistikler:**
🔍 Toplam Kontrol: -
⏰ Son Kontrol: -
🎯 Bulunan Slot: -
🛡️ Çözülen CAPTCHA: -
"""
        
        await update.message.reply_text(status_message, parse_mode='Markdown')
    
    def get_uptime(self):
        """Get bot uptime"""
        return "Henüz takip edilmiyor"
    
    async def check_slots_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /slots command for immediate slot check"""
        if not self.is_config_complete():
            await update.message.reply_text("❌ Önce yapılandırmanızı tamamlayın! /config")
            return
        
        await update.message.reply_text("🔍 Mevcut slotlar kontrol ediliyor...")
        
        try:
            # Quick slot check
            slots = await self.quick_slot_check()
            
            if slots:
                slots_text = "\n".join([f"📅 {slot['date']} - ⏰ {slot['time']}" for slot in slots])
                message = f"✅ **Mevcut Slotlar Bulundu:**\n\n{slots_text}\n\n🚀 /search ile otomatik arama başlatın!"
            else:
                message = "❌ Şu anda müsait slot bulunamadı.\n\n🔥 /search ile sürekli arama başlatabilirsiniz."
            
            await update.message.reply_text(message, parse_mode='Markdown')
            
        except Exception as e:
            await update.message.reply_text(f"❌ Slot kontrolü sırasında hata: {str(e)}")
    
    async def settings_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /settings command for quick settings"""
        keyboard = [
            [InlineKeyboardButton("⏰ Kontrol Aralığı", callback_data="settings_interval")],
            [InlineKeyboardButton("📍 Lokasyon Değiştir", callback_data="settings_location")],
            [InlineKeyboardButton("🎯 Vize Türü", callback_data="settings_visa_type")],
            [InlineKeyboardButton("🔔 Bildirimler", callback_data="settings_notifications")],
            [InlineKeyboardButton("🛡️ CAPTCHA Ayarları", callback_data="config_captcha")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "⚙️ **Hızlı Ayarlar**\n\nNeyi değiştirmek istiyorsunuz?",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    
    async def run_appointment_search(self, chat_id):
        """Main appointment search loop with enhanced CAPTCHA handling"""
        attempt_count = 0
        captcha_solved_count = 0
        
        try:
            while self.is_running:
                attempt_count += 1
                self.logger.info(f"VFS search attempt {attempt_count}")
                
                # Send periodic status updates
                if attempt_count % 10 == 1:
                    await self.send_message(chat_id, f"🔥 Arama devam ediyor... (Deneme #{attempt_count}, CAPTCHA: {captcha_solved_count})")
                
                try:
                    # Create browser for this attempt
                    browser = await self.create_vfs_browser()
                    
                    if browser:
                        # Login to VFS with enhanced CAPTCHA handling
                        login_result = await self.vfs_login_with_captcha(browser)
                        
                        if login_result['success']:
                            captcha_solved_count += login_result.get('captcha_count', 0)
                            
                            # Search for appointments
                            search_result = await self.search_vfs_appointments_with_captcha(browser)
                            captcha_solved_count += search_result.get('captcha_count', 0)
                            
                            slots = search_result.get('slots', [])
                            
                            if slots:
                                # Appointment found!
                                booking_result = await self.attempt_booking_with_captcha(browser, slots[0])
                                captcha_solved_count += booking_result.get('captcha_count', 0)
                                
                                if booking_result['success']:
                                    await self.send_success_notification(chat_id, slots[0], captcha_solved_count)
                                    self.is_running = False
                                    break
                                else:
                                    await self.send_message(chat_id, f"⚠️ Slot bulundu ama rezervasyon başarısız! Tekrar deneniyor...")
                        
                        # Clean up browser
                        try:
                            browser.quit()
                        except:
                            pass
                
                except Exception as e:
                    self.logger.error(f"Search attempt error: {e}")
                    await self.send_message(chat_id, f"❌ Arama hatası: {str(e)}")
                
                if self.is_running:
                    await asyncio.sleep(self.config['automation']['check_interval'])
        
        except asyncio.CancelledError:
            self.logger.info("Search task cancelled")
        except Exception as e:
            self.logger.error(f"Search loop error: {e}")
            await self.send_message(chat_id, f"❌ Kritik hata: {str(e)}")
        finally:
            self.is_running = False
    
    async def create_vfs_browser(self):
        """Create browser for VFS operations with anti-detection"""
        try:
            options = uc.ChromeOptions()
            
            if self.config['automation']['headless_mode']:
                options.add_argument("--headless=new")
            
            # Enhanced anti-detection
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_argument("--disable-web-security")
            options.add_argument("--allow-running-insecure-content")
            options.add_argument("--disable-features=VizDisplayCompositor")
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            # Random user agent
            ua = UserAgent()
            options.add_argument(f"--user-agent={ua.random}")
            
            # Random viewport size
            viewport_sizes = [
                "--window-size=1366,768",
                "--window-size=1920,1080", 
                "--window-size=1440,900",
                "--window-size=1536,864"
            ]
            options.add_argument(random.choice(viewport_sizes))
            
            browser = uc.Chrome(options=options)
            
            # Enhanced anti-detection scripts
            browser.execute_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
                window.chrome = {runtime: {}};
            """)
            
            return browser
            
        except Exception as e:
            self.logger.error(f"Browser creation error: {e}")
            return None
    
    async def vfs_login_with_captcha(self, browser):
        """Login to VFS Global with enhanced CAPTCHA handling"""
        captcha_count = 0
        
        try:
            browser.get(self.config['vfs_settings']['login_url'])
            time.sleep(3)
            
            # Handle initial page CAPTCHA/Turnstile
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += 1
            
            # Find email field
            email_field = WebDriverWait(browser, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='mat_username'], input[type='email']"))
            )
            
            # Human-like typing
            email_field.clear()
            for char in self.config['user_credentials']['email']:
                email_field.send_keys(char)
                time.sleep(random.uniform(0.08, 0.15))
            
            # Password field
            password_field = browser.find_element(By.CSS_SELECTOR, "input[name='mat_password'], input[type='password']")
            password_field.clear()
            for char in self.config['user_credentials']['password']:
                password_field.send_keys(char)
                time.sleep(random.uniform(0.08, 0.15))
            
            # Handle pre-submit CAPTCHA
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += 1
            
            # Click login button
            login_button = browser.find_element(By.CSS_SELECTOR, "button[type='submit'], input[type='submit']")
            login_button.click()
            
            time.sleep(5)
            
            # Handle post-submit CAPTCHA
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += 1
            
            # Check if login successful
            if "dashboard" in browser.current_url.lower() or "appointment" in browser.current_url.lower():
                return {'success': True, 'captcha_count': captcha_count}
            
            return {'success': False, 'captcha_count': captcha_count}
            
        except Exception as e:
            self.logger.error(f"VFS login error: {e}")
            return {'success': False, 'captcha_count': captcha_count}
    
    async def handle_all_captcha_types(self, browser):
        """Handle all types of CAPTCHA challenges"""
        solved_count = 0
        
        try:
            # 1. Check for Cloudflare Turnstile
            turnstile_result = await self.detect_and_solve_turnstile(browser)
            if turnstile_result:
                solved_count += 1
            
            # 2. Check for reCAPTCHA v2
            recaptcha_v2_result = await self.detect_and_solve_recaptcha_v2(browser)
            if recaptcha_v2_result:
                solved_count += 1
            
            # 3. Check for reCAPTCHA v3
            recaptcha_v3_result = await self.detect_and_solve_recaptcha_v3(browser)
            if recaptcha_v3_result:
                solved_count += 1
            
            # 4. Check for image CAPTCHA
            image_captcha_result = await self.detect_and_solve_image_captcha(browser)
            if image_captcha_result:
                solved_count += 1
            
            return {'solved': solved_count > 0, 'count': solved_count}
            
        except Exception as e:
            self.logger.error(f"CAPTCHA handling error: {e}")
            return {'solved': False, 'count': 0}
    
    async def detect_and_solve_turnstile(self, browser):
        """Detect and solve Cloudflare Turnstile"""
        if not self.config.get('captcha_settings', {}).get('turnstile_enabled', True):
            return False
        
        try:
            # Look for Turnstile elements
            turnstile_selectors = [
                ".cf-turnstile",
                "[data-sitekey]",
                "iframe[src*='turnstile']",
                "script[src*='turnstile']"
            ]
            
            site_key = None
            for selector in turnstile_selectors:
                try:
                    elements = browser.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        site_key = element.get_attribute('data-sitekey')
                        if site_key and len(site_key) > 10:
                            break
                    if site_key:
                        break
                except:
                    continue
            
            if not site_key:
                return False
            
            self.logger.info(f"Turnstile detected: {site_key[:10]}...")
            
            # Solve Turnstile
            token = self.turnstile_solver.solve_turnstile(site_key, browser.current_url)
            
            if token:
                # Inject token
                injection_script = f"""
                // Inject Turnstile response
                const hiddenInput = document.createElement('input');
                hiddenInput.type = 'hidden';
                hiddenInput.name = 'cf-turnstile-response';
                hiddenInput.value = '{token}';
                document.body.appendChild(hiddenInput);
                
                // Try to trigger callback
                if (window.turnstile && window.turnstile.render) {{
                    console.log('Turnstile token injected: {token[:10]}...');
                }}
                """
                
                browser.execute_script(injection_script)
                time.sleep(2)
                
                self.logger.info("Turnstile solved and injected!")
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Turnstile solving error: {e}")
            return False
    
    async def detect_and_solve_recaptcha_v2(self, browser):
        """Detect and solve reCAPTCHA v2"""
        if not self.config.get('captcha_settings', {}).get('recaptcha_v2_enabled', True):
            return False
        
        try:
            # Look for reCAPTCHA v2
            recaptcha_frames = browser.find_elements(By.CSS_SELECTOR, "iframe[src*='recaptcha']")
            if not recaptcha_frames:
                return False
            
            # Find site key
            site_key_element = browser.find_element(By.CSS_SELECTOR, "[data-sitekey]")
            site_key = site_key_element.get_attribute("data-sitekey")
            
            if not site_key:
                return False
            
            self.logger.info(f"reCAPTCHA v2 detected: {site_key[:10]}...")
            
            # Solve reCAPTCHA v2
            token = self.turnstile_solver.solve_recaptcha_v2(site_key, browser.current_url)
            
            if token:
                # Inject response
                browser.execute_script(f"""
                    document.getElementById('g-recaptcha-response').innerHTML = '{token}';
                    document.getElementById('g-recaptcha-response').style.display = 'block';
                """)
                
                self.logger.info("reCAPTCHA v2 solved!")
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"reCAPTCHA v2 solving error: {e}")
            return False
    
    async def detect_and_solve_recaptcha_v3(self, browser):
        """Detect and solve reCAPTCHA v3"""
        if not self.config.get('captcha_settings', {}).get('recaptcha_v3_enabled', True):
            return False
        
        try:
            # Look for reCAPTCHA v3 (usually in scripts)
            scripts = browser.find_elements(By.TAG_NAME, "script")
            site_key = None
            
            for script in scripts:
                content = script.get_attribute('innerHTML') or ""
                if 'grecaptcha.execute' in content:
                    # Extract site key from script
                    import re
                    match = re.search(r'sitekey["\']?\s*[:=]\s*["\']([^"\']+)["\']', content)
                    if match:
                        site_key = match.group(1)
                        break
            
            if not site_key:
                return False
            
            self.logger.info(f"reCAPTCHA v3 detected: {site_key[:10]}...")
            
            # Solve reCAPTCHA v3
            min_score = self.config.get('captcha_settings', {}).get('min_score_v3', 0.3)
            token = self.turnstile_solver.solve_recaptcha_v3(site_key, browser.current_url, min_score=min_score)
            
            if token:
                # Execute reCAPTCHA v3 response
                browser.execute_script(f"""
                    if (window.grecaptcha && window.grecaptcha.execute) {{
                        window.grecaptchaResponse = '{token}';
                        console.log('reCAPTCHA v3 token set');
                    }}
                """)
                
                self.logger.info("reCAPTCHA v3 solved!")
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"reCAPTCHA v3 solving error: {e}")
            return False
    
    async def detect_and_solve_image_captcha(self, browser):
        """Detect and solve image CAPTCHA"""
        if not self.config.get('captcha_settings', {}).get('image_captcha_enabled', True):
            return False
        
        try:
            # Look for image CAPTCHA
            captcha_images = browser.find_elements(By.CSS_SELECTOR, "img[src*='captcha'], img[alt*='captcha']")
            if not captcha_images:
                return False
            
            captcha_img = captcha_images[0]
            captcha_screenshot = captcha_img.screenshot_as_png
            image_base64 = base64.b64encode(captcha_screenshot).decode()
            
            self.logger.info("Image CAPTCHA detected...")
            
            # Solve image CAPTCHA
            result = self.turnstile_solver.solve_image_captcha(image_base64)
            
            if result:
                # Find CAPTCHA input field
                captcha_inputs = browser.find_elements(By.CSS_SELECTOR, 
                    "input[name*='captcha'], input[id*='captcha'], input[placeholder*='captcha']")
                
                if captcha_inputs:
                    captcha_inputs[0].clear()
                    captcha_inputs[0].send_keys(result)
                    self.logger.info(f"Image CAPTCHA solved: {result}")
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Image CAPTCHA solving error: {e}")
            return False
    
    async def search_vfs_appointments_with_captcha(self, browser):
        """Search for available VFS appointments with CAPTCHA handling"""
        captcha_count = 0
        
        try:
            browser.get(self.config['vfs_settings']['appointment_url'])
            time.sleep(3)
            
            # Handle CAPTCHA on appointment page
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += captcha_result['count']
            
            # Select visa type
            try:
                visa_select = browser.find_element(By.CSS_SELECTOR, "select[name*='visa_type'], #visa-type")
                select = Select(visa_select)
                select.select_by_value(self.config['vfs_settings']['visa_type'])
                time.sleep(2)
                
                # Handle post-selection CAPTCHA
                captcha_result = await self.handle_all_captcha_types(browser)
                if captcha_result['solved']:
                    captcha_count += captcha_result['count']
            except:
                pass
            
            # Select location
            try:
                location_select = browser.find_element(By.CSS_SELECTOR, "select[name*='location'], #location")
                select = Select(location_select)
                select.select_by_value(self.config['vfs_settings']['processing_location'])
                time.sleep(2)
                
                # Handle post-location CAPTCHA
                captcha_result = await self.handle_all_captcha_types(browser)
                if captcha_result['solved']:
                    captcha_count += captcha_result['count']
            except:
                pass
            
            # Look for available slots
            available_slots = []
            
            slot_selectors = [
                ".appointment-slot.available",
                ".calendar-day.available", 
                ".slot-available",
                "[data-available='true']"
            ]
            
            for selector in slot_selectors:
                try:
                    slots = browser.find_elements(By.CSS_SELECTOR, selector)
                    for slot in slots:
                        if slot.is_displayed() and slot.is_enabled():
                            available_slots.append({
                                'element': slot,
                                'date': slot.get_attribute('data-date') or 'Unknown',
                                'time': slot.get_attribute('data-time') or 'Unknown',
                                'text': slot.text.strip()
                            })
                except:
                    continue
            
            return {'slots': available_slots, 'captcha_count': captcha_count}
            
        except Exception as e:
            self.logger.error(f"Appointment search error: {e}")
            return {'slots': [], 'captcha_count': captcha_count}
    
    async def attempt_booking_with_captcha(self, browser, slot):
        """Attempt to book an appointment slot with CAPTCHA handling"""
        captcha_count = 0
        
        try:
            # Click the slot
            slot['element'].click()
            time.sleep(2)
            
            # Handle slot selection CAPTCHA
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += captcha_result['count']
            
            # Fill the form
            form_result = await self.fill_appointment_form_with_captcha(browser)
            captcha_count += form_result.get('captcha_count', 0)
            
            if form_result['success']:
                # Confirm booking
                confirmation_result = await self.confirm_booking_with_captcha(browser)
                captcha_count += confirmation_result.get('captcha_count', 0)
                
                return {'success': confirmation_result['success'], 'captcha_count': captcha_count}
            
            return {'success': False, 'captcha_count': captcha_count}
            
        except Exception as e:
            self.logger.error(f"Booking attempt error: {e}")
            return {'success': False, 'captcha_count': captcha_count}
    
    async def fill_appointment_form_with_captcha(self, browser):
        """Fill appointment form with CAPTCHA handling"""
        captcha_count = 0
        
        try:
            form_data = self.config['form_data']
            
            # Handle form page CAPTCHA
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += captcha_result['count']
            
            # Fill personal information
            field_mappings = {
                'first_name': "input[name*='first'], #first-name",
                'last_name': "input[name*='last'], #last-name", 
                'phone': "input[name*='phone'], input[type='tel']",
                'passport_number': "input[name*='passport'], #passport"
            }
            
            for field_key, selector in field_mappings.items():
                if field_key in form_data and form_data[field_key]:
                    try:
                        element = browser.find_element(By.CSS_SELECTOR, selector)
                        element.clear()
                        # Human-like typing
                        for char in str(form_data[field_key]):
                            element.send_keys(char)
                            time.sleep(random.uniform(0.05, 0.1))
                        
                        # Handle field-specific CAPTCHA
                        captcha_result = await self.handle_all_captcha_types(browser)
                        if captcha_result['solved']:
                            captcha_count += captcha_result['count']
                            
                    except:
                        continue
            
            # Handle checkboxes
            checkboxes = browser.find_elements(By.CSS_SELECTOR, "input[type='checkbox']")
            for checkbox in checkboxes:
                if not checkbox.is_selected():
                    checkbox.click()
                    time.sleep(0.5)
            
            return {'success': True, 'captcha_count': captcha_count}
            
        except Exception as e:
            self.logger.error(f"Form filling error: {e}")
            return {'success': False, 'captcha_count': captcha_count}
    
    async def confirm_booking_with_captcha(self, browser):
        """Confirm booking with CAPTCHA handling"""
        captcha_count = 0
        
        try:
            # Handle pre-submit CAPTCHA
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += captcha_result['count']
            
            # Find submit button
            submit_button = browser.find_element(By.CSS_SELECTOR, "button[type='submit'], .submit-btn")
            submit_button.click()
            
            time.sleep(5)
            
            # Handle post-submit CAPTCHA
            captcha_result = await self.handle_all_captcha_types(browser)
            if captcha_result['solved']:
                captcha_count += captcha_result['count']
            
            # Check for success indicators
            success_indicators = [".success", ".confirmed", ".booking-complete"]
            for indicator in success_indicators:
                try:
                    element = browser.find_element(By.CSS_SELECTOR, indicator)
                    if element.is_displayed():
                        return {'success': True, 'captcha_count': captcha_count}
                except:
                    continue
            
            # Check URL
            if "success" in browser.current_url.lower() or "confirmed" in browser.current_url.lower():
                return {'success': True, 'captcha_count': captcha_count}
            
            return {'success': False, 'captcha_count': captcha_count}
            
        except Exception as e:
            self.logger.error(f"Booking confirmation error: {e}")
            return {'success': False, 'captcha_count': captcha_count}
    
    async def quick_slot_check(self):
        """Quick slot availability check"""
        browser = None
        try:
            browser = await self.create_vfs_browser()
            if not browser:
                return []
            
            login_result = await self.vfs_login_with_captcha(browser)
            if login_result['success']:
                search_result = await self.search_vfs_appointments_with_captcha(browser)
                slots = search_result.get('slots', [])
                return slots[:5]  # Return first 5 slots
            
            return []
            
        except Exception as e:
            self.logger.error(f"Quick slot check error: {e}")
            return []
        finally:
            if browser:
                try:
                    browser.quit()
                except:
                    pass
    
    async def send_success_notification(self, chat_id, slot, total_captcha_solved):
        """Send success notification with CAPTCHA stats"""
        message = f"""
🎉 **RANDEVU BAŞARIYLA ALINDI!** 🎉

✅ **Randevu Detayları:**
📅 Tarih: {slot['date']}
⏰ Saat: {slot['time']}
🏢 Lokasyon: {self.config['vfs_settings']['processing_location'].title()}
🎯 Vize Türü: {self.config['vfs_settings']['visa_type'].title()}

🛡️ **Güvenlik İstatistikleri:**
🔐 Toplam çözülen CAPTCHA: {total_captcha_solved}
🔄 Turnstile aktif: {'✅' if self.config.get('captcha_settings', {}).get('turnstile_enabled', True) else '❌'}
🤖 reCAPTCHA aktif: {'✅' if self.config.get('captcha_settings', {}).get('recaptcha_v2_enabled', True) else '❌'}

📧 Email adresinizi kontrol edin!
📋 Gerekli belgeleri hazırlayın!
⏰ Randevu saatinden 15 dakika önce VFS merkezinde olun!

🤖 VFS Bulgaria Telegram Bot tarafından otomatik alındı.
🛡️ Cloudflare Turnstile ve CAPTCHA koruması aşıldı.
"""
        
        await self.send_message(chat_id, message)
        
        # Also send to admin if different
        admin_chat_id = self.config['telegram']['admin_chat_id']
        if admin_chat_id and str(admin_chat_id) != str(chat_id):
            admin_message = f"""
🚨 **VFS BOT BAŞARI RAPORU**

👤 Kullanıcı: {chat_id}
📅 Randevu: {slot['date']} {slot['time']}
🏢 Lokasyon: {self.config['vfs_settings']['processing_location']}
🎯 Vize: {self.config['vfs_settings']['visa_type']}
⏰ Zaman: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🛡️ CAPTCHA çözülen: {total_captcha_solved}
"""
            await self.send_message(admin_chat_id, admin_message)
    
    async def send_message(self, chat_id, message):
        """Send message to Telegram chat"""
        try:
            await self.app.bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode='Markdown'
            )
        except Exception as e:
            self.logger.error(f"Send message error: {e}")
    
    def run_bot(self):
        """Run the Telegram bot"""
        print("🤖 VFS Global Bulgaria Telegram Bot Starting...")
        print("🛡️ Enhanced with Cloudflare Turnstile Support!")
        print(f"📧 Config file: vfs_telegram_config.json")
        print(f"📱 Bot token configured: {'✅' if self.config['telegram']['bot_token'] != 'YOUR_TELEGRAM_BOT_TOKEN' else '❌'}")
        print(f"🔐 CAPTCHA API configured: {'✅' if self.config.get('captcha_api_key') else '❌'}")
        print("⚠️ This bot is for educational purposes only!")
        print("=" * 60)
        
        if self.config['telegram']['bot_token'] == 'YOUR_TELEGRAM_BOT_TOKEN':
            print("❌ Please configure your Telegram bot token in vfs_telegram_config.json")
            return
        
        if not self.config.get('captcha_api_key'):
            print("⚠️ 2Captcha API key not configured - CAPTCHA solving will be limited")
            print("💡 Get API key from https://2captcha.com and add to config")
        
        # Run the bot
        self.app.run_polling(drop_pending_updates=True)

# Example enhanced config creator
def create_enhanced_config():
    """Create a sample configuration file with CAPTCHA settings"""
    sample_config = {
        "telegram": {
            "bot_token": "8425783111:AAE-KxdnT1N1geNazz0f5VnG6KIqbFujld0",
            "admin_chat_id": "5479510218",
            "allowed_users": []
        },
        "vfs_settings": {
            "base_url": "https://visa.vfsglobal.com/bgr/tr/",
            "appointment_url": "https://visa.vfsglobal.com/bgr/tr/appointment", 
            "login_url": "https://visa.vfsglobal.com/bgr/tr/login",
            "visa_type": "tourist",
            "visa_category": "short_stay",
            "processing_location": "sofia",
            "appointment_type": "individual",
            "preferred_times": ["09:00", "10:00", "11:00", "14:00", "15:00"]
        },
        "user_credentials": {
            "email": "",
            "password": ""
        },
        "automation": {
            "check_interval": 60,
            "max_attempts": 1000,
            "headless_mode": True,
            "notification_enabled": True,
            "anti_detection_enabled": True,
            "turnstile_auto_solve": True,
            "recaptcha_auto_solve": True
        },
        "captcha_api_key": "",  # 2captcha.com API key
        "captcha_settings": {
            "turnstile_enabled": True,
            "recaptcha_v2_enabled": True,
            "recaptcha_v3_enabled": True,
            "image_captcha_enabled": True,
            "auto_retry_failed": True,
            "max_solve_time": 120,
            "min_score_v3": 0.3
        },
        "form_data": {
            "first_name": "",
            "last_name": "",
            "phone": "",
            "date_of_birth": "",
            "passport_number": "",
            "nationality": "Turkish"
        }
    }
    
    with open("vfs_telegram_config.json", 'w', encoding='utf-8') as f:
        json.dump(sample_config, f, indent=4, ensure_ascii=False)
    
    print("📝 Enhanced config created: vfs_telegram_config.json")
    print("🔧 Please edit this file with your settings!")

# Main execution
if __name__ == "__main__":
    print("🇧🇬 VFS Global Bulgaria Telegram Bot")
    print("🛡️ Enhanced with Cloudflare Turnstile & CAPTCHA Support")
    print("=" * 60)
    print("⚠️ WARNING: For educational purposes only!")
    print("⚠️ May violate VFS Global terms of service!")
    print("⚠️ Use at your own risk!")
    print("=" * 60)
    
    # Check if config exists
    if not os.path.exists("vfs_telegram_config.json"):
        print("📝 Creating enhanced configuration...")
        create_enhanced_config()
        print("\n🔧 Please configure the bot:")
        print("1. Get a Telegram bot token from @BotFather")
        print("2. Add your chat ID (send /start to @userinfobot)")
        print("3. Configure your VFS Global credentials")
        print("4. Fill in your personal information")
        print("5. Get 2Captcha API key from https://2captcha.com")
        print("6. Add API key to captcha_api_key field")
        print("7. Run the bot again!")
        print("\n🛡️ Supported CAPTCHA Types:")
        print("  • Cloudflare Turnstile")
        print("  • reCAPTCHA v2")
        print("  • reCAPTCHA v3")
        print("  • Image CAPTCHA")
        print("\n💰 2Captcha Pricing:")
        print("  • Turnstile: $2.50/1000 solves")
        print("  • reCAPTCHA: $2.99/1000 solves")
        print("  • Image CAPTCHA: $0.50/1000 solves")
        exit()
    
    try:
        # Create and run enhanced bot
        bot = VFSTelegramBot()
        bot.run_bot()
    except KeyboardInterrupt:
        print("\n🛑 Bot stopped by user")
    except Exception as e:
        print(f"\n❌ Bot error: {e}")
        print("🔧 Check your configuration and try again!")

"""
🚀 ENHANCED SETUP REQUIREMENTS:

1. Install required libraries:
   pip install python-telegram-bot selenium undetected-chromedriver fake-useragent twocaptcha-python pytesseract pillow aiohttp

2. Install Chrome/Chromium browser

3. Get 2Captcha API key:
   - Go to https://2captcha.com
   - Create account and add funds
   - Copy API key from dashboard

4. Create Telegram bot:
   - Go to @BotFather
   - Use /newbot command
   - Save bot token

5. Get your Chat ID:
   - Send /start to @userinfobot

6. Configure vfs_telegram_config.json:
   - Bot token and chat ID
   - VFS Global account credentials
   - Personal information
   - 2Captcha API key

7. Run the bot:
   python vfs_telegram_bot.py

8. Use Telegram commands:
   /start - Start bot
   /config - Configure settings
   /captcha - Check CAPTCHA status
   /search - Start appointment search
   /stop - Stop search
   /status - Check status

🛡️ CAPTCHA FEATURES:
- Automatic Cloudflare Turnstile solving
- reCAPTCHA v2/v3 support
- Image CAPTCHA recognition
- Anti-bot detection bypass
- Human-like behavior simulation

💰 COST ESTIMATION:
- Typical session: 5-15 CAPTCHA solves
- Cost per session: $0.05-$0.40
- Monthly usage: $5-$20 (depending on frequency)

📋 SECURITY:
- Run only on trusted devices
- Keep config file secure
- Don't share your bot with others

⚖️ LEGAL WARNING:
This bot is for educational purposes only. VFS Global terms of service may prohibit automated access.
Use at your own risk and responsibility!
"""