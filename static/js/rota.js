// TSB-32: Önerilen toplama rotası. panel.js'ten sonra yüklenir; onun harita, panelIstegi,
// goster, satiriSec ve detayiAc tanımlarını kullanır.

const rotaKutu = $("rota-kutu");
const rotaButon = $("rota-buton");
let rotaKatmani = null; // haritadaki çizgi ve sıra numaraları

const rotaIste = () => (MOCK_VERI ? fetch("/mock/rota.json") : panelIstegi("/api/rota"));

function mesafeYaz(metre) {
  if (metre < 1000) return `${metre} m`;
  return `${(metre / 1000).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} km`;
}

function haritaBaglantisi(baslangic, duraklar) {
  const nokta = (d) => `${d.enlem},${d.boylam}`;
  const adres = new URL("https://www.google.com/maps/dir/?api=1&travelmode=driving");
  adres.searchParams.set("origin", nokta(baslangic));
  adres.searchParams.set("destination", nokta(duraklar.at(-1)));
  if (duraklar.length > 1) {
    adres.searchParams.set("waypoints", duraklar.slice(0, -1).map(nokta).join("|"));
  }
  return adres.href;
}

function durakYap(durak) {
  const li = document.createElement("li");
  const buton = document.createElement("button");
  buton.type = "button";
  buton.className = "rota-durak";

  const sira = document.createElement("span");
  sira.className = "rota-sira";
  sira.textContent = durak.sira;

  const kod = document.createElement("strong");
  kod.textContent = durak.konteyner_kod;

  const ayrinti = document.createElement("small");
  ayrinti.textContent = `skor ${durak.skor} · ${mesafeYaz(durak.onceki_mesafe_m)}`;

  buton.append(sira, kod, ayrinti);
  buton.addEventListener("click", () => {
    satiriSec(durak.olay_id, { haritayiOynat: true });
    detayiAc(durak.olay_id);
  });
  li.append(buton);
  return li;
}

// Listenin başındaki "G" satırı: durak değil, araçların çıktığı yer
function garajYap(baslangic) {
  const li = document.createElement("li");
  li.className = "rota-garaj";
  const harf = document.createElement("span");
  harf.className = "rota-sira";
  harf.textContent = "G";
  const ad = document.createElement("strong");
  ad.textContent = baslangic.ad;
  li.append(harf, ad);
  return li;
}

function garajIsaretcisi(baslangic) {
  return L.marker([baslangic.enlem, baslangic.boylam], {
    icon: L.divIcon({
      className: "rota-garaj-isaretci",
      html: '<span class="rota-sira">G</span>',
      iconSize: [30, 30],
      iconAnchor: [15, 15],
    }),
    title: `Başlangıç: ${baslangic.ad}`,
    keyboard: false,
    zIndexOffset: 1000,
  });
}

function rotayiSil() {
  rotaKatmani?.remove();
  rotaKatmani = null;
}

function rotayiCiz({ baslangic, duraklar, toplam_mesafe_m: toplam, acik_olay_sayisi: acik }) {
  rotayiSil();
  $("rota-duraklar").replaceChildren(
    ...(duraklar.length ? [garajYap(baslangic)] : []),
    ...duraklar.map(durakYap)
  );
  $("rota-baglanti").hidden = duraklar.length === 0;
  if (!duraklar.length) {
    $("rota-ozet").textContent = "Açık olay olmadığı için rota yok.";
    return;
  }
  const kapsam = acik > duraklar.length ? `${acik} açık olaydan en acil ${duraklar.length}` : "";
  $("rota-ozet").textContent = [
    `${duraklar.length} durak`,
    `garajdan itibaren kuş uçuşu yaklaşık ${mesafeYaz(toplam)}`,
    kapsam,
  ]
    .filter(Boolean)
    .join(" · ");
  $("rota-baglanti").href = haritaBaglantisi(baslangic, duraklar);

  const noktalar = [baslangic, ...duraklar].map((d) => [d.enlem, d.boylam]);
  const numaralar = duraklar.map((d) =>
    L.marker([d.enlem, d.boylam], {
      icon: L.divIcon({
        className: "rota-numara-kutu",
        html: `<span class="rota-sira">${Number(d.sira)}</span>`,
        iconSize: [22, 22],
        iconAnchor: [-6, 28],
      }),
      interactive: false,
      keyboard: false,
      zIndexOffset: 1000,
    })
  );
  const cizgi = L.polyline(noktalar, { color: "#1b4f8f", weight: 4, opacity: 0.8 });
  rotaKatmani = L.layerGroup([cizgi, garajIsaretcisi(baslangic), ...numaralar]).addTo(harita);
  harita.fitBounds(cizgi.getBounds(), { padding: [40, 40], maxZoom: 16 }); // garaj da görünsün
}

async function rotayiYukle() {
  rotaButon.setAttribute("aria-busy", "true");
  goster($("rota-hata"), "");
  try {
    const yanit = await rotaIste();
    if (!yanit.ok) throw new Error(`HTTP ${yanit.status}`);
    const veri = await yanit.json();
    if (!rotaKutu.hidden) rotayiCiz(veri); // yanıt gelene kadar kapatılmış olabilir
  } catch (hata) {
    if (hata instanceof OturumHatasi) return;
    console.error(hata);
    rotayiSil();
    $("rota-duraklar").replaceChildren();
    $("rota-ozet").textContent = "";
    $("rota-baglanti").hidden = true;
    goster($("rota-hata"), "Rota hazırlanamadı. Kapatıp tekrar deneyin.");
  } finally {
    rotaButon.removeAttribute("aria-busy");
  }
}

rotaButon.addEventListener("click", () => {
  rotaKutu.hidden = !rotaKutu.hidden;
  rotaButon.setAttribute("aria-expanded", String(!rotaKutu.hidden));
  rotaButon.textContent = rotaKutu.hidden ? "Rota öner" : "Rotayı kapat";
  if (rotaKutu.hidden) rotayiSil();
  else rotayiYukle();
});

// Liste değişince (Toplandı, Yenile) açık rota da yenilensin
document.addEventListener("olaylar-guncellendi", () => {
  if (!rotaKutu.hidden) rotayiYukle();
});
