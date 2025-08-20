def handle_2fa_in_tab(self, driver, tab_number):
        """Edge sekmesinde 2FA kod girişini yönet"""
        try:
            logger.info(f"Sekme {tab_number}: 2FA kodu giriliyor...")
            
            # SMS kod alanını bul
            code_selectors = [
                "input[name*='code']",
                "input[id*='code']",
                "input[name*='verification']",
                "input[id*='verification']",
                "input[name*='otp']",
                "input[id*='otp']",
                "input[placeholder*='code' i]",
                "input[placeholder*='verification' i]",
                "input[placeholder*='OTP' i]",
                "input[placeholder*='SMS' i]",
                "input[type='text'][maxlength='6']",
                "input[type='text'][maxlength='4']",
                "input[type='text'][maxlength='5']",
                "input[type='number'][maxlength='6']",
                "input[type='number'][maxlength='4']",
                "input[type='number'][maxlength='5']",
                "input[type='number']",
                "#verificationCode",
                "#verification_code",
                "#smsCode",
                "#sms_code",
                "#otpCode",
                "#otp_code",
                "#code",
                ".verification-input",
                ".sms-input",
                ".otp-input"
            ]
            
            code_field = None
            wait = WebDriverWait(driver, 30)
            
            for selector in code_selectors:
                try:
                    code_field = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                    if code_field.is_displayed():
                        logger.info(f"Sekme {tab_number}: SMS kod alanı bulundu: {selector}")
                        break
                except TimeoutException:
                    continue
            
            if not code_field:
                logger.error(f"Sekme {tab_number}: SMS kod alanı bulunamadı")
                return False
            
            # SMS kodunu al
            verification_code = self.get_sms_code(tab_number)
            
            if not verification_code:
                logger.error(f"Sekme {tab_number}: SMS kodu alınamadı")
                return False
            
            # Alanı temizle ve yavaş yavaş yaz
            code_field.clear()
            time.sleep(1)
            
            # Tek tek karakter gir
            for char in verification_code:
                code_field.send_keys(char)
                time.sleep(random.uniform(0.1, 0.3))
            
            logger.info(f"Sekme {tab_number}: Doğrulama kodu girildi: {verification_code}")
            
            # 2FA sonrası potansiyel Turnstile kontrolü
            self.handle_captcha_and_turnstile(driver, WebDriverWait(driver, 10))
            
            # Doğrula butonuna tıkla
            verify_selectors = [
                "button:contains('Verify')",
                "button:contains('Doğrula')",
                "button:contains('Submit')",
                "button:contains('Onayla')",
                "button[type='submit']",
                "#btnVerify",
                ".verify-btn",
                ".btn-verify"
            ]
            
            verify_button = None
            for selector in verify_selectors:
                try:
                    if ":contains(" in selector:
                        text_part = selector.split(':contains(')[1].split(')')[0].strip("'")
                        verify_button = driver.find_element(By.XPATH, f"//button[contains(text(), '{text_part}')]")
                    else:
                        verify_button = driver.find_element(By.CSS_SELECTOR, selector)
                    
                    if verify_button.is_displayed() and verify_button.is_enabled():
                        break
                except NoSuchElementException:
                    continue
            
            if verify_button:
                driver.execute_script("arguments[0].scrollIntoView(true);", verify_button)
                time.sleep(1)
                verify_button.click()
                logger.info(f"Sekme {tab_number}: Doğrulama butonuna tıklandı")
                time.sleep(3)
            
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} 2FA işlemi sırasında hata: {e}")
            return False
    
    def get_sms_code(self, tab_number=None):
        """SMS API'den kodu al veya manuel gir"""
        try:
            if not self.sms_api_config:
                # Manuel giriş
                tab_info = f" (Sekme {tab_number})" if tab_number else ""
                logger.info(f"SMS kodu manuel olarak girilmesi bekleniyor{tab_info}...")
                
                if tab_number and tab_number <= len(self.all_personal_info):
                    person_name = self.all_personal_info[tab_number-1].get('first_name', f'Kişi {tab_number}')
                    person_email = self.all_personal_info[tab_number-1].get('email', 'Unknown')
                    prompt = f"SMS kodunu girin - Sekme {tab_number} ({person_name} - {person_email}): "
                else:
                    prompt = "SMS kodunu girin: "
                
                while True:
                    code = input(prompt).strip()
                    if code and code.isdigit() and len(code) >= 4:
                        return code
                    print("Geçersiz kod! En az 4 haneli sayı giriniz.")
            
            # API üzerinden al
            api_url = self.sms_api_config.get('url')
            api_key = self.sms_api_config.get('api_key')
            phone_number = self.sms_api_config.get('phone_number')
            
            if not all([api_url, api_key, phone_number]):
                logger.error("SMS API konfigürasyonu eksik")
                return self.get_sms_code()  # Manuel girişe geri dön
            
            logger.info(f"Sekme {tab_number}: SMS kodu API'den alınmaya çalışılıyor... (Tel: {phone_number})")
            
            # API çağrısı için birkaç deneme yap
            max_attempts = 3
            for attempt in range(max_attempts):
                try:
                    headers = {
                        'Authorization': f'Bearer {api_key}',
                        'Content-Type': 'application/json'
                    }
                    params = {'phone': phone_number, 'limit': 1}
                    
                    response = requests.get(api_url, headers=headers, params=params, timeout=15)
                    
                    if response.status_code == 200:
                        data = response.json()
                        messages = data.get('messages', [])
                        
                        if messages:
                            sms_text = messages[0].get('text', '')
                            # Koddan sadece sayıları çıkar
                            code_match = re.search(r'\b\d{4,6}\b', sms_text)
                            if code_match:
                                code = code_match.group()
                                logger.info(f"Sekme {tab_number}: SMS kodu API'den alındı: {code}")
                                return code
                    
                    if attempt < max_attempts - 1:
                        logger.info(f"Deneme {attempt + 1} başarısız, {5} saniye bekleniyor...")
                        time.sleep(5)
                        
                except requests.RequestException as e:
                    logger.warning(f"Sekme {tab_number} API çağrısı başarısız (deneme {attempt + 1}): {e}")
                    if attempt < max_attempts - 1:
                        time.sleep(5)
            
            # API başarısızsa manuel giriş
            logger.warning(f"SMS kodu API'den alınamadı, manuel girişe geçiliyor...")
            return self.get_sms_code()  # Recursive call for manual input
            
        except Exception as e:
            logger.error(f"SMS kodu alınırken hata: {e}")
            return self.get_sms_code()  # Fallback to manual input
    
    def check_login_success_in_tab(self, driver, tab_number):
        """Sekmede başarılı giriş kontrolü"""
        try:
            # Dashboard veya ana sayfa yüklendiğini kontrol et
            success_indicators = [
                "//div[contains(@class, 'dashboard')]",
                "//h1[contains(text(), 'Dashboard')]",
                "//div[contains(@class, 'welcome')]",
                "//a[contains(@href, 'logout')]",
                "//button[contains(text(), 'Logout')]",
                "//a[contains(text(), 'Çıkış')]",
                "//div[contains(@class, 'user-menu')]",
                "//span[contains(@class, 'user-name')]"
            ]
            
            wait = WebDriverWait(driver, 15)
            for indicator in success_indicators:
                try:
                    element = wait.until(EC.presence_of_element_located((By.XPATH, indicator)))
                    if element.is_displayed():
                        logger.info(f"Sekme {tab_number}: Başarılı giriş yapıldı!")
                        return True
                except TimeoutException:
                    continue
            
            # URL kontrolü
            current_url = driver.current_url.lower()
            success_urls = ["dashboard", "home", "appointment", "booking", "profile"]
            
            if any(url in current_url for url in success_urls):
                logger.info(f"Sekme {tab_number}: URL bazlı başarılı giriş tespit edildi! ({current_url})")
                return True
            
            # Hata mesajı kontrolü
            error_selectors = [
                ".error",
                ".alert-danger",
                ".invalid-feedback",
                "[class*='error']",
                "[class*='invalid']"
            ]
            
            for selector in error_selectors:
                try:
                    error_elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in error_elements:
                        if element.is_displayed() and element.text.strip():
                            logger.warning(f"Sekme {tab_number}: Hata mesajı: {element.text}")
                            return False
                except:
                    continue
            
            logger.warning(f"Sekme {tab_number}: Giriş durumu belirsiz - {current_url}")
            return False
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} başarı kontrolü sırasında hata: {e}")
            return False
    
    def continue_appointment_process_in_tab(self, driver, wait, person_info, tab_number):
        """Sekmede randevu işlemlerini devam ettir"""
        try:
            logger.info(f"Sekme {tab_number}: Randevu işlemleri başlatılıyor...")
            
            # Her adımda Turnstile kontrolü yap
            self.handle_captcha_and_turnstile(driver, wait)
            
            # Yeni Rezervasyon Başlat butonuna tıkla
            if not self.click_new_reservation_in_tab(driver, tab_number):
                logger.warning(f"Sekme {tab_number}: Yeni rezervasyon butonu bulunamadı, devam ediliyor...")
            
            time.sleep(2)
            self.handle_captcha_and_turnstile(driver, wait)
            
            # Uygulama merkezini seç
            if not self.select_application_center_in_tab(driver, tab_number):
                logger.warning(f"Sekme {tab_number}: Uygulama merkezi seçilemedi, devam ediliyor...")
            
            # Başvuru kategorisini seç
            if not self.select_visa_category_in_tab(driver, tab_number):
                logger.warning(f"Sekme {tab_number}: Vize kategorisi seçilemedi, devam ediliyor...")
            
            # Alt kategorisini seç
            if not self.select_visa_subcategory_in_tab(driver, tab_number):
                logger.warning(f"Sekme {tab_number}: Alt kategori seçilemedi, devam ediliyor...")
            
            time.sleep(2)
            self.handle_captcha_and_turnstile(driver, wait)
            
            # Devam Et butonuna tıkla
            if not self.click_continue_button_in_tab(driver, tab_number):
                logger.warning(f"Sekme {tab_number}: Devam butonu bulunamadı, devam ediliyor...")
            
            # Kişisel bilgileri doldur
            if not self.fill_personal_information_in_tab(driver, person_info, tab_number):
                logger.warning(f"Sekme {tab_number}: Kişisel bilgiler doldurulamadı, devam ediliyor...")
            
            time.sleep(2)
            self.handle_captcha_and_turnstile(driver, wait)
            
            # Final devam et butonuna tıkla
            if not self.click_continue_button_in_tab(driver, tab_number):
                logger.warning(f"Sekme {tab_number}: Final devam butonu bulunamadı")
            
            logger.info(f"Sekme {tab_number}: Randevu işlemleri tamamlandı!")
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} randevu işlemi sırasında hata: {e}")
            return False
    
    def click_new_reservation_in_tab(self, driver, tab_number):
        """Sekmede Yeni Rezervasyon Başlat butonuna tıkla"""
        try:
            logger.info(f"Sekme {tab_number}: Yeni Rezervasyon Başlat butonu aranıyor...")
            
            time.sleep(3)
            
            reservation_selectors = [
                "//button[contains(text(), 'Yeni Rezervasyon Başlat')]",
                "//a[contains(text(), 'Yeni Rezervasyon Başlat')]",
                "//button[contains(text(), 'New Reservation')]",
                "//a[contains(text(), 'New Reservation')]",
                "//button[contains(text(), 'Start New Reservation')]",
                "//a[contains(text(), 'Start New Reservation')]",
                "//button[contains(@class, 'new-reservation')]",
                "//a[contains(@class, 'new-reservation')]",
                "//button[contains(@class, 'btn-primary')]",
                "//a[contains(@class, 'btn-primary')]"
            ]
            
            wait = WebDriverWait(driver, 15)
            reservation_button = None
            
            for selector in reservation_selectors:
                try:
                    reservation_button = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                    logger.info(f"Sekme {tab_number}: Buton bulundu: {selector}")
                    break
                except TimeoutException:
                    continue
            
            if not reservation_button:
                logger.error(f"Sekme {tab_number}: Yeni Rezervasyon Başlat butonu bulunamadı")
                return False
            
            driver.execute_script("arguments[0].scrollIntoView(true);", reservation_button)
            time.sleep(1)
            reservation_button.click()
            logger.info(f"Sekme {tab_number}: Yeni Rezervasyon Başlat butonuna tıklandı")
            time.sleep(5)
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} yeni rezervasyon butonuna tıklanırken hata: {e}")
            return False
    
    def select_application_center_in_tab(self, driver, tab_number):
        """Sekmede uygulama merkezi seç"""
        try:
            logger.info(f"Sekme {tab_number}: Uygulama merkezi seçiliyor...")
            time.sleep(3)
            
            dropdown_selectors = [
                "select[name*='center']",
                "select[id*='center']",
                "select[name*='location']",
                "select[id*='location']",
                "select[name*='office']",
                "select[id*='office']"
            ]
            
            dropdown = None
            for selector in dropdown_selectors:
                try:
                    dropdown = driver.find_element(By.CSS_SELECTOR, selector)
                    if dropdown.is_displayed():
                        break
                except NoSuchElementException:
                    continue
            
            if not dropdown:
                logger.warning(f"Sekme {tab_number}: Uygulama merkezi dropdown'ı bulunamadı")
                return True
            
            driver.execute_script("arguments[0].scrollIntoView(true);", dropdown)
            time.sleep(1)
            dropdown.click()
            time.sleep(2)
            
            option_selectors = [
                "//option[contains(text(), 'CONSULATE GENERAL BULGARIA ISTANBUL')]",
                "//option[contains(text(), 'BULGARIA ISTANBUL')]",
                "//option[contains(text(), 'ISTANBUL')]",
                "//option[contains(text(), 'İSTANBUL')]"
            ]
            
            option = None
            for selector in option_selectors:
                try:
                    option = driver.find_element(By.XPATH, selector)
                    break
                except NoSuchElementException:
                    continue
            
            if option:
                option.click()
                logger.info(f"Sekme {tab_number}: CONSULATE GENERAL BULGARIA ISTANBUL seçildi")
            else:
                logger.warning(f"Sekme {tab_number}: İstanbul seçeneği bulunamadı")
            
            time.sleep(2)
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} uygulama merkezi seçilirken hata: {e}")
            return False
    
    def select_visa_category_in_tab(self, driver, tab_number):
        """Sekmede başvuru kategorisi seç"""
        try:
            logger.info(f"Sekme {tab_number}: Başvuru kategorisi seçiliyor...")
            time.sleep(3)
            
            category_dropdown_selectors = [
                "select[name*='category']",
                "select[id*='category']",
                "select[name*='visa']",
                "select[id*='visa']",
                "select[name*='type']",
                "select[id*='type']"
            ]
            
            category_dropdown = None
            for selector in category_dropdown_selectors:
                try:
                    category_dropdown = driver.find_element(By.CSS_SELECTOR, selector)
                    if category_dropdown.is_displayed():
                        break
                except NoSuchElementException:
                    continue
            
            if not category_dropdown:
                logger.warning(f"Sekme {tab_number}: Başvuru kategorisi dropdown'ı bulunamadı")
                return True
            
            driver.execute_script("arguments[0].scrollIntoView(true);", category_dropdown)
            time.sleep(1)
            category_dropdown.click()
            time.sleep(2)
            
            visa_option_selectors = [
                "//option[contains(text(), 'D Visa')]",
                "//option[contains(text(), 'D-Visa')]",
                "//option[contains(text(), 'D VISA')]",
                "//option[contains(text(), 'Type D')]"
            ]
            
            visa_option = None
            for selector in visa_option_selectors:
                try:
                    visa_option = driver.find_element(By.XPATH, selector)
                    break
                except NoSuchElementException:
                    continue
            
            if visa_option:
                visa_option.click()
                logger.info(f"Sekme {tab_number}: D Visa seçildi")
            else:
                logger.warning(f"Sekme {tab_number}: D Visa seçeneği bulunamadı")
            
            time.sleep(2)
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} başvuru kategorisi seçilirken hata: {e}")
            return False
    
    def select_visa_subcategory_in_tab(self, driver, tab_number):
        """Sekmede alt kategori seç"""
        try:
            logger.info(f"Sekme {tab_number}: Alt kategori seçiliyor...")
            time.sleep(3)
            
            subcategory_dropdown_selectors = [
                "select[name*='subcategory']",
                "select[id*='subcategory']",
                "select[name*='sub']",
                "select[id*='sub']",
                "select[name*='purpose']",
                "select[id*='purpose']"
            ]
            
            subcategory_dropdown = None
            for selector in subcategory_dropdown_selectors:
                try:
                    subcategory_dropdown = driver.find_element(By.CSS_SELECTOR, selector)
                    if subcategory_dropdown.is_displayed():
                        break
                except NoSuchElementException:
                    continue
            
            if not subcategory_dropdown:
                logger.warning(f"Sekme {tab_number}: Alt kategori dropdown'ı bulunamadı")
                return True
            
            driver.execute_script("arguments[0].scrollIntoView(true);", subcategory_dropdown)
            time.sleep(1)
            subcategory_dropdown.click()
            time.sleep(2)
            
            dvisa_option_selectors = [
                "//option[contains(text(), 'D-VISA')]",
                "//option[contains(text(), 'D VISA')]",
                "//option[text()='D-VISA']",
                "//option[contains(text(), 'Long Term')]"
            ]
            
            dvisa_option = None
            for selector in dvisa_option_selectors:
                try:
                    dvisa_option = driver.find_element(By.XPATH, selector)
                    break
                except NoSuchElementException:
                    continue
            
            if dvisa_option:
                dvisa_option.click()
                logger.info(f"Sekme {tab_number}: D-VISA seçildi")
            else:
                logger.warning(f"Sekme {tab_number}: D-VISA seçeneği bulunamadı")
            
            time.sleep(2)
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} alt kategori seçilirken hata: {e}")
            return False
    
    def click_continue_button_in_tab(self, driver, tab_number):
        """Sekmede Devam Et butonuna tıkla"""
        try:
            logger.info(f"Sekme {tab_number}: Devam Et butonu aranıyor...")
            time.sleep(3)
            
            continue_button_selectors = [
                "//button[contains(text(), 'Devam Et')]",
                "//button[contains(text(), 'Continue')]",
                "//button[contains(text(), 'Next')]",
                "//button[contains(text(), 'İleri')]",
                "//button[@type='submit']",
                "//input[@type='submit']",
                "//button[contains(@class, 'btn-primary')]",
                "//button[contains(@class, 'continue')]"
            ]
            
            continue_button = None
            wait = WebDriverWait(driver, 15)
            
            for selector in continue_button_selectors:
                try:
                    continue_button = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                    break
                except TimeoutException:
                    continue
            
            if not continue_button:
                logger.warning(f"Sekme {tab_number}: Devam Et butonu bulunamadı")
                return True  # Continue anyway
            
            driver.execute_script("arguments[0].scrollIntoView(true);", continue_button)
            time.sleep(1)
            continue_button.click()
            logger.info(f"Sekme {tab_number}: Devam Et butonuna tıklandı")
            time.sleep(5)
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} devam et butonuna tıklanırken hata: {e}")
            return False
    
    def fill_personal_information_in_tab(self, driver, person_info, tab_number):
        """Sekmede kişisel bilgileri doldur"""
        try:
            logger.info(f"Sekme {tab_number}: Kişisel bilgiler dolduruluyor...")
            time.sleep(3)
            
            # İsim alanını doldur
            self._fill_field_in_tab(driver, "first_name", person_info.get('first_name', ''), [
                "input[name*='first'][name*='name']",
                "input[id*='first'][id*='name']",
                "input[placeholder*='İsim']",
                "input[placeholder*='Ad']",
                "input[name='firstName']",
                "input[id='firstName']"
            ])
            
            # Soyisim alanını doldur
            self._fill_field_in_tab(driver, "last_name", person_info.get('last_name', ''), [
                "input[name*='last'][name*='name']",
                "input[id*='last'][id*='name']",
                "input[placeholder*='Soyisim']",
                "input[placeholder*='Soyadı']",
                "input[name='surname']",
                "input[name='lastName']",
                "input[id='lastName']"
            ])
            
            # Doğum tarihi alanını doldur
            birth_date = person_info.get('birth_date', '')
            if birth_date:
                self._fill_date_field_in_tab(driver, "birth_date", birth_date, [
                    "input[name*='birth'][name*='date']",
                    "input[id*='birth'][id*='date']",
                    "input[placeholder*='Doğum'][placeholder*='Tarihi']",
                    "input[name='birthDate']",
                    "input[type='date']"
                ])
            
            # Pasaport numarası alanını doldur
            self._fill_field_in_tab(driver, "passport_number", person_info.get('passport_number', ''), [
                "input[name*='passport'][name*='number']",
                "input[id*='passport'][id*='number']",
                "input[placeholder*='Pasaport'][placeholder*='Numarası']",
                "input[name='passportNumber']"
            ])
            
            # Pasaport bitiş tarihi alanını doldur
            passport_expiry = person_info.get('passport_expiry_date', '')
            if passport_expiry:
                self._fill_date_field_in_tab(driver, "passport_expiry", passport_expiry, [
                    "input[name*='passport'][name*='expiry']",
                    "input[id*='passport'][id*='expiry']",
                    "input[placeholder*='Pasaport'][placeholder*='Bitiş']",
                    "input[name='passportExpiry']"
                ])
            
            # Telefon numarası alanını doldur
            self._fill_field_in_tab(driver, "phone", person_info.get('phone', ''), [
                "input[name*='phone']",
                "input[id*='phone']",
                "input[name*='telefon']",
                "input[placeholder*='Telefon']",
                "input[type='tel']"
            ])
            
            # Email alanını doldur (confirmation için)
            email = person_info.get('email', '')
            if email:
                self._fill_field_in_tab(driver, "email_confirm", email, [
                    "input[name*='email'][name*='confirm']",
                    "input[id*='email'][id*='confirm']",
                    "input[placeholder*='E-mail'][placeholder*='Onayla']",
                    "input[placeholder*='Email'][placeholder*='Confirm']"
                ])
            
            # Uyruk seçimi
            self._select_dropdown_in_tab(driver, "nationality", "Türkiye", [
                "select[name*='nationality']",
                "select[id*='nationality']",
                "select[name*='uyruk']",
                "select[id*='uyruk']"
            ], [
                "//option[contains(text(), 'Türkiye')]",
                "//option[contains(text(), 'Turkey')]",
                "//option[text()='Türkiye']",
                "//option[contains(text(), 'Turkish')]"
            ])
            
            logger.info(f"Sekme {tab_number}: Kişisel bilgiler başarıyla dolduruldu")
            return True
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} kişisel bilgileri doldurulurken hata: {e}")
            return False
    
    def _fill_field_in_tab(self, driver, field_name, value, selectors):
        """Sekmede alan doldurma fonksiyonu"""
        if not value:
            logger.debug(f"{field_name} değeri boş, atlanıyor")
            return True
            
        try:
            field = None
            for selector in selectors:
                try:
                    field = driver.find_element(By.CSS_SELECTOR, selector)
                    if field.is_displayed():
                        break
                except NoSuchElementException:
                    continue
            
            if not field:
                logger.debug(f"{field_name} alanı bulunamadı")
                return True
            
            # Alan görünür olana kadar scroll yap
            driver.execute_script("arguments[0].scrollIntoView(true);", field)
            time.sleep(0.5)
            
            field.clear()
            time.sleep(0.3)
            
            # İnsan gibi yaz
            for char in str(value):
                field.send_keys(char)
                time.sleep(random.uniform(0.05, 0.12))
            
            logger.debug(f"{field_name} alanı dolduruldu: {value}")
            return True
            
        except Exception as e:
            logger.error(f"{field_name} alanı doldurulurken hata: {e}")
            return False
    
    def _fill_date_field_in_tab(self, driver, field_name, date_value, selectors):
        """Sekmede tarih alanı doldurma fonksiyonu"""
        if not date_value:
            logger.debug(f"{field_name} tarihi boş, atlanıyor")
            return True
            
        try:
            field = None
            for selector in selectors:
                try:
                    field = driver.find_element(By.CSS_SELECTOR, selector)
                    if field.is_displayed():
                        break
                except NoSuchElementException:
                    continue
            
            if not field:
                logger.debug(f"{field_name} tarih alanı bulunamadı")
                return True
            
            # Alan görünür olana kadar scroll yap
            driver.execute_script("arguments[0].scrollIntoView(true);", field)
            time.sleep(0.5)
            
            # Tarih formatını kontrol et ve dönüştür
            formatted_date = self._format_date(date_value)
            
            field.clear()
            time.sleep(0.3)
            field.send_keys(formatted_date)
            
            logger.debug(f"{field_name} tarihi dolduruldu: {formatted_date}")
            return True
            
        except Exception as e:
            logger.error(f"{field_name} tarihi doldurulurken hata: {e}")
            return False
    
    def _select_dropdown_in_tab(self, driver, field_name, value, dropdown_selectors, option_selectors):
        """Sekmede dropdown seçim fonksiyonu"""
        try:
            dropdown = None
            for selector in dropdown_selectors:
                try:
                    dropdown = driver.find_element(By.CSS_SELECTOR, selector)
                    if dropdown.is_displayed():
                        break
                except NoSuchElementException:
                    continue
            
            if not dropdown:
                logger.debug(f"{field_name} dropdown'ı bulunamadı")
                return True
            
            # Dropdown'a scroll yap
            driver.execute_script("arguments[0].scrollIntoView(true);", dropdown)
            time.sleep(0.5)
            
            # Dropdown'ı aç
            dropdown.click()
            time.sleep(1)
            
            # Option'ı seç
            option = None
            for selector in option_selectors:
                try:
                    option = driver.find_element(By.XPATH, selector)
                    break
                except NoSuchElementException:
                    continue
            
            if not option:
                logger.debug(f"{field_name} için {value} seçeneği bulunamadı")
                return True
            
            option.click()
            logger.debug(f"{field_name} seçildi: {value}")
            time.sleep(0.5)
            return True
            
        except Exception as e:
            logger.error(f"{field_name} seçilirken hata: {e}")
            return False
    
    def _format_date(self, date_string):
        """Tarih formatını düzenle"""
        try:
            # Farklı tarih formatlarını destekle
            formats = [
                "%d/%m/%Y",    # 01/01/1990
                "%d.%m.%Y",    # 01.01.1990
                "%d-%m-%Y",    # 01-01-1990
                "%Y-%m-%d",    # 1990-01-01
                "%m/%d/%Y"     # 01/01/1990 (US format)
            ]
            
            for fmt in formats:
                try:
                    date_obj = datetime.strptime(date_string, fmt)
                    # DD/MM/YYYY formatında döndür
                    return date_obj.strftime("%d/%m/%Y")
                except ValueError:
                    continue
            
            # Hiçbir format uymazsa orijinal string'i döndür
            logger.warning(f"Tarih formatı tanınmadı: {date_string}")
            return date_string
            
        except Exception as e:
            logger.error(f"Tarih formatlanırken hata: {e}")
            return date_string

