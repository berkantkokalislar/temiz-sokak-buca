// TSB-9: Bildirim formu
//
// Haritadaki "Taşma bildir" butonu "tasma-bildir" olayını yayınlar (harita.js).
// Bu dosya o olayı dinler, formu açar ve fotoğrafı POST /api/bildirimler'e gönderir.

const AZAMI_BOYUT = 5 * 1024 * 1024; // 5 MB, backend'deki sınırla aynı
const IZINLI_TURLER = ["image/jpeg", "image/png"];

// Backend'in döndürebileceği hata kodları ve vatandaşa gösterilecek mesajlar
const HATA_MESAJLARI = {
  404: "Bu konteyner bulunamadı. Sayfayı yenileyip tekrar deneyin.",
  413: "Fotoğraf 5 MB'tan büyük. Daha küçük bir fotoğraf seçin.",
  415: "Yalnızca JPEG veya PNG fotoğraf yükleyebilirsiniz.",
  422: "Lütfen bir fotoğraf seçin.",
  429: "Bu konteyner için son 1 saatte zaten bildirim gönderdiniz.",
};
const GENEL_HATA = "Bir sorun oluştu, lütfen tekrar deneyin.";

const dialog = document.getElementById("bildirim-dialog");
const form = document.getElementById("bildirim-form");
const konteynerYazisi = document.getElementById("bildirim-konteyner");
const onizleme = document.getElementById("bildirim-onizleme");
const hataKutusu = document.getElementById("bildirim-hata");
const sonucBolumu = document.getElementById("bildirim-sonuc");
const sonucKod = document.getElementById("sonuc-kod");
const sonucOrtak = document.getElementById("sonuc-ortak");
const takipLinki = document.getElementById("sonuc-takip-linki");
const kopyalaButon = document.getElementById("kopyala-buton");
const gonderButon = form.querySelector("[type=submit]");
const fotoAdi = document.getElementById("foto-adi");
const FOTO_YOK = "Henüz fotoğraf seçilmedi";

let onizlemeAdresi = null;

function hataGoster(mesaj) {
  hataKutusu.textContent = mesaj;
  hataKutusu.hidden = false;
}

function hataGizle() {
  hataKutusu.textContent = "";
  hataKutusu.hidden = true;
}

function onizlemeyiTemizle() {
  if (onizlemeAdresi) URL.revokeObjectURL(onizlemeAdresi);
  onizlemeAdresi = null;
  onizleme.removeAttribute("src");
  onizleme.hidden = true;
}

// Gönderilmeden önce tarayıcıda yapılan kontroller. Sorun yoksa null döner.
function fotoKontrol(foto) {
  if (!foto) return HATA_MESAJLARI[422];
  if (!IZINLI_TURLER.includes(foto.type)) return HATA_MESAJLARI[415];
  if (foto.size > AZAMI_BOYUT) return HATA_MESAJLARI[413];
  return null;
}

// 1) Haritadan gelen olayla formu aç
document.addEventListener("tasma-bildir", (e) => {
  form.reset();
  fotoAdi.textContent = FOTO_YOK;
  hataGizle();
  onizlemeyiTemizle();
  form.hidden = false;
  sonucBolumu.hidden = true;

  form.konteyner_id.value = e.detail.konteynerId;
  konteynerYazisi.textContent = e.detail.kod ? `Konteyner: ${e.detail.kod}` : "";
  dialog.showModal();
});

// 2) Fotoğraf seçilince önizleme göster ve hemen kontrol et
form.foto.addEventListener("change", () => {
  hataGizle();
  onizlemeyiTemizle();
  const foto = form.foto.files[0];
  fotoAdi.textContent = foto ? foto.name : FOTO_YOK;
  if (!foto) return;

  const sorun = fotoKontrol(foto);
  if (sorun) {
    hataGoster(sorun);
    return;
  }
  onizlemeAdresi = URL.createObjectURL(foto);
  onizleme.src = onizlemeAdresi;
  onizleme.hidden = false;
});

// 3) Gönder
form.addEventListener("submit", async (e) => {
  e.preventDefault();
  hataGizle();

  const sorun = fotoKontrol(form.foto.files[0]);
  if (sorun) {
    hataGoster(sorun);
    return;
  }

  gonderButon.setAttribute("aria-busy", "true");
  gonderButon.disabled = true;
  try {
    // Content-Type başlığını elle verme: FormData bunu kendisi ayarlıyor
    const yanit = await fetch("/api/bildirimler", { method: "POST", body: new FormData(form) });
    if (yanit.status === 201) {
      sonucuGoster(await yanit.json());
    } else {
      hataGoster(HATA_MESAJLARI[yanit.status] ?? GENEL_HATA);
    }
  } catch (hata) {
    console.error(hata);
    hataGoster("Sunucuya ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.");
  } finally {
    gonderButon.removeAttribute("aria-busy");
    gonderButon.disabled = false;
  }
});

// 4) Başarılı yanıt: { takip_kodu, olay_id, olay_bildirim_sayisi }
function sonucuGoster(veri) {
  form.hidden = true;
  onizlemeyiTemizle();
  sonucBolumu.hidden = false;

  sonucKod.textContent = veri.takip_kodu;
  takipLinki.href = `/takip.html?kod=${encodeURIComponent(veri.takip_kodu)}`;
  kopyalaButon.textContent = "Kodu kopyala";

  if (veri.olay_bildirim_sayisi > 1) {
    sonucOrtak.textContent = `Bu konteyner için sizinle birlikte ${veri.olay_bildirim_sayisi} bildirim var.`;
    sonucOrtak.hidden = false;
  } else {
    sonucOrtak.hidden = true;
  }

  // Haritanın ya da başka bir sayfanın ilgisini çekebilir (ör. işaretçiyi kırmızı yapmak)
  document.dispatchEvent(
    new CustomEvent("bildirim-gonderildi", {
      detail: { konteynerId: Number(form.konteyner_id.value), takipKodu: veri.takip_kodu },
    })
  );
}

kopyalaButon.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(sonucKod.textContent);
    kopyalaButon.textContent = "Kopyalandı ✓";
  } catch {
    kopyalaButon.textContent = "Kopyalanamadı, kodu elle not edin";
  }
});

// Vazgeç / Kapat butonları
dialog.querySelectorAll("[data-kapat]").forEach((buton) => {
  buton.addEventListener("click", () => dialog.close());
});

dialog.addEventListener("close", onizlemeyiTemizle);
