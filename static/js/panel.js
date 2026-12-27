// TSB-19: Belediye paneli
//
// Giriş (TSB-12) → skora göre sıralı açık olaylar ve harita (TSB-14) → olay detayı →
// "Toplandı" (TSB-15) ya da sebebiyle "Toplanamadı" (TSB-31). Backend olmadan denemek istersen MOCK_VERI'yi true yap:
// static/mock/ altındaki sahte dosyalar okunur ve her şifre kabul edilir.
const MOCK_VERI = false;

const BUCA_MERKEZ = [38.3855, 27.165];
const OTURUM_ANAHTARI = "tsb_token";
const ROL_ANAHTARI = "tsb_rol";

const MESAJ = {
  yanlisSifre: "E-posta veya şifre hatalı.",
  bosAlan: "E-posta ve şifreyi yazın.",
  oturumBitti: "Oturum süresi doldu, tekrar giriş yapın.",
  yetkiYok: "Bu hesabın paneli kullanma yetkisi yok.",
  sunucuYok: "Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
  listeHata: "Açık olaylar yüklenemedi. Yenile düğmesiyle tekrar deneyin.",
  detayHata: "Olay detayı yüklenemedi. Pencereyi kapatıp tekrar açın.",
  toplandi: "Toplandı olarak işaretlendi.",
  zatenToplandi: "Bu olay zaten toplanmış.",
  bulunamadi: "Olay bulunamadı.",
  toplanamadi: "Toplanamadı olarak kaydedildi. Olay listede kalıyor.",
  sebepSec: "Bir sebep seçin.",
  notYaz: "Diğer seçiliyse kısa bir not yazın.",
};

// TSB-31: anahtarlar app/schemas.py'deki ToplanamamaSebebi ile aynı olmalı
const SEBEPLER = {
  yol_kapali: "Yol kapalı",
  arac_engeli: "Park etmiş araç engelliyor",
  arac_arizasi: "Toplama aracı arızalı",
  konteyner_hasarli: "Konteyner hasarlı",
  hava_kosullari: "Hava koşulları",
  diger: "Diğer",
};

// ---------- Küçük yardımcılar ----------

const $ = (id) => document.getElementById(id);

function skorSinifi(skor) {
  if (skor >= 70) return "skor-yuksek";
  if (skor >= 40) return "skor-orta";
  return "skor-dusuk";
}

// 0 → "1 saatten kısa süredir", 8 → "8 saattir", 27 → "1 gün 3 saattir"
function beklemeYaz(saat) {
  if (saat < 1) return "1 saatten kısa süredir bekliyor";
  if (saat < 24) return `${saat} saattir bekliyor`;
  const gun = Math.floor(saat / 24);
  const kalan = saat % 24;
  return kalan ? `${gun} gün ${kalan} saattir bekliyor` : `${gun} gündür bekliyor`;
}

function zamanYaz(zaman) {
  return new Date(zaman).toLocaleString("tr-TR", { dateStyle: "medium", timeStyle: "short" });
}

function sebepYaz(olay) {
  return SEBEPLER[olay.toplanamama_sebebi] || olay.toplanamama_sebebi;
}

function goster(eleman, metin) {
  eleman.textContent = metin;
  eleman.hidden = !metin;
}

// ---------- API ----------

class OturumHatasi extends Error {}

function token() {
  return sessionStorage.getItem(OTURUM_ANAHTARI);
}

function oturumuKapat(mesaj = "") {
  sessionStorage.removeItem(OTURUM_ANAHTARI);
  sessionStorage.removeItem(ROL_ANAHTARI);
  detayDialog.close();
  $("is-bolumu").hidden = true;
  $("giris-bolumu").hidden = false;
  goster($("giris-hata"), mesaj);
  $("giris-eposta").focus();
}

// Panel istekleri: her birinde Bearer token; 401 → girişe dön, 403 → yetki yok
async function panelIstegi(adres, secenekler = {}) {
  const yanit = await fetch(adres, {
    ...secenekler,
    headers: { ...(secenekler.headers || {}), Authorization: `Bearer ${token()}` },
  });
  if (yanit.status === 401) {
    oturumuKapat(MESAJ.oturumBitti);
    throw new OturumHatasi();
  }
  if (yanit.status === 403) {
    oturumuKapat(MESAJ.yetkiYok);
    throw new OturumHatasi();
  }
  return yanit;
}