def validate_configuration():
    """Konfigürasyon doğrulaması"""
    errors = []
    
    # Kişi bilgilerini kontrol et
    if not ALL_PERSONAL_INFO:
        errors.append("Kişi bilgileri tanımlanmamış")
    
    for i, person in enumerate(ALL_PERSONAL_INFO):
        required_fields = ['first_name', 'last_name', 'email', 'password']
        for field in required_fields:
            if not person.get(field):
                errors.append(f"Kişi {i+1}: {field} alanı eksik")
        
        # Email formatı kontrolü
        email = person.get('email', '')
        if email and '@' not in email:
            errors.append(f"Kişi {i+1}: Geçersiz email formatı - {email}")
    
    # CAPTCHA API key kontrolü
    if CAPTCHA_API_KEY and CAPTCHA_API_KEY != "YOUR_2CAPTCHA_API_KEY_HERE":
        if not TWOCAPTCHA_AVAILABLE:
            errors.append("2Captcha kütüphanesi yüklü değil: pip install twocaptcha-python")
    
    if errors:
        for error in errors:
            print(f"❌ {error}")
        return False
    
    return True

def show_startup_info():
    """Başlangıç bilgilerini göster"""
    print("🚀 VFS Global Otomasyonu Başlatılıyor...")
    print("🛡️ Cloudflare Turnstile ve CAPTCHA desteği aktif!")
    print("📱 3 farklı Edge sekmesi GIZLI MODDA açılacak")
    print("=" * 80)
    
    # API key durumu
    if CAPTCHA_API_KEY == "YOUR_2CAPTCHA_API_KEY_HERE":
        print("⚠️ UYARI: 2Captcha API key'i ayarlanmamış!")
        print("💡 2captcha.com'dan API key alıp CAPTCHA_API_KEY değişkenine ekleyin")
        print("📝 Turnstile ve diğer CAPTCHA'lar manuel çözülecek")
    else:
        print(f"✅ 2Captcha API Key: {CAPTCHA_API_KEY[:10]}...")
        print("🛡️ Otomatik CAPTCHA çözümü aktif!")
    
    print("\n🔧 Desteklenen CAPTCHA türleri:")
    print("  • Cloudflare Turnstile ($2.50/1000)")
    print("  • reCAPTCHA v2 ($2.99/1000)")
    print("  • reCAPTCHA v3 ($2.99/1000)")
    print("  • Görsel CAPTCHA ($0.50/1000)")
    
    print("\n📝 Kişi bilgileri:")
    for i, person in enumerate(ALL_PERSONAL_INFO, 1):
        print(f"  {i}. {person['first_name']} {person['last_name']} - {person['email']}")
    
    print("\n🕒 SMS ayarları:")
    if SMS_API_CONFIG and SMS_API_CONFIG.get('phone_number'):
        print(f"  📞 Telefon: {SMS_API_CONFIG['phone_number']}")
        print(f"  🔑 API: {SMS_API_CONFIG.get('api_key', 'YOK')[:10]}...")
    else:
        print("  📝 Manuel SMS kod girişi")

