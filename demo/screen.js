"use strict";
const byId = id => document.getElementById(id);
const options = document.body.dataset;
const protectedMode = options.auth === "yes";
const maxSize = Number(options.bytes);
const maxPixels = Number(options.pixels);
const samples = [...document.querySelectorAll("[data-example]")];
const fields = {
  given_names: "Ad", surname: "Soyad", passport_number: "Pasaport numarası",
  nationality: "Uyruk", birth_date: "Doğum tarihi", sex: "Cinsiyet",
  expiry_date: "Son geçerlilik tarihi",
};
let photo = null;
let previewUrl = null;
let result = null;
let busy = false;
let copied;

byId("limit").textContent = "JPG veya PNG · En fazla " + maxSize / 1048576 + " MB";
function notice(message = "") {
  byId("error").textContent = message;
  byId("error").hidden = !message;
}
function lock(state) {
  busy = state;
  for (const control of [...samples, byId("file"), byId("drop"), byId("run"), byId("token"), byId("reset")]) {
    control.disabled = state;
  }
}
function showJSON(show) {
  byId("fields").hidden = show;
  byId("json").hidden = !show;
  byId("jsonBtn").setAttribute("aria-pressed", String(show));
  byId("fieldsBtn").setAttribute("aria-pressed", String(!show));
}
function render(data, summary) {
  result = data;
  clearTimeout(copied);
  byId("copyBtn").disabled = !data;
  byId("copyBtn").querySelector("span").textContent = "JSON kopyala";
  byId("fields").replaceChildren();
  for (const [key, label] of Object.entries(fields)) {
    const row = document.createElement("div");
    row.className = "row";
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    const value = data?.[key];
    dd.textContent = value ?? (data ? "Okunamadı" : "—");
    if (value == null) dd.className = data ? "unknown" : "missing";
    row.append(dt, dd);
    byId("fields").append(row);
  }
  byId("json").textContent = data ? JSON.stringify(data, null, 2) : "{}";
  byId("summary").textContent = summary;
}
function reset() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  photo = null;
  byId("preview").removeAttribute("src");
  byId("preview").hidden = byId("reset").hidden = byId("fileinfo").hidden = true;
  byId("filename").textContent = "";
  byId("empty").hidden = false;
  byId("file").value = "";
  samples.forEach(button => button.setAttribute("aria-pressed", "false"));
  notice();
  render(null, "Henüz okuma yapılmadı.");
}

async function select(files, example = null) {
  if (busy) return;
  reset();
  lock(true);
  try {
    let file;
    if (example) {
      const response = await fetch("/demo/" + example.dataset.example + ".png", {redirect: "error"});
      if (!response.ok) throw new Error();
      file = await response.blob();
    } else {
      if (files.length !== 1) return notice("Tek bir fotoğraf seçin.");
      file = files[0];
    }
    if (!["image/png", "image/jpeg"].includes(file.type)) {
      return notice("Yalnızca JPG ve PNG fotoğrafları destekleniyor. Videodan net bir kare seçebilirsiniz.");
    }
    if (file.size > maxSize) return notice("Dosya boyutu sınırı aşıldı. Daha küçük bir fotoğraf seçin.");
    const preview = byId("preview");
    previewUrl = URL.createObjectURL(file);
    preview.src = previewUrl;
    await preview.decode();
    if (preview.naturalWidth * preview.naturalHeight > maxPixels) {
      reset();
      return notice("Görsel " + maxPixels / 1000000 + " megapiksel sınırını aşıyor.");
    }
    photo = file;
    byId("empty").hidden = true;
    preview.hidden = byId("reset").hidden = byId("fileinfo").hidden = false;
    byId("filename").textContent = example ? "Örnek · " + example.textContent : file.name;
    byId("size").textContent = preview.naturalWidth + " × " + preview.naturalHeight;
    if (example) example.setAttribute("aria-pressed", "true");
    byId("summary").textContent = "Fotoğraf hazır.";
  } catch {
    reset();
    notice("Fotoğraf açılamadı. Başka bir dosya deneyin.");
  } finally {
    lock(false);
  }
}

