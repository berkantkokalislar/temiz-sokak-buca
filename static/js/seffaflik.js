// TSB-20: Şeffaflık panosu
//
// GET /api/seffaflik → [{ mahalle, toplanan_olay, ort_saat }]  (son 30 gün, herkese açık)
// Backend olmadan denemek istersen MOCK_VERI'yi true yap: static/mock/seffaflik.json okunur.
const MOCK_VERI = false;

const ADRES = MOCK_VERI ? "/mock/seffaflik.json" : "/api/seffaflik";

const BOS_MESAJ = "Son 30 günde toplanan olay yok.";
const HATA_MESAJ = "Veriler şu an yüklenemedi, biraz sonra tekrar deneyin.";
const CETVEL_ADIMI = 12; // saat; çizelgedeki her çizgi yarım gün

const ozet = document.getElementById("sf-ozet");
const tablo = document.getElementById("sf-tablo");
const satirlar = document.getElementById("sf-satirlar");
const cetvel = document.getElementById("sf-cetvel");
const mesaj = document.getElementById("sf-mesaj");

// 5.4 → "5 saat 24 dakika", 27 → "1 gün 3 saat", 0.5 → "30 dakika"
function sureYaz(saat) {
  const dakika = Math.round(saat * 60);
  if (dakika < 60) return `${dakika} dakika`;
  if (dakika < 24 * 60) {
    const s = Math.floor(dakika / 60);
    const d = dakika % 60;
    return d ? `${s} saat ${d} dakika` : `${s} saat`;
  }
  const toplamSaat = Math.round(dakika / 60);
  const g = Math.floor(toplamSaat / 24);
  const s = toplamSaat % 24;
  return s ? `${g} gün ${s} saat` : `${g} gün`;
}

function mesajGoster(metin, hata = false) {
  tablo.hidden = true;
  ozet.hidden = true;
  mesaj.textContent = metin;
  mesaj.classList.toggle("hata", hata);
  mesaj.hidden = false;
}

function cetveliCiz(olcek) {
  cetvel.replaceChildren();
  for (let saat = 0; saat <= olcek; saat += CETVEL_ADIMI) {
    const isaret = document.createElement("span");
    isaret.style.left = `${(saat / olcek) * 100}%`;
    isaret.textContent = saat === olcek ? `${saat} sa` : String(saat);
    cetvel.append(isaret);
  }
}

function satirYap(veri, olcek) {
  const tr = document.createElement("tr");

  const ad = document.createElement("th");
  ad.scope = "row";
  ad.textContent = veri.mahalle;

  const sayi = document.createElement("td");
  sayi.className = "sf-sayi";
  sayi.dataset.etiket = "taşma";
  sayi.textContent = veri.toplanan_olay.toLocaleString("tr-TR");

  const sure = document.createElement("td");
  sure.className = "sf-sure";
  sure.textContent = sureYaz(veri.ort_saat);

  const cubukHucre = document.createElement("td");
  const cubuk = document.createElement("div");
  cubuk.className = "sf-cubuk";
  cubuk.style.setProperty("--adim", `${(CETVEL_ADIMI / olcek) * 100}%`);
  const dolgu = document.createElement("span");
  dolgu.style.width = `${Math.min(100, (veri.ort_saat / olcek) * 100)}%`;
  cubuk.append(dolgu);
  cubukHucre.append(cubuk);

  tr.append(ad, sayi, sure, cubukHucre);
  return tr;
}

function goster(liste) {
  if (liste.length === 0) {
    mesajGoster(BOS_MESAJ);
    return;
  }

  // Çizelge en az 2 gün; daha uzun bir ortalama varsa bir sonraki yarım güne kadar uzar
  const enUzun = Math.max(...liste.map((m) => m.ort_saat));
  const olcek = Math.max(48, Math.ceil(enUzun / CETVEL_ADIMI) * CETVEL_ADIMI);

  // Genel ortalama: mahalle ortalamaları taşma sayısıyla ağırlıklandırılır
  const toplam = liste.reduce((t, m) => t + m.toplanan_olay, 0);
  const genelOrt = liste.reduce((t, m) => t + m.ort_saat * m.toplanan_olay, 0) / toplam;
  ozet.textContent =
    `Son 30 günde ${toplam.toLocaleString("tr-TR")} taşma toplandı. ` +
    `Bir taşma ortalama ${sureYaz(genelOrt)} içinde toplandı.`;

  cetveliCiz(olcek);
  satirlar.replaceChildren(...liste.map((m) => satirYap(m, olcek)));
  mesaj.hidden = true;
  ozet.hidden = false;
  tablo.hidden = false;
}

async function yukle() {
  try {
    const yanit = await fetch(ADRES);
    if (!yanit.ok) throw new Error(`HTTP ${yanit.status}`);
    goster(await yanit.json());
  } catch (hata) {
    console.error(hata);
    mesajGoster(HATA_MESAJ, true);
  }
}

yukle();