def show_legal_warning():
    """Yasal uyarıları göster"""
    print("\n" + "=" * 80)
    print("⚠️  YASAL UYARI:")
    print("   • Bu script sadece eğitim amaçlıdır")
    print("   • VFS Global kullanım şartlarını ihlal edebilir")
    print("   • Kullanım sorumluluğu tamamen size aittir")
    print("   • IP yasaklanması riski vardır")
    print("   • CAPTCHA çözümü için ücret ödenebilir")
    print("   • Kişisel verilerinizi güvende tutun")
    print("=" * 80)

def get_user_confirmation():
    """Kullanıcı onayı al"""
    try:
        while True:
            onay = input("\nDevam etmek istiyor musunuz? (E/h): ").strip().lower()
            if onay in ['e', 'evet', 'y', 'yes']:
                return True
            elif onay in ['h', 'hayır', 'n', 'no']:
                return False
            else:
                print("Lütfen 'E' (Evet) veya 'H' (Hayır) giriniz.")
    except KeyboardInterrupt:
        print("\n❌ İşlem kullanıcı tarafından iptal edildi.")
        return False

def main():
    """Ana fonksiyon - 3 farklı kişinin bilgileriyle Edge sekmelerini aç"""
    try:
        # Başlangıç bilgilerini göster
        show_startup_info()
        
        # Konfigürasyon doğrulaması
        if not validate_configuration():
            print("\n❌ Konfigürasyon hatası! Lütfen ayarları kontrol edin.")
            return False
        
        # Yasal uyarıları göster
        show_legal_warning()
        
        # Kullanıcı onayı al
        if not get_user_confirmation():
            print("❌ İşlem iptal edildi.")
            return False
        
        print("\n🚀 Otomasyon başlatılıyor...")
        print("⏳ Edge tarayıcıları açılıyor...")
        
        # Otomasyonu çalıştır
        automation = VFSAutomation(ALL_PERSONAL_INFO, SMS_API_CONFIG, CAPTCHA_API_KEY)
        automation.open_multiple_edge_login_tabs()
        
        print("✅ Tüm Edge sekmeleri açıldı ve işlemler tamamlandı!")
        return True
        
    except KeyboardInterrupt:
        print("\n🛑 Program kullanıcı tarafından durduruldu.")
        return False
    except Exception as e:
        logger.error(f"Program hatası: {e}")
        print(f"\n❌ Beklenmeyen hata: {e}")
        print("🔧 Lütfen ayarlarınızı kontrol edin ve tekrar deneyin.")
        return False

