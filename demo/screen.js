"use strict";
const byId = id => document.getElementById(id);
const options = document.body.dataset;

const maxSize = Number(options.bytes);
const maxPixels = Number(options.pixels);
const maxPhotoSize = Math.max(maxSize, 32 * 1048576);
const examples = document.querySelectorAll("[data-example]");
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
const viewport = byId("viewport");
const paper = byId("paper");
const preview = byId("preview");
const levels = [0.75, 1, 1.25, 1.5, 2, 2.5, 3];
let level = 1;
let move = null;

function fit(reset = false) {
  const scale = levels[level];
  byId("less").disabled = !photo || level === 0;
  byId("more").disabled = !photo || level === levels.length - 1;
  byId("fitBtn").disabled = !photo || level === 1;
  byId("ratio").textContent = "%" + Math.round(scale * 100);
  if (!photo || !preview.naturalWidth || !viewport.clientWidth) return;
  const width = viewport.clientWidth;
  const height = viewport.clientHeight;
  const centerX = (viewport.scrollLeft + width / 2) / viewport.scrollWidth;
  const centerY = (viewport.scrollTop + height / 2) / viewport.scrollHeight;
  const ratio = preview.naturalWidth / preview.naturalHeight;
  const fitWidth = Math.min(width * .91, width - 40, (height - 40) * ratio);
  paper.style.width = Math.round(fitWidth * scale) + "px";
  paper.style.height = Math.round(fitWidth * scale / ratio) + "px";
  viewport.classList.toggle("zoomed", scale > 1);
  viewport.scrollTo((reset ? .5 : centerX) * viewport.scrollWidth - width / 2,
                    (reset ? .5 : centerY) * viewport.scrollHeight - height / 2);
}
byId("less").onclick = () => { level--; fit(); };
byId("more").onclick = () => { level++; fit(); };
byId("fitBtn").onclick = () => { level = 1; fit(true); };
new ResizeObserver(() => fit()).observe(viewport);
viewport.onpointerdown = e => {
  if (level <= 1 || e.pointerType === "touch" || e.button !== 0) return;
  viewport.setPointerCapture(e.pointerId);
  viewport.classList.add("grabbing");
  move = {x: e.clientX + viewport.scrollLeft, y: e.clientY + viewport.scrollTop};
};
viewport.onpointermove = e => {
  if (move) viewport.scrollTo(move.x - e.clientX, move.y - e.clientY);
};
viewport.onlostpointercapture = () => {
  move = null;
  viewport.classList.remove("grabbing");
};

byId("limit").textContent = `JPEG, PNG veya HEIC · En fazla ${maxPhotoSize / 1048576} MB`;
function notice(message = "") {
  byId("error").textContent = message;
  byId("error").hidden = !message;
}
function lock(state) {
  busy = state;
  byId("run").disabled = state || !photo;
  for (const control of [...examples, byId("file"), byId("empty"), byId("reset")]) {
    control.disabled = state;
  }
}
function showJSON(show) {
  byId("fields").hidden = show;
  byId("json").hidden = !show;
  byId("jsonBtn").setAttribute("aria-pressed", String(show));
  byId("fieldsBtn").setAttribute("aria-pressed", String(!show));
}
function workspace(active) {
  byId("start").hidden = active;
  byId("workspace").hidden = !active;
}
function render(data, summary = "", detail = "") {
  result = data;
  clearTimeout(copied);
  const done = Boolean(data);
  byId("report").hidden = byId("copyBtn").hidden = document.querySelector(".tabs").hidden = !done;
  byId("workspace").classList.toggle("complete", done);
  byId("run").className = done ? "secondary" : "primary";
  byId("run").querySelector("span").textContent = done ? "Tekrar oku" : "Oku";
  byId("run").querySelector("use").setAttribute("href", done ? "#again" : "#scan");
  byId("copyBtn").querySelector("span").textContent = "JSON kopyala";
  byId("detail").hidden = !detail;
  byId("detail").textContent = detail;
  showJSON(false);
  byId("fields").replaceChildren();
  for (const [key, label] of Object.entries(done ? fields : {})) {
    const row = document.createElement("div");
    row.className = "row";
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    const value = data[key];
    dd.textContent = value ?? "Kontrol gerekli";
    if (value === null) dd.className = "unknown";
    else if (key.endsWith("_date") && value.length === 8) dd.className = "partial";
    row.append(dt, dd);
    byId("fields").append(row);
  }
  const code = byId("json");
  code.replaceChildren(data ? "{\n" : "{}");
  if (data) {
    const entries = Object.entries(data);
    entries.forEach(([key, value], i) => {
      const name = document.createElement("span");
      name.className = "name";
      name.textContent = JSON.stringify(key);
      const content = document.createElement("span");
      content.className = value === null ? "absent" : "value";
      content.textContent = JSON.stringify(value);
      code.append("  ", name, ": ", content, i === entries.length - 1 ? "\n}" : ",\n");
    });
  }
  byId("summary").textContent = summary;
}
function reset() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  photo = null;
  byId("preview").removeAttribute("src");
  workspace(false);
  byId("run").disabled = true;
  level = 1;
  fit();
  byId("filename").textContent = "";
  byId("file").value = "";
  notice();
  render(null);
}

