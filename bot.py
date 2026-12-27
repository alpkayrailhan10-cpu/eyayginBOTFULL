import os
import re
import time
import random
import requests
from playwright.sync_api import sync_playwright

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
TG_API_BASE = "https://api." + "telegram.org/bot" + str(TELEGRAM_TOKEN)
MEB_ANA_SAYFA = "https://e-yaygin." + "meb.gov.tr"
MEB_ACIK_KURSLAR_URL = MEB_ANA_SAYFA + "/pageKurslar.aspx"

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

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
]

def turkce_buyuk(metin):
    donusum = str.maketrans("iıüğşöç", "İIÜĞŞÖÇ")
    return metin.translate(donusum).upper()

def insani_bekle(min_sn=1.2, max_sn=2.4):
    time.sleep(random.uniform(min_sn, max_sn))

def tr_proxy_bul():
    """MEB engelini aşmak için güncel ücretsiz Türkiye proxy'lerini çeker."""
    proxyler = []
    api_url = "https://proxyscrape.com"
    try:
        r = requests.get(api_url, timeout=10)
        if r.status_code == 200:
            proxyler = [p.strip() for p in r.text.splitlines() if p.strip() and ":" in p]
            random.shuffle(proxyler)
    except Exception:
        pass
    return proxyler[:6]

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
        print("[!] Telegram Secrets bulunamadı!")
        return
    payload = {"chat_id": CHAT_ID, "text": mesaj, "parse_mode": "HTML"}
    try:
        requests.post(f"{TG_API_BASE}/sendMessage", data=payload, timeout=15)
    except Exception as e:
        print(f"[!] Telegram Hatası: {e}")

def kayitlari_yukle():
    if not os.path.exists(KAYIT_DOSYASI):
        return set()
    with open(KAYIT_DOSYASI, "r", encoding="utf-8") as f:
        return set(f.read().splitlines())

def kursu_kaydet(kurs_id):
    with open(KAYIT_DOSYASI, "a", encoding="utf-8") as f:
        f.write(kurs_id + "\n")

def sakarya_kurs_tara():
    print(f"[{time.strftime('%H:%M:%S')}] Gizli ve Korumalı Bulut Taraması Başlıyor...")
    bildirilenler = kayitlari_yukle()
    proxyler = tr_proxy_bul()
    denenecekler = [None] + proxyler

    for proxy_adres in denenecekler:
        print(f"[*] Bağlantı deneniyor (Proxy: {proxy_adres or 'Direkt'})...")
        with sync_playwright() as p:
            launch_args = {
                "headless": True,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-webrtc"
                ]
            }
            if proxy_adres:
                launch_args["proxy"] = {"server": f"http://{proxy_adres}"}

            browser = p.chromium.launch(**launch_args)
            context = browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                viewport={"width": random.choice([1366, 1440, 1920]), "height": random.choice([768, 900, 1080])},
                locale="tr-TR",
                timezone_id="Europe/Istanbul"
            )
            context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            page = context.new_page()

            try:
                page.goto(MEB_ACIK_KURSLAR_URL, timeout=30000)
                page.wait_for_load_state("domcontentloaded", timeout=25000)
                insani_bekle(1.5, 2.5)

                kutular = page.locator("input[type='text']:not(.rwPromptInput)").locator("visible=true").all()
                if not kutular:
                    raise Exception("Sayfa içeriği yüklenemedi")

                il_kutusu = kutular[0]
                il_kutusu.click(timeout=10000)
                insani_bekle(0.5, 0.9)
                il_kutusu.press_sequentially(HEDEF_IL, delay=random.randint(60, 110))
                insani_bekle(0.8, 1.2)
                page.keyboard.press("Enter")
                insani_bekle(1.5, 2.5)

                kurs_kutusu = page.locator("input[id*='Kurs'], input[name*='Kurs']").locator("visible=true").first
                if kurs_kutusu.count() == 0:
                    kutular = page.locator("input[type='text']:not(.rwPromptInput)").locator("visible=true").all()
                    kurs_kutusu = kutular[-1]

                listele_btn = page.locator("button, a, span, input").filter(
                    has_text=re.compile(r"kursları listele", re.IGNORECASE)
                ).locator("visible=true").first

                yeni_bulunan = 0

                for aranan_kurs in TAKIP_EDILEN_KURSLAR:
                    kurs_kutusu.click()
                    kurs_kutusu.fill("")
                    insani_bekle(0.3, 0.5)
                    arama_terimi = " ".join(aranan_kurs.split()[:2])
                    kurs_kutusu.press_sequentially(arama_terimi, delay=random.randint(40, 70))
                    insani_bekle(0.4, 0.8)

                    listele_btn.click(timeout=10000)
                    insani_bekle(1.8, 2.8)

                    sayfa_no = 1
                    while True:
                        satirlar = page.locator("table tr").locator("visible=true").all()
                        kayit_yok = False

                        for satir in satirlar:
                            hucreler = satir.locator("td").all_inner_texts()
                            buyuk_satir = turkce_buyuk(" ".join(hucreler))

                            if "KAYIT BULUNMAMAKTADIR" in buyuk_satir:
                                kayit_yok = True
                                break

                            if len(hucreler) >= 5 and "KURS ADI" not in buyuk_satir:
                                temiz_hucreler = [h.strip() for h in hucreler if h.strip()]
                                satir_metni = " | ".join(temiz_hucreler)

                                if aranan_kurs not in buyuk_satir:
                                    continue
                                if HEDEF_ILCELER and not any(ilce in buyuk_satir for ilce in HEDEF_ILCELER):
                                    continue
                                if not kontenjan_musait_mi(satir_metni):
                                    continue

                                benzersiz_kimlik = " | ".join(temiz_hucreler[:3])
                                if benzersiz_kimlik not in bildirilenler:
                                    mesaj = (
                                        f"🎯 <b>SAKARYA - KONTENJANI AÇIK KURS BULUNDU!</b>\n\n"
                                        f"📌 <b>Kategori:</b> {aranan_kurs}\n"
                                        f"📋 <b>Detay:</b> {satir_metni}\n"
                                        f"🔗 <a href='{MEB_ANA_SAYFA}'>e-Yaygın'a Git</a>"
                                    )
                                    telegram_gonder(mesaj)
                                    kursu_kaydet(benzersiz_kimlik)
                                    bildirilenler.add(benzersiz_kimlik)
                                    yeni_bulunan += 1
                                    print(f"[+] Bildirildi: {aranan_kurs}")
                                    insani_bekle(0.8, 1.2)

                        if kayit_yok:
                            break

                        sonraki_btn = page.locator("a[title*='Sonraki'], button[title*='Sonraki'], .rgPageNext").locator("visible=true").first
                        if sonraki_btn.count() > 0 and sonraki_btn.is_enabled():
                            siniflar = sonraki_btn.get_attribute("class") or ""
                            if "disabled" in siniflar.lower():
                                break
                            sonraki_btn.click()
                            sayfa_no += 1
                            insani_bekle(1.8, 2.5)
                        else:
                            break

                print(f"[✓] Tarama başarıyla tamamlandı! Yeni bildirilen: {yeni_bulunan}")
                browser.close()
                return

            except Exception as e:
                print(f"[!] Bağlantı başarısız, sıradaki proxy deneniyor... ({str(e)[:50]})")
            finally:
                try:
                    browser.close()
                except Exception:
                    pass

if __name__ == "__main__":
    sakarya_kurs_tara()