const api = MOCK_VERI
  ? {
      giris: async () => new Response(await (await fetch("/mock/giris.json")).text()),
      liste: () => fetch("/mock/olaylar.json"),
      detay: () => fetch("/mock/olay-detay.json"),
      topla: async (id) =>
        new Response(
          JSON.stringify({ id, durum: "toplandi", toplanma_zamani: new Date().toISOString() })
        ),
      toplanamadi: async (id, sebep, notMetni) =>
        new Response(
          JSON.stringify({
            id,
            durum: "acik",
            toplanamama_sebebi: sebep,
            toplanamama_notu: notMetni,
            toplanamama_zamani: new Date().toISOString(),
          })
        ),
      ben: async () => new Response("{}"),
    }
  : {
      giris: (eposta, sifre) =>
        fetch("/api/auth/giris", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ eposta, sifre }),
        }),
      liste: () => panelIstegi("/api/olaylar?durum=acik"),
      detay: (id) => panelIstegi(`/api/olaylar/${id}`),
      topla: (id) => panelIstegi(`/api/olaylar/${id}/toplandi`, { method: "PATCH" }),
      toplanamadi: (id, sebep, notMetni) =>
        panelIstegi(`/api/olaylar/${id}/toplanamadi`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ sebep, not_metni: notMetni }),
        }),
      ben: () => panelIstegi("/api/auth/ben"),
    };

// ---------- Giriş ----------

const girisForm = $("giris-form");

girisForm.addEventListener("submit", async (olay) => {
  olay.preventDefault();
  const eposta = $("giris-eposta").value.trim();
  const sifre = $("giris-sifre").value;
  if (!eposta || !sifre) {
    goster($("giris-hata"), MESAJ.bosAlan);
    return;
  }

  const buton = girisForm.querySelector("[type=submit]");
  buton.setAttribute("aria-busy", "true");
  buton.disabled = true;
  try {
    const yanit = await api.giris(eposta, sifre);
    if (yanit.ok) {
      const veri = await yanit.json();
      sessionStorage.setItem(OTURUM_ANAHTARI, veri.token);
      sessionStorage.setItem(ROL_ANAHTARI, veri.rol);
      $("giris-sifre").value = "";
      goster($("giris-hata"), "");
      paneliAc();
    } else {
      goster($("giris-hata"), yanit.status === 401 ? MESAJ.yanlisSifre : MESAJ.sunucuYok);
    }
  } catch (hata) {
    console.error(hata);
    goster($("giris-hata"), MESAJ.sunucuYok);
  } finally {
    buton.removeAttribute("aria-busy");
    buton.disabled = false;
  }
});

$("cikis-buton").addEventListener("click", () => oturumuKapat());

// ---------- Harita ----------

let harita = null;
const isaretciler = new Map(); // olay id → Leaflet işaretçisi

function haritayiHazirla() {
  if (harita) {
    harita.invalidateSize();
    return;
  }
  harita = L.map("panel-harita").setView(BUCA_MERKEZ, 15);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap katkıcıları",
  }).addTo(harita);
}

function isaretciYap(olay) {
  const ikon = L.divIcon({
    className: "skor-isaretci-kutu",
    html: `<span class="skor-isaretci ${skorSinifi(olay.skor)}">${Number(olay.skor)}</span>`,
    iconSize: [34, 34],
    iconAnchor: [17, 17],
  });
  const isaretci = L.marker([olay.enlem, olay.boylam], {
    icon: ikon,
    title: `${olay.konteyner_kod}, skor ${olay.skor}`,
    keyboard: true,
  });
  isaretci.on("click", () => satiriSec(olay.id, { haritayiOynat: false, kaydir: true }));
  return isaretci;
}

// ---------- Liste ----------

let olaylar = [];
let seciliId = null;