# KONFIGÜRASYON BÖLÜMÜ - BURADAN DÜZENLEYIN
# ===========================================

# 3 farklı kişinin bilgileri
ALL_PERSONAL_INFO = [
    {
        'first_name': 'Mehmet',
        'last_name': 'Demir',
        'birth_date': '15/03/1985',
        'passport_number': 'U87654321',
        'passport_expiry_date': '15/03/2035',
        'phone': '+905559876543',
        'email': 'mehmet@example.com',
        'password': 'MehmetPassword123'
    },
    {
        'first_name': 'Fatma',
        'last_name': 'Kaya',
        'birth_date': '20/08/1992',
        'passport_number': 'U11223344',
        'passport_expiry_date': '20/08/2032',
        'phone': '+905551122334',
        'email': 'fatma@example.com',
        'password': 'FatmaPassword456'
    },
    {
        'first_name': 'Ali',
        'last_name': 'Özkan',
        'birth_date': '10/12/1988',
        'passport_number': 'U55667788',
        'passport_expiry_date': '10/12/2038',
        'phone': '+905555566778',
        'email': 'ali@example.com',
        'password': 'AliPassword789'
    }
]

# SMS API konfigürasyonu (opsiyonel - None yaparsanız manuel giriş)
SMS_API_CONFIG = {
    'url': 'https://api.sms-provider.com/messages',
    'api_key': 'Q4FFB6N88RF14HCR7A524PF4',
    'phone_number': '+9055511905722'
}

