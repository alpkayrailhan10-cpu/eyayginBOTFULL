import os
import re
import time
import random
import requests
from playwright.sync_api import sync_playwright

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
TG_API_BASE = f"https://telegram.org{TELEGRAM_TOKEN}"
MEB_ANA_SAYFA = "https://meb.gov.tr"

TAKIP_EDILEN_KURSLAR = [
    "MEKANİK BAKIMCI", "DİREKSİYON EĞİTİMİ ÖĞRETİCİLİĞİ",
    "TRAFİK VE ÇEVRE ÖĞRETİCİLİĞİ", "ELEKTRİKLİ ARAÇ ŞARJ İSTASYONU",
    "CANKURTARAN", "HAVUZ SUYU OPERATÖRLÜĞÜ", "İTFAİYECİLİK, YANGIN ÖNLEME",
    "CENAZE HİZMETLERİ", "KANALİZASYON BAKIM ONARIM", "İLKYARDIM",
    "BİLGİSAYAR İŞLETMENLİĞİ", "KALORİFER ATEŞÇİSİ", "TÜRK İŞARET DİLİ",
    "DEPOCU", "DANIŞMA GÖREVLİSİ", "SERVİS ELEMANI", "TEMİZLİK", "HASTA KABUL"
]

HEDEF_IL = "Sakarya"
HEDEF_ILCELER = ["ADAPAZARI", "SERDİVAN", "ERENLER", "ARİFİYE", "BÜYÜKŞEHİR"]
KAYIT_DOSYASI = "sakarya_bildirilen_kurslar.txt"

def turkce_buyuk(metin):
    donusum = str.maketrans("iıüğşöç", "İIÜĞŞÖÇ")
    return metin.translate(donusum).upper()

def insani_bekle(min_sn=1.5, max_sn=3.0):
    time.sleep(random.uniform(min_sn, max_sn))

def kontenjan_musait_mi(satir_metni):
    eslesme = re.search(r"(\d+)\s*/\s*(\d+)", satir_metni)
    if eslesme:
        kayitli = int(eslesme.group(1))
        kapasite = int(eslesme.group(2))
        if kapasite > 0 and kayitli >= kapasite:
            return False
    return True

def telegram_gonder(mesaj):
    if not TELEGRAM_TOKEN or not CHAT_ID:
        print("[!] Hata: Telegram Secrets ayarlanmamış!")
        return
    payload = {"chat_id": CHAT_ID, "text": mesaj, "parse_mode": "HTML"}
    try:
        r = requests.post(f"{TG_API_BASE}/sendMessage", data=payload, timeout=15)
        if r.status_code != 200:
            print(f"[!] Telegram Hatası: {r.text}")
    except Exception as e:
        print(f"[!] Telegram Bağlantı Hatası: {e}")

def kayitlari_yukle():
    if not os.path.exists(KAYIT_DOSYASI):
        return set()
    with open(KAYIT_DOSYASI, "r", encoding="utf-8") as f:
        return set(f.read().splitlines())

def kursu_kaydet(kurs_id):
    with open(KAYIT_DOSYASI, "a", encoding="utf-8") as f:
        f.write(kurs_id + "\n")

def sakarya_kurs_tara():
    print(f"[{time.strftime('%H:%M:%S')}] e-Yaygın taraması başlıyor...")
    bildirilenler = kayitlari_yukle()
    
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1440, "height": 900},
            locale="tr-TR",
            timezone_id="Europe/Istanbul"
        )
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        page = context.new_page()

        try:
            page.goto(MEB_ANA_SAYFA, timeout=45000)
            page.wait_for_load_state("domcontentloaded")
            insani_bekle(2.0, 3.5)

            acik_kurslar = page.locator("text=Açık Kurslar").locator("visible=true").first
            with context.expect_page(timeout=15000) as yeni_sekme_bilgisi:
                acik_kurslar.click()

            aktif_sayfa = yeni_sekme_bilgisi.value
            aktif_sayfa.wait_for_load_state("domcontentloaded")
            insani_bekle(3.0, 4.5)

            il_kutusu = aktif_sayfa.locator("input:not([type='hidden']):not(.rwPromptInput)").locator("visible=true").first
            il_kutusu.click(timeout=10000)
            insani_bekle(0.8, 1.4)
            il_kutusu.press_sequentially(HEDEF_IL, delay=random.randint(85, 140))
            insani_bekle(1.0, 1.5)
            aktif_sayfa.keyboard.press("Enter")
            insani_bekle(2.5, 4.0)

            listele_btn = aktif_sayfa.locator("button, a, span, input").filter(
                has_text=re.compile(r"kursları listele", re.IGNORECASE)
            ).locator("visible=true").first
            listele_btn.click(timeout=10000)
            insani_bekle(4.0, 6.0)

            yeni_bulunan = 0
            sayfa_no = 1

            while True:
                print(f"-> {sayfa_no}. sayfa okunuyor...")
                satirlar = aktif_sayfa.locator("table tr").locator("visible=true").all()

                for satir in satirlar:
                    hucreler = satir.locator("td").all_inner_texts()
                    if len(hucreler) >= 5:
                        temiz_hucreler = [h.strip() for h in hucreler if h.strip()]
                        satir_metni = " | ".join(temiz_hucreler)
                        buyuk_satir = turkce_buyuk(satir_metni)

                        if "KAYIT BULUNMAMAKTADIR" in buyuk_satir or "KURS ADI" in buyuk_satir:
                            continue

                        eslesen_kurs = next((k for k in TAKIP_EDILEN_KURSLAR if k in buyuk_satir), None)
                        if not eslesen_kurs:
                            continue

                        if HEDEF_ILCELER and not any(ilce in buyuk_satir for ilce in HEDEF_ILCELER):
                            continue

                        if not kontenjan_musait_mi(satir_metni):
                            continue

                        benzersiz_kimlik = " | ".join(temiz_hucreler[:3])

                        if benzersiz_kimlik not in bildirilenler:
                            mesaj = (
                                f"🎯 <b>SAKARYA - KONTENJANI AÇIK KURS!</b>\n\n"
                                f"📌 <b>Kategori:</b> {eslesen_kurs}\n"
                                f"📋 <b>Detay:</b> {satir_metni}\n"
                                f"🔗 <a href='{MEB_ANA_SAYFA}'>e-Yaygın'a Git</a>"
                            )
                            telegram_gonder(mesaj)
                            kursu_kaydet(benzersiz_kimlik)
                            bildirilenler.add(benzersiz_kimlik)
                            yeni_bulunan += 1
                            print(f"[+] Yeni kurs bildirildi: {eslesen_kurs}")
                            insani_bekle(1.0, 1.8)

                sonraki_btn = aktif_sayfa.locator("a[title*='Sonraki'], button[title*='Sonraki'], .rgPageNext").locator("visible=true").first
                if sonraki_btn.count() > 0 and sonraki_btn.is_enabled():
                    siniflar = sonraki_btn.get_attribute("class") or ""
                    if "disabled" in siniflar.lower():
                        break
                    sonraki_btn.click()
                    sayfa_no += 1
                    insani_bekle(3.0, 5.0)
                else:
                    break

            print(f"[✓] Tarama bitti. Bildirilen yeni kurs sayısı: {yeni_bulunan}")

        except Exception as e:
            print(f"[!] Geçici ağ/sayfa hatası: {e}")
        finally:
            browser.close()

if __name__ == "__main__":
    sakarya_kurs_tara()