function satirYap(olay) {
  const li = document.createElement("li");
  li.dataset.id = olay.id;

  const buton = document.createElement("button");
  buton.type = "button";
  buton.className = "olay-satir";

  const rozet = document.createElement("span");
  rozet.className = `skor-rozet ${skorSinifi(olay.skor)}`;
  rozet.textContent = olay.skor;
  rozet.setAttribute("aria-label", `Skor ${olay.skor}`);

  const govde = document.createElement("span");
  govde.className = "olay-govde";

  const baslik = document.createElement("span");
  baslik.className = "olay-baslik";
  const kod = document.createElement("strong");
  kod.textContent = olay.konteyner_kod;
  baslik.append(kod);
  if (olay.adres_tarifi) baslik.append(` · ${olay.adres_tarifi}`);

  const ayrinti = document.createElement("span");
  ayrinti.className = "olay-ayrinti";
  ayrinti.textContent = `${olay.bildirim_sayisi} bildirim · ${beklemeYaz(olay.bekleme_saati)}`;

  govde.append(baslik, ayrinti);
  if (olay.hassas_yakin) {
    const etiket = document.createElement("span");
    etiket.className = "hassas-etiket";
    etiket.textContent = "Okul/pazar yakını";
    govde.append(etiket);
  }
  if (olay.toplanamama_sebebi) {
    const etiket = document.createElement("span");
    etiket.className = "toplanamadi-etiket";
    etiket.textContent = `Toplanamadı: ${sebepYaz(olay)}`;
    govde.append(etiket);
  }

  buton.append(rozet, govde);
  buton.addEventListener("click", () => {
    satiriSec(olay.id, { haritayiOynat: true });
    detayiAc(olay.id);
  });
  li.append(buton);
  return li;
}