// Inspect the actual bytes, independent of the extension and the picker MIME.
function imageType(bytes) {
  if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return "image/jpeg";
  if ([137, 80, 78, 71, 13, 10, 26, 10].every((v, i) => bytes[i] === v)) return "image/png";
  if (String.fromCharCode(...bytes.subarray(4, 8)) === "ftyp" &&
      /^(heic|heix|hevc|hevx|mif1|msf1)$/.test(String.fromCharCode(...bytes.subarray(8, 12)))) {
    return "image/heic";
  }
  return null;
}

async function smallerJpeg(image) {
  const width = image.naturalWidth, height = image.naturalHeight;
  const scale = Math.min(1, 3000 / Math.max(width, height),
    Math.sqrt(Math.min(maxPixels, 6000000) / (width * height)));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.floor(width * scale));
  canvas.height = Math.max(1, Math.floor(height * scale));
  const context = canvas.getContext("2d");
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.imageSmoothingQuality = "high";
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  try {
    return await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.94));
  } finally {
    canvas.width = canvas.height = 1;
  }
}

async function select(files, example = null) {
  if (busy) return;
  lock(true);
  let type;
  try {
    let file;
    if (example) {
      const response = await fetch(example.querySelector("img").src, {redirect: "error"});
      if (!response.ok) throw new Error();
      file = await response.blob();
    } else {
      if (files.length !== 1) return notice("Tek bir fotoğraf seçin.");
      file = files[0];
    }
    if (file.size > maxPhotoSize) {
      return notice("Dosya çok büyük. Daha küçük bir fotoğraf seçin.");
    }
    // Materialize once, before the OS can discard the temporary picker file.
    const fileBytes = new Uint8Array(await file.arrayBuffer());
    type = imageType(fileBytes);
    if (!type) return notice("JPEG, PNG veya HEIC biçiminde bir fotoğraf seçin.");
    let upload = new Blob([fileBytes], {type});
    const url = URL.createObjectURL(upload);
    const image = new Image();
    let resized = false;
    try {
      image.src = url;
      await image.decode();
      const pixels = image.naturalWidth * image.naturalHeight;
      if (type === "image/heic" || pixels > maxPixels || upload.size > maxSize) {
        upload = await smallerJpeg(image);
        resized = true;
        if (!upload || upload.size > maxSize) return notice("Daha küçük bir JPEG seçin.");
      }
    } finally {
      image.removeAttribute("src");
      URL.revokeObjectURL(url);
    }
    reset();
    photo = upload;
    previewUrl = URL.createObjectURL(photo);
    preview.src = previewUrl;
    await preview.decode();
    workspace(true);
    fit(true);
    byId("filename").textContent = example ? example.textContent.trim() : file.name;
    if (resized) byId("filename").textContent += " (JPEG’e dönüştürüldü)";
    window.scrollTo(0, 0);
  } catch {
    if (byId("workspace").hidden) reset();
    if (type === "image/heic") return notice("Bu tarayıcı HEIC fotoğrafı açamadı. Safari’de açın veya JPEG olarak paylaşın.");
    return notice("Fotoğraf açılamadı. Başka bir dosya deneyin.");
  } finally {
    if (!example) byId("file").value = "";
    lock(false);
  }
  if (example) return run();
  byId("run").focus({preventScroll: true});
}