# SMS kullanmıyorsanız aşağıdaki satırı aktif edin:
# SMS_API_CONFIG = None

# 2Captcha API key for Turnstile and other CAPTCHA solving
# 2captcha.com'dan alın ve aşağıya yapıştırın
CAPTCHA_API_KEY = "YOUR_2CAPTCHA_API_KEY_HERE"

# KONFIGÜRASYON SONU
# ==================

if __name__ == "__main__":
    try:
        success = main()
        if success:
            print("\n🎉 Program başarıyla tamamlandı!")
        else:
            print("\n⚠️ Program tamamlanamadı.")
    except Exception as e:
        logger.error(f"Ana program hatası: {e}")
        print(f"\n💥 Kritik hata: {e}")
    finally:
        print("\n📝 Program sonlandırıldı.")
        print("🔒 Tarayıcıları kapatmayı unutmayın!")

"""
🚀 GELIŞMIŞ VFS AUTOMATION KULLANIM KILAVUZU

📋 HIZLI BAŞLANGIÇ:
1. Bu dosyayı kaydedin (örn: vfs_automation.py)
2. Terminal açın: python vfs_automation.py
3. Kişisel bilgilerinizi ALL_PERSONAL_INFO'da güncelleyin
4. 2Captcha API key'i ekleyin (isteğe bağlı)
5. Programı çalıştırın ve talimatları takip edin

🔧 GEREKSINIMLER:
- Python 3.8+
- pip install selenium webdriver-manager twocaptcha-python requests
- Microsoft Edge tarayıcısı
- 2Captcha hesabı (opsiyonel ama önerilen)

🛡️ CAPTCHA DESTEĞİ:
✅ Cloudflare Turnstile - Otomatik tespit ve çözüm
✅ reCAPTCHA v2/v3 - API entegrasyonu ile
✅ Görsel CAPTCHA - OCR teknolojisi ile
✅ Anti-bot bypass - Gelişmiş teknikler

💰 MALİYET TAHMİNİ:
• Tipik oturum: 5-15 CAPTCHA çözümü
• Oturum maliyeti: $0.05-$0.40
• Aylık kullanım: $5-$20 (sıklığa göre)

🔄 ÇALIŞMA AKIŞI:
1. 3 Edge penceresi gizli modda açılır
2. Her sekme farklı kişi bilgileriyle giriş yapar
3. CAPTCHA'lar otomatik çözülür (API key varsa)
4. SMS kodları manuel/otomatik girilir
5. Randevu işlemleri tamamlanır
6. Tarayıcılar açık kalır (manuel kontrol için)

⚠️ ÖNEMLİ NOTLAR:
• Her sekme 20 saniye arayla açılır
• Aynı telefon numarası tüm hesaplar için kullanılır
• CAPTCHA çözümü ücretlidir
• VFS sitesi değişirse güncelleme gerekebilir
• IP yasaklanma riski vardır

🔒 GÜVENLİK:
• Kişisel bilgilerinizi güvende tutun
• API key'lerinizi paylaşmayın
• Güvenilir ağlarda kullanın
• VPN kullanımını düşünün

📞 SORUN GİDERME:
• WebDriver hatası: Edge tarayıcısını güncelleyin
• Element bulunamadı: VFS sitesi değişmiş olabilir
• CAPTCHA hatası: API bakiyenizi kontrol edin
• SMS hatası: Telefon numarasını doğrulayın

⚖️ YASAL:
Bu araç sadece eğitim ve araştırma amaçlıdır.
VFS Global'in kullanım şartlarını kontrol edin.
Kullanım sorumluluğu tamamen size aittir.

💡 İPUÇLARI:
• İlk kullanımda küçük miktarda bakiye yükleyin
• API key'inizi test edin: balance kontrolü yapın
• Log dosyalarını kontrol edin: detaylı hata bilgisi
• Başarı oranınızı takip edin ve optimize edin

🎯 HEDEFLEr:
• %95+ CAPTCHA çözüm başarı oranı
• %90+ Login başarı oranı
• <30 saniye ortalama CAPTCHA çözüm süresi
• Minimum manuel müdahale

Son güncelleme: $(date)
Versiyon: 2.0 - Enhanced Turnstile Support
"""#!/usr/bin/env python3
"""
VFS Global Login Automation Script - Enhanced with Cloudflare Turnstile Support
Bu script 3 farklı Edge tarayıcısında VFS Global login sayfasını açar
Cloudflare Turnstile çözümü için 2captcha API entegrasyonu eklenmiştir
"""

