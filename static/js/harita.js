// TSB-8: Konteyner haritası
//
// Veriyi gerçek API'den alıyor (TSB-4). Backend olmadan denemek istersen
// MOCK_VERI'yi true yap: static/mock/ altındaki sahte dosyalar okunur.
const MOCK_VERI = false;

const ADRESLER = MOCK_VERI
  ? { mahalleler: "/mock/mahalleler.json", konteynerler: "/mock/konteynerler.json" }
  : { mahalleler: "/api/mahalleler", konteynerler: "/api/konteynerler" };

const BUCA_MERKEZ = [38.3875, 27.165];
const RENK = { acik: "#d64545", sorunsuz: "#2e8b57" };

const harita = L.map("harita").setView(BUCA_MERKEZ, 14);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: "&copy; OpenStreetMap katkıcıları",
}).addTo(harita);

const katman = L.featureGroup().addTo(harita);

// Telefonda harita, menü ve filtreden sonra kalan ekran yüksekliğini tam doldursun.
// Böylece haritanın altı ekran dışında kalmaz ve sayfayı kaydırmak gerekmez.
const haritaKutusu = document.getElementById("harita");
function haritayiEkranaSigdir() {
  if (window.innerWidth > 576) {
    haritaKutusu.style.height = ""; // masaüstünde stil.css'teki yükseklik geçerli
  } else {
    const ust = haritaKutusu.getBoundingClientRect().top + window.scrollY;
    haritaKutusu.style.height = Math.max(300, window.innerHeight - ust - 12) + "px";
  }
  harita.invalidateSize();
}
haritayiEkranaSigdir();
window.addEventListener("resize", haritayiEkranaSigdir);
const filtre = document.getElementById("mahalle-filtre");
const durum = document.getElementById("durum");

let mahalleAdlari = {}; // id -> ad
let konteynerler = [];

async function getir(adres) {
  const yanit = await fetch(adres);
  if (!yanit.ok) throw new Error(`${adres} → ${yanit.status}`);
  return yanit.json();
}

// Kullanıcıdan gelmeyen veriyi de HTML'e koymadan önce kaçırıyoruz (XSS'e karşı)
function guvenli(metin) {
  const div = document.createElement("div");
  div.textContent = metin ?? "";
  return div.innerHTML;
}

function popupIcerigi(k) {
  const durumEtiketi = k.acik_olay
    ? '<span class="etiket-acik">Taşma bildirildi</span>'
    : '<span class="etiket-sorunsuz">Sorun yok</span>';
  return `
    <p><strong>${guvenli(k.kod)}</strong> · ${guvenli(mahalleAdlari[k.mahalle_id])}</p>
    <p>${guvenli(k.adres_tarifi) || "Adres tarifi yok"}</p>
    <p>${durumEtiketi}</p>
    <button type="button" class="tasma-bildir" data-konteyner-id="${Number(k.id)}">
      Taşma bildir
    </button>`;
}

function isaretcileriCiz(yakinlastir = true) {
  katman.clearLayers();
  const secili = filtre.value;
  const gosterilecek = secili
    ? konteynerler.filter((k) => String(k.mahalle_id) === secili)
    : konteynerler;

  for (const k of gosterilecek) {
    const renk = k.acik_olay ? RENK.acik : RENK.sorunsuz;
    L.circleMarker([k.enlem, k.boylam], {
      radius: 9,
      color: "#ffffff",
      weight: 2,
      fillColor: renk,
      fillOpacity: 0.95,
    })
      .bindPopup(popupIcerigi(k))
      .addTo(katman);
  }

  if (yakinlastir && gosterilecek.length > 0) {
    harita.fitBounds(katman.getBounds(), { padding: [30, 30], maxZoom: 16 });
  }
  const acikSayisi = gosterilecek.filter((k) => k.acik_olay).length;
  durum.classList.remove("hata");
  durum.textContent = `${gosterilecek.length} konteyner gösteriliyor, ${acikSayisi} tanesinde taşma bildirildi.`;
}

// "Taşma bildir" butonu: formu TSB-9 açacak. Şimdilik olayı yayınlıyoruz,
// TSB-9'da document.addEventListener("tasma-bildir", ...) ile yakalanacak.
harita.on("popupopen", (e) => {
  const buton = e.popup.getElement().querySelector(".tasma-bildir");
  buton?.addEventListener("click", () => {
    const konteynerId = Number(buton.dataset.konteynerId);
    const kod = konteynerler.find((k) => k.id === konteynerId)?.kod;
    document.dispatchEvent(new CustomEvent("tasma-bildir", { detail: { konteynerId, kod } }));
  });
});

filtre.addEventListener("change", () => isaretcileriCiz());

// Form bildirimi gönderince (bildirim.js) o konteyneri sayfayı yenilemeden kırmızı yap.
// Haritayı yeniden yakınlaştırmıyoruz ki kullanıcının baktığı yer kaybolmasın.
document.addEventListener("bildirim-gonderildi", (e) => {
  const k = konteynerler.find((x) => x.id === e.detail.konteynerId);
  if (k && !k.acik_olay) {
    k.acik_olay = true;
    isaretcileriCiz(false);
  }
});

async function baslat() {
  try {
    const [mahalleler, gelenKonteynerler] = await Promise.all([
      getir(ADRESLER.mahalleler),
      getir(ADRESLER.konteynerler),
    ]);
    for (const m of mahalleler) {
      mahalleAdlari[m.id] = m.ad;
      filtre.add(new Option(m.ad, m.id));
    }
    konteynerler = gelenKonteynerler;
    isaretcileriCiz();
  } catch (hata) {
    console.error(hata);
    durum.classList.add("hata");
    durum.textContent = "Konteynerler yüklenemedi. Sayfayı yenilemeyi deneyin.";
  }
}

baslat();