const errors = {
  403: "Demoyu kendi sayfasında açın.",
  408: "Yükleme zaman aşımına uğradı. Tekrar deneyin.",
  413: "Fotoğraf sunucu sınırını aşıyor. Daha küçük bir dosya deneyin.",
  415: "Fotoğraf dönüştürülemedi. JPEG olarak kaydedip tekrar seçin.",
  422: "Görüntü çözülemedi. Tek kareli bir fotoğraf seçin.",
  429: "Çok fazla istek gönderildi. Biraz bekleyin.",
  503: "Okuyucu şu an meşgul veya hazır değil. Biraz sonra tekrar deneyin.",
};
async function run() {
  if (busy) return;
  if (!photo) return notice("Fotoğraf seçin.");
  lock(true);
  notice();
  render(null);
  byId("workspace").setAttribute("aria-busy", "true");
  paper.classList.add("scanning");
  const label = byId("run").querySelector("span");
  const started = performance.now();
  const seconds = () => ((performance.now() - started) / 1000).toFixed(1).replace(".", ",");
  const update = () => { label.textContent = "Okunuyor · " + seconds() + " sn"; };
  update();
  const clock = setInterval(update, 200);
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(), 180000);
  try {
    async function send(blob) {
      const body = new Uint8Array(await blob.arrayBuffer());
      const mime = imageType(body);
      if (mime !== "image/jpeg" && mime !== "image/png") throw new Error("Invalid upload");
      const headers = {"Content-Type": mime, "X-Passport-Demo": "1"};
      return fetch("/demo/read", {
        method: "POST", body, headers, signal: controller.signal, redirect: "error", cache: "no-store"
      });
    }
    let response = await send(photo);
    if (response.status === 415) {
      const converted = await smallerJpeg(preview);
      if (converted && converted.size <= maxSize) response = await send(converted);
    }
    if (!response.ok) {
      notice(errors[response.status] || "İstek tamamlanamadı. Biraz sonra tekrar deneyin.");
      return;
    }
    const data = await response.json();
    if (!Object.keys(fields).every(k => data[k] === null || typeof data[k] === "string")) throw new Error();
    const count = Object.keys(fields).filter(k => data[k] !== null).length;
    const summary = count + "/" + Object.keys(fields).length + " · " + seconds() + " sn";
    const shortYear = [data.birth_date, data.expiry_date].some(value => value?.length === 8);
    const detail = !count ? "Alt iki satırı net çekin." : shortYear ? "Yüzyıl doğrulanamadı (GG.AA.YY)." : "";
    render(data, summary, detail);
    byId("fieldsBtn").focus({preventScroll: true});
    if (matchMedia("(max-width:850px)").matches) document.querySelector(".output").scrollIntoView({block:"start"});
  } catch {
    notice(controller.signal.aborted ? "Zaman aşımı. Tekrar deneyin." : "Servis yanıt vermedi. Bağlantınızı kontrol edin.");
  } finally {
    paper.classList.remove("scanning");
    clearInterval(clock);
    clearTimeout(deadline);
    lock(false);
    byId("workspace").removeAttribute("aria-busy");
    if (!result) render(null);
  }
}

byId("empty").onclick = () => byId("file").click();
for (const example of examples) example.onclick = () => select([], example);
byId("file").onchange = event => {
  if (event.target.files.length) select([...event.target.files]);
};
for (const name of ["dragover", "drop"]) window.addEventListener(name, e => e.preventDefault());
byId("drop").ondragover = event => {
  event.preventDefault();
  if (!busy) byId("drop").classList.add("over");
};
byId("drop").ondragleave = event => {
  if (!byId("drop").contains(event.relatedTarget)) byId("drop").classList.remove("over");
};
byId("drop").ondrop = event => {
  event.preventDefault();
  byId("drop").classList.remove("over");
  select([...event.dataTransfer.files]);
};
byId("reset").onclick = () => {
  reset();
  byId("empty").focus({preventScroll:true});
  window.scrollTo(0, 0);
};
byId("fieldsBtn").onclick = () => showJSON(false);
byId("jsonBtn").onclick = () => showJSON(true);
byId("run").onclick = run;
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
window.addEventListener("pagehide", reset);
reset();