import time
import requests
import json
import re
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.edge.service import Service as EdgeService
import logging
import threading
import subprocess
import random
import base64

# Güvenli import'lar - hata durumunda devam et
try:
    from twocaptcha import TwoCaptcha
    TWOCAPTCHA_AVAILABLE = True
except ImportError:
    TWOCAPTCHA_AVAILABLE = False
    print("⚠️ twocaptcha-python kütüphanesi bulunamadı. CAPTCHA çözümü devre dışı.")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TurnstileSolver:
    """Cloudflare Turnstile çözücü sınıfı"""
    
    def __init__(self, api_key=None):
        self.api_key = api_key
        self.solver = None
        
        if api_key and TWOCAPTCHA_AVAILABLE:
            try:
                self.solver = TwoCaptcha(api_key)
                # API key test et
                balance = self.solver.balance()
                logger.info(f"2Captcha API aktif. Bakiye: ${balance}")
            except Exception as e:
                logger.error(f"2Captcha API hatası: {e}")
                self.solver = None
        elif not TWOCAPTCHA_AVAILABLE:
            logger.warning("twocaptcha-python kütüphanesi yüklü değil")
        else:
            logger.warning("2Captcha API key bulunamadı")
    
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
            logger.warning("2Captcha solver bulunamadı, Turnstile çözülemiyor")
            return None
        
        try:
            logger.info(f"Cloudflare Turnstile çözülüyor... Site key: {site_key[:10]}...")
            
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
                logger.info("Turnstile başarıyla çözüldü!")
                return result['code']
            else:
                logger.error("Turnstile çözülemedi")
                return None
                
        except Exception as e:
            logger.error(f"Turnstile çözme hatası: {e}")
            return None
    
    def solve_recaptcha_v2(self, site_key, page_url):
        """reCAPTCHA v2 çöz"""
        if not self.solver:
            return None
        
        try:
            logger.info(f"reCAPTCHA v2 çözülüyor... Site key: {site_key[:10]}...")
            result = self.solver.recaptcha(sitekey=site_key, url=page_url)
            
            if result and result.get('code'):
                logger.info("reCAPTCHA v2 başarıyla çözüldü!")
                return result['code']
            return None
        except Exception as e:
            logger.error(f"reCAPTCHA v2 çözme hatası: {e}")
            return None
    
    def solve_image_captcha(self, image_base64):
        """Görsel CAPTCHA çöz"""
        if not self.solver:
            return None
        
        try:
            logger.info("Görsel CAPTCHA çözülüyor...")
            result = self.solver.normal(image_base64)
            
            if result and result.get('code'):
                logger.info(f"Görsel CAPTCHA çözüldü: {result['code']}")
                return result['code']
            return None
        except Exception as e:
            logger.error(f"Görsel CAPTCHA çözme hatası: {e}")
            return None
    
    def inject_turnstile_response(self, driver, token, callback_name=None):
        """
        Turnstile response'unu sayfaya enjekte et
        
        Args:
            driver: Selenium WebDriver
            token (str): Turnstile çözüm token'ı
            callback_name (str, optional): Callback fonksiyon adı
        """
        try:
            # Turnstile response input alanını bul
            turnstile_selectors = [
                "input[name='cf-turnstile-response']",
                "input[id='cf-turnstile-response']",
                "[name='cf-turnstile-response']",
                ".cf-turnstile input[type='hidden']"
            ]
            
            response_injected = False
            
            for selector in turnstile_selectors:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        # Token'ı input alanına yerleştir
                        driver.execute_script(
                            "arguments[0].value = arguments[1];",
                            element, token
                        )
                        logger.info(f"Turnstile token enjekte edildi: {selector}")
                        response_injected = True
                except Exception:
                    continue
            
            # Eğer input alanı bulunamazsa, JavaScript ile enjekte et
            if not response_injected:
                script = f"""
                // Turnstile response'unu manuel olarak ayarla
                if (window.turnstile && window.turnstile.getResponse) {{
                    // Mevcut turnstile widget'larını bul
                    const widgets = document.querySelectorAll('.cf-turnstile');
                    widgets.forEach(widget => {{
                        const widgetId = widget.getAttribute('data-widget-id');
                        if (widgetId) {{
                            window.turnstile.render(widgetId, {{
                                callback: function(token) {{
                                    console.log('Turnstile token received:', token);
                                }}
                            }});
                        }}
                    }});
                }}
                
                // Hidden input oluştur ve token'ı yerleştir
                const hiddenInput = document.createElement('input');
                hiddenInput.type = 'hidden';
                hiddenInput.name = 'cf-turnstile-response';
                hiddenInput.value = '{token}';
                document.body.appendChild(hiddenInput);
                
                // Callback'i çağır
                if (typeof {callback_name or 'turnstileCallback'} === 'function') {{
                    {callback_name or 'turnstileCallback'}('{token}');
                }}
                
                // Global değişken olarak ayarla
                window.turnstileToken = '{token}';
                """
                
                driver.execute_script(script)
                logger.info("Turnstile token JavaScript ile enjekte edildi")
            
            return True
            
        except Exception as e:
            logger.error(f"Turnstile token enjekte etme hatası: {e}")
            return False