function satiriSec(id, { haritayiOynat = false, kaydir = false } = {}) {
  seciliId = id;
  for (const li of $("olay-listesi").children) {
    const secili = Number(li.dataset.id) === id;
    li.classList.toggle("secili", secili);
    li.firstChild.setAttribute("aria-current", secili ? "true" : "false");
    if (secili && kaydir) li.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  for (const [olayId, isaretci] of isaretciler) {
    isaretci.getElement()?.classList.toggle("secili", olayId === id);
  }
  const isaretci = isaretciler.get(id);
  if (haritayiOynat && isaretci) {
    harita.setView(isaretci.getLatLng(), Math.max(harita.getZoom(), 16));
  }
}

function listeyiCiz() {
  const liste = $("olay-listesi");
  liste.replaceChildren(...olaylar.map(satirYap));
  $("bos-mesaj").hidden = olaylar.length > 0;

  for (const isaretci of isaretciler.values()) isaretci.remove();
  isaretciler.clear();
  // Yüksek skorlu işaretçiler üstte görünsün diye düşükten yükseğe ekle
  for (const olay of [...olaylar].reverse()) {
    const isaretci = isaretciYap(olay).addTo(harita);
    isaretciler.set(olay.id, isaretci);
  }
  if (olaylar.length) {
    harita.fitBounds(
      L.latLngBounds(olaylar.map((o) => [o.enlem, o.boylam])),
      { padding: [40, 40], maxZoom: 16 }
    );
  }
  if (seciliId !== null && olaylar.some((o) => o.id === seciliId)) satiriSec(seciliId);

  const saat = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  $("liste-bilgi").textContent = `${olaylar.length} açık taşma · son güncelleme ${saat}`;
  document.dispatchEvent(new Event("olaylar-guncellendi")); // rota.js (TSB-32)
}

async function listeyiYukle() {
  const buton = $("yenile-buton");
  buton.setAttribute("aria-busy", "true");
  goster($("panel-uyari"), "");
  try {
    const yanit = await api.liste();
    if (!yanit.ok) throw new Error(`HTTP ${yanit.status}`);
    olaylar = await yanit.json();
    listeyiCiz();
  } catch (hata) {
    if (hata instanceof OturumHatasi) return;
    console.error(hata);
    goster($("panel-uyari"), MESAJ.listeHata);
  } finally {
    buton.removeAttribute("aria-busy");
  }
}

$("yenile-buton").addEventListener("click", listeyiYukle);

function kisaBildirim(metin) {
  const kutu = $("panel-bildirim");
  goster(kutu, metin);
  clearTimeout(kisaBildirim.zamanlayici);
  kisaBildirim.zamanlayici = setTimeout(() => goster(kutu, ""), 4000);
}

// ---------- Olay detayı ----------

const detayDialog = $("detay-dialog");
let acikDetay = null;

function onayiSifirla() {
  $("toplandi-ilk").hidden = false;
  $("toplandi-onay").hidden = true;
  $("toplanamadi-form").hidden = true;
}

function bildirimYap(bildirim, sira) {
  const li = document.createElement("li");

  if (bildirim.foto_url) {
    const resim = document.createElement("img");
    resim.src = bildirim.foto_url;
    resim.alt = `${sira}. bildirimin fotoğrafı`;
    resim.loading = "lazy";
    // İmzalı bağlantı 5 dakika geçerli; süresi dolduysa kırık resim yerine bilgi göster
    resim.addEventListener("error", () => {
      const yedek = document.createElement("p");
      yedek.className = "foto-yok";
      yedek.textContent = "Fotoğrafın bağlantısının süresi doldu. Detayı kapatıp yeniden açın.";
      resim.replaceWith(yedek);
    });
    li.append(resim);
  } else {
    const yok = document.createElement("p");
    yok.className = "foto-yok";
    yok.textContent = "Fotoğraf yüklenemedi.";
    li.append(yok);
  }

  const metin = document.createElement("p");
  metin.className = bildirim.aciklama ? "" : "aciklama-yok";
  metin.textContent = bildirim.aciklama || "Açıklama yazılmamış.";

  const zaman = document.createElement("small");
  zaman.textContent = zamanYaz(bildirim.olusturma_zamani);

  li.append(metin, zaman);
  return li;
}

function detayiDoldur(veri) {
  acikDetay = veri;
  $("detay-baslik").textContent = `${veri.konteyner_kod} · skor ${veri.skor}`;
  $("detay-adres").textContent = [veri.adres_tarifi, beklemeYaz(veri.bekleme_saati)]
    .filter(Boolean)
    .join(" · ");

  const b = Math.min(veri.bildirim_sayisi, 5) * 10;
  const s = Math.min(veri.bekleme_saati, 30);
  const h = veri.hassas_yakin ? 20 : 0;
  $("dokum-bildirim").textContent = `${veri.bildirim_sayisi} bildirim → ${b}`;
  $("dokum-bekleme").textContent = `${veri.bekleme_saati} saat → ${s}`;
  $("dokum-hassas").textContent = veri.hassas_yakin ? "Evet → 20" : "Hayır → 0";
  $("dokum-skor").textContent = veri.skor;

  goster(
    $("detay-toplanamadi"),
    veri.toplanamama_sebebi
      ? [
          `Toplanamadı: ${sebepYaz(veri)}`,
          veri.toplanamama_notu,
          zamanYaz(veri.toplanamama_zamani),
        ]
          .filter(Boolean)
          .join(" · ")
      : ""
  );

  $("detay-bildirimler").replaceChildren(...veri.bildirimler.map((b, i) => bildirimYap(b, i + 1)));
  $("detay-yukleniyor").hidden = true;
  $("detay-icerik").hidden = false;
  $("detay-alt").hidden = veri.durum !== "acik";
}

async function detayiAc(id) {
  acikDetay = null;
  const ozet = olaylar.find((o) => o.id === id);
  $("detay-baslik").textContent = ozet ? ozet.konteyner_kod : "Olay";
  $("detay-adres").textContent = ozet?.adres_tarifi || "";
  $("detay-yukleniyor").hidden = false;
  $("detay-icerik").hidden = true;
  $("detay-alt").hidden = true;
  goster($("detay-hata"), "");
  onayiSifirla();
  if (!detayDialog.open) detayDialog.showModal();

  // Fotoğraf bağlantıları kısa ömürlü: detay her açılışta yeniden istenir, saklanmaz
  try {
    const yanit = await api.detay(id);
    if (yanit.status === 404) {
      detayDialog.close();
      kisaBildirim(MESAJ.bulunamadi);
      listeyiYukle();
      return;
    }
    if (!yanit.ok) throw new Error(`HTTP ${yanit.status}`);
    detayiDoldur(await yanit.json());
  } catch (hata) {
    if (hata instanceof OturumHatasi) return;
    console.error(hata);
    $("detay-yukleniyor").hidden = true;
    goster($("detay-hata"), MESAJ.detayHata);
  }
}

detayDialog.addEventListener("click", (olay) => {
  // Kapat düğmesi ya da pencerenin dışındaki karanlık alan
  if (olay.target === detayDialog || olay.target.closest("[data-kapat]")) detayDialog.close();
});

// ---------- Toplandı ----------

$("toplandi-buton").addEventListener("click", () => {
  if (!acikDetay) return;
  $("toplandi-soru").textContent = `${acikDetay.konteyner_kod} toplandı olarak işaretlensin mi?`;
  $("toplandi-ilk").hidden = true;
  $("toplandi-onay").hidden = false;
  $("onay-evet").focus();
});

$("onay-vazgec").addEventListener("click", onayiSifirla);

$("onay-evet").addEventListener("click", async () => {
  const id = acikDetay.id;
  const buton = $("onay-evet");
  buton.setAttribute("aria-busy", "true");
  buton.disabled = true;
  try {
    const yanit = await api.topla(id);
    if (yanit.ok) {
      detayDialog.close();
      olaylar = olaylar.filter((o) => o.id !== id);
      if (seciliId === id) seciliId = null;
      listeyiCiz();
      kisaBildirim(MESAJ.toplandi);
    } else if (yanit.status === 409 || yanit.status === 404) {
      // Başka bir ekip üyesi önce basmış ya da olay silinmiş olabilir
      detayDialog.close();
      kisaBildirim(yanit.status === 409 ? MESAJ.zatenToplandi : MESAJ.bulunamadi);
      listeyiYukle();
    } else {
      throw new Error(`HTTP ${yanit.status}`);
    }
  } catch (hata) {
    if (hata instanceof OturumHatasi) return;
    console.error(hata);
    goster($("detay-hata"), MESAJ.sunucuYok);
    onayiSifirla();
  } finally {
    buton.removeAttribute("aria-busy");
    buton.disabled = false;
  }
});

// ---------- Toplanamadı (TSB-31) ----------

const toplanamadiForm = $("toplanamadi-form");

for (const [deger, metin] of Object.entries(SEBEPLER)) {
  $("toplanamadi-sebep").append(new Option(metin, deger));
}

function notEtiketiniGuncelle() {
  const zorunlu = $("toplanamadi-sebep").value === "diger";
  $("toplanamadi-not-etiket").textContent = zorunlu
    ? "Sebep (zorunlu, vatandaş da görür)"
    : "Not (isteğe bağlı, yalnızca ekip görür)";
}

$("toplanamadi-sebep").addEventListener("change", () => {
  notEtiketiniGuncelle();
  goster($("toplanamadi-hata"), "");
});

$("toplanamadi-buton").addEventListener("click", () => {
  if (!acikDetay) return;
  toplanamadiForm.reset();
  notEtiketiniGuncelle();
  goster($("toplanamadi-hata"), "");
  $("toplandi-ilk").hidden = true;
  toplanamadiForm.hidden = false;
  $("toplanamadi-sebep").focus();
});

$("toplanamadi-vazgec").addEventListener("click", onayiSifirla);

toplanamadiForm.addEventListener("submit", async (olay) => {
  olay.preventDefault();
  const id = acikDetay.id;
  const sebep = $("toplanamadi-sebep").value;
  const notMetni = $("toplanamadi-not").value.trim() || null;
  if (!sebep || (sebep === "diger" && !notMetni)) {
    goster($("toplanamadi-hata"), sebep ? MESAJ.notYaz : MESAJ.sebepSec);
    return;
  }

  const buton = $("toplanamadi-kaydet");
  buton.setAttribute("aria-busy", "true");
  buton.disabled = true;
  try {
    const yanit = await api.toplanamadi(id, sebep, notMetni);
    if (yanit.ok) {
      const kayit = await yanit.json();
      detayDialog.close();
      olaylar = olaylar.map((o) =>
        o.id === id
          ? {
              ...o,
              toplanamama_sebebi: kayit.toplanamama_sebebi,
              toplanamama_notu: kayit.toplanamama_notu,
              toplanamama_zamani: kayit.toplanamama_zamani,
            }
          : o
      );
      listeyiCiz();
      kisaBildirim(MESAJ.toplanamadi);
    } else if (yanit.status === 409 || yanit.status === 404) {
      detayDialog.close();
      kisaBildirim(yanit.status === 409 ? MESAJ.zatenToplandi : MESAJ.bulunamadi);
      listeyiYukle();
    } else {
      throw new Error(`HTTP ${yanit.status}`);
    }
  } catch (hata) {
    if (hata instanceof OturumHatasi) return;
    console.error(hata);
    goster($("toplanamadi-hata"), MESAJ.sunucuYok);
  } finally {
    buton.removeAttribute("aria-busy");
    buton.disabled = false;
  }
});

// ---------- Açılış ----------

function paneliAc() {
  $("giris-bolumu").hidden = true;
  $("is-bolumu").hidden = false;
  haritayiHazirla();
  listeyiYukle();
}

async function baslat() {
  if (!token()) {
    oturumuKapat();
    return;
  }
  // Sekme yenilendiyse token hâlâ geçerli mi? Geçersizse panelIstegi girişe döndürür.
  try {
    const yanit = await api.ben();
    if (yanit.ok) paneliAc();
  } catch (hata) {
    if (!(hata instanceof OturumHatasi)) {
      console.error(hata);
      oturumuKapat(MESAJ.sunucuYok);
    }
  }
}

baslat();
