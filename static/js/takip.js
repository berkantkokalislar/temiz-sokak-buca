// TSB-10: Takip sayfası
//
// Vatandaş takip kodunu yazar, GET /api/takip/{kod} ile bildiriminin durumunu görür.
// takip.html?kod=TSB-7K2QX bağlantısı sayfayı doğrudan sonuçla açar.

const form = document.getElementById("takip-form");
const kodKutusu = document.getElementById("takip-kod");
const sorgulaButon = form.querySelector("[type=submit]");
const hataKutusu = document.getElementById("takip-hata");
const sonuc = document.getElementById("takip-sonuc");

const BULUNAMADI = "Bu takip koduyla bir bildirim bulunamadı. Kodu kontrol edin.";
const GENEL_HATA = "Bir sorun oluştu, lütfen tekrar deneyin.";

function tarihYaz(zaman) {
  return new Date(zaman).toLocaleString("tr-TR", { dateStyle: "medium", timeStyle: "short" });
}

function hataGoster(mesaj) {
  sonuc.hidden = true;
  hataKutusu.textContent = mesaj;
  hataKutusu.hidden = false;
}

// Yanıt: { takip_kodu, durum ("alindi"|"toplandi"), durum_metni, konteyner_kodu,
//          mahalle, bildirim_zamani, toplanma_zamani,
//          toplanamama_metni, toplanamama_zamani (ekip toplayamadıysa, yoksa null) }
function sonucuGoster(veri) {
  hataKutusu.hidden = true;

  document.getElementById("sonuc-takip-kodu").textContent = veri.takip_kodu;
  document.getElementById("sonuc-konteyner").textContent =
    `Konteyner ${veri.konteyner_kodu} · ${veri.mahalle}`;
  document.getElementById("zaman-alindi").textContent = tarihYaz(veri.bildirim_zamani);

  // Kod değiştirilip yeniden sorgulanınca önceki sonucun sebebi kalmasın
  document.getElementById("adim-toplanamadi").hidden = !veri.toplanamama_metni;
  document.getElementById("sebep-toplanamadi").textContent = veri.toplanamama_metni
    ? `Sebep: ${veri.toplanamama_metni}`
    : "";
  document.getElementById("zaman-toplanamadi").textContent = veri.toplanamama_zamani
    ? tarihYaz(veri.toplanamama_zamani)
    : "";

  const toplandi = veri.durum === "toplandi";
  document.getElementById("adim-toplandi").classList.toggle("tamam", toplandi);
  document.getElementById("zaman-toplandi").textContent =
    toplandi && veri.toplanma_zamani ? tarihYaz(veri.toplanma_zamani) : "Bekleniyor";

  sonuc.hidden = false;
}

async function sorgula(kod) {
  sorgulaButon.setAttribute("aria-busy", "true");
  sorgulaButon.disabled = true;
  try {
    const yanit = await fetch("/api/takip/" + encodeURIComponent(kod));
    if (yanit.ok) {
      const veri = await yanit.json();
      kodKutusu.value = veri.takip_kodu; // "tsb-7k2qx " yazıldıysa düzgün haliyle göster
      sonucuGoster(veri);
      // Adresi güncelle: vatandaş bu bağlantıyı paylaşabilir ya da yer imlerine ekleyebilir
      history.replaceState(null, "", "?kod=" + encodeURIComponent(veri.takip_kodu));
    } else {
      hataGoster(yanit.status === 404 ? BULUNAMADI : GENEL_HATA);
    }
  } catch (hata) {
    console.error(hata);
    hataGoster("Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.");
  } finally {
    sorgulaButon.removeAttribute("aria-busy");
    sorgulaButon.disabled = false;
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const kod = kodKutusu.value.trim();
  if (!kod) {
    hataGoster("Lütfen takip kodunuzu yazın.");
    return;
  }
  sorgula(kod); // küçük harf ve boşluk sorun değil, backend düzeltiyor
});

// Sayfa ?kod= ile açıldıysa hemen sorgula
const adrestekiKod = new URLSearchParams(location.search).get("kod");
if (adrestekiKod) {
  kodKutusu.value = adrestekiKod;
  sorgula(adrestekiKod);
}