class VFSAutomation:
    def __init__(self, all_personal_info, sms_api_config=None, captcha_api_key=None):
        self.all_personal_info = all_personal_info
        self.sms_api_config = sms_api_config
        
        # Captcha ve Turnstile çözücüsü
        self.turnstile_solver = TurnstileSolver(captcha_api_key)
        
        # Validasyon
        self._validate_config()
        
    def _validate_config(self):
        """Konfigürasyon doğrulaması"""
        if not self.all_personal_info:
            raise ValueError("Kişi bilgileri boş olamaz")
        
        required_fields = ['first_name', 'last_name', 'email', 'password']
        for i, person in enumerate(self.all_personal_info):
            for field in required_fields:
                if not person.get(field):
                    raise ValueError(f"Kişi {i+1} için {field} alanı eksik")
        
        logger.info(f"Konfigürasyon doğrulandı: {len(self.all_personal_info)} kişi")
        
    def detect_turnstile_challenge(self, driver):
        """
        Cloudflare Turnstile challenge'ını tespit et
        
        Returns:
            dict: Site key ve diğer bilgiler veya None
        """
        try:
            # Turnstile widget'larını ara
            turnstile_selectors = [
                ".cf-turnstile",
                "[data-sitekey]",
                ".cloudflare-app",
                "iframe[src*='turnstile']",
                "script[src*='turnstile']"
            ]
            
            for selector in turnstile_selectors:
                try:
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    for element in elements:
                        # Site key'i bul
                        site_key = element.get_attribute('data-sitekey')
                        
                        # Eğer bulunamazsa, parent element'leri kontrol et
                        if not site_key:
                            try:
                                parent = element.find_element(By.XPATH, "..")
                                site_key = parent.get_attribute('data-sitekey')
                            except:
                                pass
                        
                        # Script tag'lerinde site key ara
                        if not site_key and selector.startswith("script"):
                            try:
                                script_content = element.get_attribute('innerHTML') or ""
                                match = re.search(r'sitekey["\']?\s*[:=]\s*["\']([^"\']+)["\']', script_content)
                                if match:
                                    site_key = match.group(1)
                            except:
                                pass
                        
                        if site_key and len(site_key) > 10:  # Geçerli site key kontrolü
                            logger.info(f"Turnstile challenge tespit edildi! Site key: {site_key[:10]}...")
                            
                            # Action ve data parametrelerini bul
                            action = element.get_attribute('data-action')
                            data = element.get_attribute('data-cdata')
                            
                            return {
                                'site_key': site_key,
                                'action': action,
                                'data': data,
                                'element': element
                            }
                except Exception:
                    continue
            
            # JavaScript ile site key'i ara
            try:
                script_result = driver.execute_script("""
                    // Turnstile konfigürasyonunu ara
                    const scripts = document.querySelectorAll('script');
                    for (let script of scripts) {
                        if (script.innerHTML && script.innerHTML.includes('turnstile')) {
                            const content = script.innerHTML;
                            const sitekeyMatch = content.match(/sitekey["\']?\s*[:=]\s*["']([^"']+)["']/);
                            if (sitekeyMatch) {
                                return {
                                    site_key: sitekeyMatch[1],
                                    content: content
                                };
                            }
                        }
                    }
                    
                    // Window objelerini kontrol et
                    if (window.turnstile || window._turnstileOptions) {
                        return {
                            turnstile_detected: true,
                            window_turnstile: !!window.turnstile,
                            options: window._turnstileOptions
                        };
                    }
                    
                    return null;
                """)
                
                if script_result and script_result.get('site_key'):
                    logger.info(f"JavaScript ile Turnstile site key bulundu: {script_result['site_key'][:10]}...")
                    return {
                        'site_key': script_result['site_key'],
                        'action': None,
                        'data': None,
                        'element': None
                    }
                    
            except Exception as e:
                logger.debug(f"JavaScript Turnstile tarama hatası: {e}")
            
            return None
            
        except Exception as e:
            logger.error(f"Turnstile tespit hatası: {e}")
            return None
    
    def handle_captcha_and_turnstile(self, driver, wait):
        """
        Hem geleneksel CAPTCHA hem de Cloudflare Turnstile'ı işle
        
        Returns:
            bool: Başarı durumu
        """
        try:
            logger.info("CAPTCHA ve Turnstile kontrolleri yapılıyor...")
            
            # 1. Cloudflare Turnstile kontrolü
            turnstile_info = self.detect_turnstile_challenge(driver)
            if turnstile_info:
                logger.info("Cloudflare Turnstile challenge tespit edildi!")
                
                if self.turnstile_solver.solver:
                    # Turnstile'ı çöz
                    token = self.turnstile_solver.solve_turnstile(
                        site_key=turnstile_info['site_key'],
                        page_url=driver.current_url,
                        action=turnstile_info.get('action'),
                        data=turnstile_info.get('data')
                    )
                    
                    if token:
                        # Token'ı sayfaya enjekte et
                        success = self.turnstile_solver.inject_turnstile_response(driver, token)
                        if success:
                            logger.info("Turnstile başarıyla çözüldü ve enjekte edildi!")
                            time.sleep(2)
                        else:
                            logger.warning("Turnstile token enjekte edilemedi")
                    else:
                        logger.error("Turnstile çözülemedi!")
                        return False
                else:
                    logger.warning("Turnstile tespit edildi ama 2Captcha API key yok!")
                    return False
            
            # 2. reCAPTCHA kontrolü
            try:
                recaptcha_elements = driver.find_elements(By.CSS_SELECTOR, "iframe[src*='recaptcha']")
                if recaptcha_elements and self.turnstile_solver.solver:
                    logger.info("reCAPTCHA tespit edildi!")
                    
                    # Site key'i bul
                    site_key_elements = driver.find_elements(By.CSS_SELECTOR, "[data-sitekey]")
                    if site_key_elements:
                        site_key = site_key_elements[0].get_attribute("data-sitekey")
                        
                        if site_key:
                            logger.info(f"reCAPTCHA çözülüyor... Site key: {site_key[:10]}...")
                            result = self.turnstile_solver.solve_recaptcha_v2(site_key, driver.current_url)
                            
                            if result:
                                # reCAPTCHA response'unu yerleştir
                                driver.execute_script(f"""
                                    var responseElement = document.getElementById('g-recaptcha-response');
                                    if (responseElement) {{
                                        responseElement.innerHTML = '{result}';
                                        responseElement.style.display = 'block';
                                    }}
                                """)
                                logger.info("reCAPTCHA başarıyla çözüldü!")
                                time.sleep(1)
                            else:
                                logger.error("reCAPTCHA çözülemedi!")
                                return False
            except Exception as e:
                logger.debug(f"reCAPTCHA kontrol hatası: {e}")
            
            # 3. Görsel CAPTCHA kontrolü
            try:
                image_captcha_elements = driver.find_elements(By.CSS_SELECTOR, "img[src*='captcha'], img[alt*='captcha']")
                if image_captcha_elements and self.turnstile_solver.solver:
                    logger.info("Görsel CAPTCHA tespit edildi!")
                    
                    captcha_img = image_captcha_elements[0]
                    captcha_screenshot = captcha_img.screenshot_as_png
                    image_base64 = base64.b64encode(captcha_screenshot).decode()
                    
                    result = self.turnstile_solver.solve_image_captcha(image_base64)
                    if result:
                        # CAPTCHA input alanını bul ve doldur
                        captcha_inputs = driver.find_elements(By.CSS_SELECTOR, 
                            "input[name*='captcha'], input[id*='captcha'], input[placeholder*='captcha']")
                        
                        if captcha_inputs:
                            captcha_inputs[0].clear()
                            captcha_inputs[0].send_keys(result)
                            logger.info(f"Görsel CAPTCHA çözüldü: {result}")
                        else:
                            logger.warning("CAPTCHA input alanı bulunamadı")
                    else:
                        logger.error("Görsel CAPTCHA çözülemedi!")
                        return False
            except Exception as e:
                logger.debug(f"Görsel CAPTCHA kontrol hatası: {e}")
            
            logger.info("CAPTCHA/Turnstile kontrolleri tamamlandı")
            return True
            
        except Exception as e:
            logger.error(f"CAPTCHA/Turnstile işleme hatası: {e}")
            return False
    
    def open_multiple_edge_login_tabs(self):
        """3 farklı Edge sekmesi açıp VFS login sayfasından başlat"""
        try:
            logger.info("3 Edge sekmesi açılıyor ve login işlemi başlatılıyor...")
            
            # 3 farklı kişi için thread'ler oluştur
            threads = []
            for i, person_info in enumerate(self.all_personal_info, 1):
                thread = threading.Thread(
                    target=self.full_vfs_process_in_edge,
                    args=(person_info, i)
                )
                threads.append(thread)
            
            # Thread'leri başlat
            for i, thread in enumerate(threads):
                thread.start()
                if i < len(threads) - 1:  # Son sekme için bekleme
                    time.sleep(20)  # Sekmeleri 20 saniye arayla aç
            
            # Tüm thread'lerin bitmesini bekle
            for thread in threads:
                thread.join()
            
            logger.info("Tüm Edge sekmeleri açıldı ve işlemler tamamlandı")
            
        except Exception as e:
            logger.error(f"Edge sekmeleri açılırken hata: {e}")
    
    def full_vfs_process_in_edge(self, person_info, tab_number):
        """Tek bir Edge sekmesinde tam VFS işlemini yap"""
        edge_driver = None
        try:
            logger.info(f"Sekme {tab_number} için Edge GIZLI MODDA açılıyor...")
            
            # Edge driver seçenekleri
            edge_options = EdgeOptions()
            edge_options.add_argument('--inprivate')
            edge_options.add_argument('--no-sandbox')
            edge_options.add_argument('--disable-dev-shm-usage')
            edge_options.add_argument('--disable-blink-features=AutomationControlled')
            edge_options.add_argument('--disable-web-security')
            edge_options.add_argument('--allow-running-insecure-content')
            edge_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            edge_options.add_experimental_option('useAutomationExtension', False)
            
            # Rastgele user agent
            user_agents = [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0"
            ]
            edge_options.add_argument(f'--user-agent={random.choice(user_agents)}')
            
            # Edge driver'ı başlat
            edge_service = EdgeService(EdgeChromiumDriverManager().install())
            edge_driver = webdriver.Edge(service=edge_service, options=edge_options)
            
            # Anti-detection script
            edge_driver.execute_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                Object.defineProperty(navigator, 'languages', {get: () => ['tr-TR', 'tr', 'en-US', 'en']});
                window.chrome = {runtime: {}};
            """)
            
            edge_wait = WebDriverWait(edge_driver, 30)
            
            # VFS Login sayfasına git
            logger.info(f"Sekme {tab_number}: VFS Global login sayfasına gidiliyor...")
            edge_driver.get("https://visa.vfsglobal.com/tur/tr/bgr/login")
            time.sleep(random.uniform(3, 5))
            
            # CAPTCHA ve Turnstile kontrolü
            if not self.handle_captcha_and_turnstile(edge_driver, edge_wait):
                logger.warning(f"Sekme {tab_number}: CAPTCHA/Turnstile çözülemedi, devam ediliyor...")
            
            # Login işlemini yap
            if self.perform_login_in_tab(edge_driver, edge_wait, person_info, tab_number):
                logger.info(f"Sekme {tab_number}: Login başarılı!")
                
                # Randevu işlemlerini devam ettir
                if self.continue_appointment_process_in_tab(edge_driver, edge_wait, person_info, tab_number):
                    logger.info(f"Sekme {tab_number}: Randevu işlemi tamamlandı!")
                else:
                    logger.error(f"Sekme {tab_number}: Randevu işlemi başarısız!")
            else:
                logger.error(f"Sekme {tab_number}: Login başarısız!")
            
            # Tarayıcıyı açık bırak
            input(f"Sekme {tab_number} ({person_info.get('first_name', 'Unknown')}) tamamlandı. Kapatmak için Enter'a basın...")
            
        except WebDriverException as e:
            logger.error(f"Sekme {tab_number} WebDriver hatası: {e}")
        except Exception as e:
            logger.error(f"Sekme {tab_number} işlenirken hata: {e}")
        finally:
            if edge_driver:
                try:
                    edge_driver.quit()
                except:
                    pass
    
    def perform_login_in_tab(self, driver, wait, person_info, tab_number):
        """Edge sekmesinde login işlemini gerçekleştir"""
        try:
            logger.info(f"Sekme {tab_number}: Kullanıcı bilgileri dolduruluyor...")
            
            # Email alanını bul ve doldur
            email = person_info.get('email', '')
            if not email:
                logger.error(f"Sekme {tab_number}: Email bilgisi eksik!")
                return False
            
            email_selectors = [
                "input[type='email']",
                "input[name='email']", 
                "input[id*='email']",
                "input[placeholder*='email' i]",
                "#Email",
                "#email",
                "input[name='mat_username']"
            ]
            
            email_field = None
            for selector in email_selectors:
                try:
                    email_field = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                    if email_field.is_displayed():
                        break
                except TimeoutException:
                    continue
            
            if not email_field:
                logger.error(f"Sekme {tab_number}: Email alanı bulunamadı")
                return False
            
            # Email'i insan gibi yaz
            email_field.clear()
            time.sleep(random.uniform(0.5, 1))
            for char in email:
                email_field.send_keys(char)
                time.sleep(random.uniform(0.05, 0.15))
            
            logger.info(f"Sekme {tab_number}: Email girildi: {email}")
            
            # Şifre alanını bul ve doldur
            password = person_info.get('password', '')
            if not password:
                logger.error(f"Sekme {tab_number}: Şifre bilgisi eksik!")
                return False
            
            password_selectors = [
                "input[type='password']",
                "input[name='password']",
                "input[id*='password']",
                "#Password",
                "#password",
                "input[name='mat_password']"
            ]
            
            password_field = None
            for selector in password_selectors:
                try:
                    password_field = driver.find_element(By.CSS_SELECTOR, selector)
                    if password_field.is_displayed():
                        break
                except NoSuchElementException:
                    continue
            
            if not password_field:
                logger.error(f"Sekme {tab_number}: Şifre alanı bulunamadı")
                return False
            
            # Şifreyi insan gibi yaz
            password_field.clear()
            time.sleep(random.uniform(0.5, 1))
            for char in password:
                password_field.send_keys(char)
                time.sleep(random.uniform(0.05, 0.15))
            
            logger.info(f"Sekme {tab_number}: Şifre girildi")
            
            # Login öncesi son CAPTCHA/Turnstile kontrolü
            self.handle_captcha_and_turnstile(driver, wait)
            
            # Login butonuna tıkla
            login_selectors = [
                "button[type='submit']",
                "input[type='submit']",
                "button:contains('Login')",
                "button:contains('Giriş')",
                "button:contains('Sign In')",
                "#btnLogin",
                ".login-btn",
                ".btn-login",
                "button.mat-raised-button"
            ]
            
            login_button = None
            for selector in login_selectors:
                try:
                    if ":contains(" in selector:
                        text_part = selector.split(':contains(')[1].split(')')[0].strip("'")
                        login_button = driver.find_element(By.XPATH, f"//button[contains(text(), '{text_part}')]")
                    else:
                        login_button = driver.find_element(By.CSS_SELECTOR, selector)
                    
                    if login_button.is_displayed() and login_button.is_enabled():
                        break
                except NoSuchElementException:
                    continue
            
            if not login_button:
                logger.error(f"Sekme {tab_number}: Login butonu bulunamadı")
                return False
            
            # Butona scroll yap ve tıkla
            driver.execute_script("arguments[0].scrollIntoView(true);", login_button)
            time.sleep(1)
            login_button.click()
            
            logger.info(f"Sekme {tab_number}: Login butonuna tıklandı")
            time.sleep(random.uniform(3, 5))
            
            # Login sonrası Turnstile kontrolü
            self.handle_captcha_and_turnstile(driver, wait)
            
            # 2FA gerekli mi kontrol et
            current_url = driver.current_url.lower()
            if "verify" in current_url or "code" in current_url or "otp" in current_url:
                logger.info(f"Sekme {tab_number}: 2FA doğrulama gerekli")
                if not self.handle_2fa_in_tab(driver, tab_number):
                    return False
            
            # Başarılı giriş kontrolü
            time.sleep(5)
            return self.check_login_success_in_tab(driver, tab_number)
            
        except Exception as e:
            logger.error(f"Sekme {tab_number} login işlemi sırasında hata: {e}")
            return False
    
    def handle_2fa_in_tab(self, driver, tab_number):
        """Edge sekmesinde 2FA kod girişini yönet"""
        try:
            logger.info(f"Sekme {   