const errors = {
  401: "Erişim anahtarı geçersiz. Anahtarı kontrol edin.",
  413: "Fotoğraf sunucu sınırını aşıyor. Daha küçük bir dosya deneyin.",
  415: "Dosya biçimi desteklenmiyor. JPG veya PNG seçin.",
  422: "Görüntü çözülemedi. Tek kareli bir fotoğraf seçin.",
  429: "Çok fazla istek gönderildi. Biraz bekleyin.",
  503: "Okuyucu şu an meşgul veya hazır değil. Biraz sonra tekrar deneyin.",
};
async function run() {
  if (busy) return;
  if (!photo) return notice("Önce bir fotoğraf veya örnek seçin.");
  const key = byId("token").value.trim();
  if (protectedMode && !key) {
    byId("token").focus();
    return notice("Fotoğrafı göndermek için demo erişim anahtarını girin.");
  }
  lock(true);
  notice();
  render(null, "Okuma sürüyor…");
  const label = byId("run").querySelector("span");
  const started = performance.now();
  const seconds = () => ((performance.now() - started) / 1000).toFixed(1).replace(".", ",");
  const update = () => { label.textContent = "Okunuyor · " + seconds() + " sn"; };
  update();
  const clock = setInterval(update, 200);
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(), 180000);
  try {
    const headers = {"Content-Type": photo.type};
    if (protectedMode) headers.Authorization = "Bearer " + key;
    const response = await fetch("/v1/passports/extract", {
      method: "POST", body: photo, headers, signal: controller.signal, redirect: "error", cache: "no-store"
    });
    if (!response.ok) {
      notice(errors[response.status] || "İstek tamamlanamadı. Biraz sonra tekrar deneyin.");
      byId("summary").textContent = "Yanıt alınamadı.";
      if (response.status === 401) byId("token").value = "";
      return;
    }
    const data = await response.json();
    if (!Object.keys(fields).every(k => data[k] === null || typeof data[k] === "string")) throw new Error();
    const count = Object.keys(fields).filter(k => data[k] !== null).length;
    let summary = count + "/7 alan okundu · " + seconds() + " sn";
    summary += count === 0 ? " · Alt iki satırı net ve yansımasız çekin." : " · Tarihler YYMMDD";
    render(data, summary);
    if (matchMedia("(max-width:850px)").matches) document.querySelector(".output").scrollIntoView({block:"start"});
  } catch {
    byId("summary").textContent = "Yanıt alınamadı.";
    notice(controller.signal.aborted ? "Zaman aşımı. Tekrar deneyin." : "Servis yanıt vermedi. Bağlantınızı kontrol edin.");
  } finally {
    clearInterval(clock);
    clearTimeout(deadline);
    lock(false);
    label.textContent = "Pasaportu oku";
  }
}

byId("drop").onclick = () => byId("file").click();
byId("file").onchange = event => select(event.target.files.length ? [...event.target.files] : []);
for (const name of ["dragover", "drop"]) window.addEventListener(name, e => e.preventDefault());
byId("drop").ondragover = event => {
  event.preventDefault();
  if (!busy) byId("drop").classList.add("over");
};
byId("drop").ondragleave = () => byId("drop").classList.remove("over");
byId("drop").ondrop = event => {
  event.preventDefault();
  byId("drop").classList.remove("over");
  select([...event.dataTransfer.files]);
};
samples.forEach(button => { button.onclick = () => select([], button); });
byId("reset").onclick = () => { reset(); byId("token").value = ""; };
byId("fieldsBtn").onclick = () => showJSON(false);
byId("jsonBtn").onclick = () => showJSON(true);
byId("run").onclick = run;
byId("token").onkeydown = event => { if (event.key === "Enter") run(); };
byId("copyBtn").onclick = async () => {
  if (!result) return;
  try {
    await navigator.clipboard.writeText(JSON.stringify(result, null, 2));
    const label = byId("copyBtn").querySelector("span");
    label.textContent = "Kopyalandı";
    clearTimeout(copied);
    copied = setTimeout(() => { label.textContent = "JSON kopyala"; }, 2000);
  } catch {
    showJSON(true);
    notice("Kopyalama izni yok. JSON metnini seçip elle kopyalayabilirsiniz.");
  }
};
async function ready() {
  const health = byId("health");
  try {
    const r = await fetch("/ready", {cache:"no-store", redirect:"error"});
    if (!r.ok || (await r.json()).status !== "ready") throw new Error();
    health.textContent = "Servis hazır";
    health.className = "online";
  } catch {
    health.textContent = "Servis hazır değil";
    health.className = "";
  }
}
window.addEventListener("pagehide", () => { byId("token").value = ""; reset(); });
reset();
ready();
