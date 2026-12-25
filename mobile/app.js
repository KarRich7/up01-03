"use strict";
// Справочник импортирован из версии для телефона, применённой в паре 27.
const reference = {
  "rates": {
    "Кладка": 2800,
    "Монолит": 4500,
    "Кровля": 1900,
    "Фасад": 3200,
    "Благоустройство": 900
  },
  "height_multiplier": 2
};
const $ = id => document.getElementById(id);
const form = $("calc");
const storageKey = "contour:history-journal:03";
let records = {history: [], journal: []};
let storageAvailable = true;

function save(next) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(next));
  } catch {
    storageAvailable = false;
    $("storage-warning").hidden = false;
  }
  records = next;
  render();
}

function show(name) {
  for (const id of ["calculator", "scanner", "journal", "sender", "import"]) $(id).hidden = name !== id;
  window.scrollTo(0, 0);
}

function message(text, reject = false) {
  $("result").hidden = !text;
  $("result").textContent = text;
  $("result").classList.toggle("error", reject);
}

function span(text, style) {
  const part = document.createElement("span");
  part.className = style;
  part.textContent = text;
  return part;
}

function render() {
  $("history").replaceChildren();
  $("entries").replaceChildren();
  $("empty").hidden = !!records.history.length;
  $("no-log").hidden = !!records.journal.length;
  for (const text of records.history) {
    const li = document.createElement("li");
    const split = text.lastIndexOf(" — ");
    if (split < 0) li.textContent = text;
    else li.append(span(text.slice(0, split) + " — ", "time"), span(text.slice(split + 3), "money"));
    $("history").append(li);
  }
  for (const text of records.journal) {
    const li = document.createElement("li");
    li.className = text.startsWith("[ERROR]") ? "log-entry bad" : "log-entry";
    const split = text.indexOf(" ");
    if (split < 0) li.textContent = text;
    else li.append(span(text.slice(0, split), "level"), text.slice(split));
    $("entries").append(li);
  }
}

function timePrefix(employee) {
  const t = new Date();
  const clock = [t.getHours(), t.getMinutes()].map(n => String(n).padStart(2, "0")).join(":");
  return employee ? clock + ", " + employee : clock;
}

function calculate(work, quantity, mark) {
  if (!Object.hasOwn(reference.rates, work) || !/^[+]?\d+$/.test(quantity)) return null;
  if (mark !== "обычно" && mark !== "высотные") return null;
  const count = BigInt(quantity);
  if (count < 1n) return null;
  const multiplier = mark === "высотные" ? reference.height_multiplier : 1;
  return "Строка сметы: " + count * BigInt(reference.rates[work] * multiplier);
}

form.addEventListener("submit", e => {
  e.preventDefault();
  const [work, volume, mark, employee] = ["work","volume","mark","employee"].map(key => form.elements[key].value.trim());
  const amount = calculate(work, volume, mark);
  const answer = amount || "Ввод не принят";
  const line = [timePrefix(employee), work, volume, mark].join(", ") + " — " + answer;
  save({
    history: amount ? [...records.history, line] : records.history,
    journal: [...records.journal, (amount ? "[INFO] " : "[ERROR] ") + line]
  });
  message(answer, !amount);
});

$("clear").onclick = () => {
  const employee = form.elements.employee.value.trim();
  save({history: [], journal: [...records.journal, "[INFO] " + timePrefix(employee) + " — История очищена"]});
  form.reset();
  for (const field of form.querySelectorAll("input")) field.value = "";
  message("");
};

$("open-log").onclick = () => show("journal");
$("back").onclick = () => show("calculator");
for (const work of Object.keys(reference.rates)) $("works").append(new Option(work,work));
try {
  const saved = JSON.parse(localStorage.getItem(storageKey) || "null");
  if (saved && ["history","journal"].every(k => Array.isArray(saved[k]) && saved[k].every(s => typeof s === "string"))) records = saved;
  localStorage.setItem(storageKey,JSON.stringify(records));
} catch {
  storageAvailable = false;
  $("storage-warning").hidden = false;
}
render();

// Формат зафиксирован компьютерной версией v0.2.2_dev.
// Между повторами сохраняются только полученные куски текущего сеанса.
let session, stream, timer, generation = 0;
const video = $("camera");
const canvas = $("canvas");
const context = canvas.getContext("2d", {willReadFrequently:true});

function stopCamera() {
  ++generation;
  clearTimeout(timer);
  if (stream) stream.getTracks().forEach(track => track.stop());
  stream = null;
  video.srcObject = null;
  video.hidden = true;
}

function resetSession() {
  session = {total:null, parts:new Map(), end:false, next:1, highest:0, complete:false};
  $("meter").max = 1;
  $("meter").value = 0;
  $("progress").textContent = "Ждём начало";
  $("count").textContent = "";
  $("notice").textContent = "";
  $("confirm").hidden = true;
  $("retry").hidden = true;
  $("photos").value = "";
}

function finishTransfer() {
  const next = {history:[], journal:[]};
  for (let i=1; i<=session.total; ++i) {
    const part = session.parts.get(i);
    if (!part) return;
    next[part.source].push(part.text);
  }
  save(next);
  stopCamera();
  session = null;
  show("calculator");
  message(storageAvailable ? "Передача завершена" : "Передача завершена. Записи доступны до закрытия страницы.");
  $("history").scrollTop = 0;
}

function receive(frame) {
  if (!session || session.complete || !frame || !Number.isSafeInteger(frame.total) ||
      frame.total < 0 || frame.total > 100000) return;
  if (frame.type === "start") {
    if (session.total !== frame.total) {
      resetSession();
      session.total = frame.total;
      $("meter").max = Math.max(1,frame.total);
    }
  } else if (session.total === null) {
    $("progress").textContent = "Ждём начало";
    $("notice").textContent = "Оставьте камеру наведённой. Компьютер повторит показ.";
    return;
  } else if (frame.total !== session.total) {
    $("notice").textContent = "Число кусков изменилось. Дождитесь начала нового цикла.";
    return;
  } else if (frame.type === "part") {
    const i = frame.index;
    if (!Number.isSafeInteger(i) || i < 1 || i > session.total ||
        !["history","journal"].includes(frame.source) || typeof frame.text !== "string" ||
        !frame.text.trim() || frame.text.length > 4096 || /[\u0000\r\n]/.test(frame.text)) return;
    const old = session.parts.get(i);
    if (old && (old.source !== frame.source || old.text !== frame.text)) {
      resetSession();
      $("notice").textContent = "Набор записей сменился. Дождитесь кода начала.";
      return;
    }
    session.parts.set(i,frame);
    session.highest = Math.max(i,session.highest);
    while (session.parts.has(session.next)) ++session.next;
  } else if (frame.type === "end") {
    session.end = true;
  } else return;
  const missing = session.next <= session.total;
  $("meter").value = session.parts.size;
  $("count").textContent = "Принято: " + session.parts.size + " из " + session.total;
  $("notice").textContent = "";
  if (missing) {
    $("progress").textContent = "Ждём кусок " + session.next;
    if (session.end || session.highest > session.next) {
      $("notice").textContent = "Код пропущен. При следующем показе камера считает его снова.";
    }
  } else if (!session.end) {
    $("progress").textContent = "Ждём конец";
  } else {
    session.complete = true;
    stopCamera();
    if (records.history.length || records.journal.length) {
      $("progress").textContent = "Все куски получены";
      $("confirm").hidden = false;
      $("retry").hidden = true;
    } else finishTransfer();
  }
}

function scanImage(source,w,h) {
  if (!w || !h || !session || session.complete) return;
  const scale = Math.min(1,980 / Math.max(w,h));
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  context.drawImage(source,0,0,canvas.width,canvas.height);
  const frame = context.getImageData(0,0,canvas.width,canvas.height);
  const code = jsQR(frame.data,frame.width,frame.height,{inversionAttempts:"dontInvert"});
  if (!code) return;
  try {
    const raw = new TextDecoder("utf-8",{fatal:true}).decode(new Uint8Array(code.binaryData));
    if (raw.startsWith(shareBase)) {
      if (!session.readingLink) {
        const currentSession = session;
        session.readingLink = true;
        previewSnapshot(raw.slice(shareBase.length)).finally(() => {
          if (currentSession === session) currentSession.readingLink = false;
        });
      }
    } else receive(JSON.parse(raw));
  } catch {
    $("notice").textContent = "Наведите камеру на код программы расчёта сметы.";
  }
}

function tick(id) {
  if (id !== generation || !session || session.complete || !stream) return;
  if (video.readyState >= 2 && !document.hidden) {
    try { scanImage(video,video.videoWidth,video.videoHeight); }
    catch { $("notice").textContent = "Приблизьте камеру к коду и удерживайте телефон ровно."; }
  }
  if (id===generation) timer=setTimeout(()=>tick(id),180);
}

async function startCamera() {
  stopCamera();
  const id = generation;
  $("retry").hidden = true;
  $("notice").textContent = "Разрешите доступ к камере в браузере.";
  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error("unsupported");
    const camera=await navigator.mediaDevices.getUserMedia({
      audio:false,video:{facingMode:{ideal:"environment"},width:{ideal:1280},height:{ideal:960}}
    });
    if (id!==generation) {
      camera.getTracks().forEach(t=>t.stop());
      return;
    }
    stream=camera;
    video.hidden=false;
    video.srcObject=stream;
    await video.play();
    if(id!==generation) return;
    $("notice").textContent = "";
    tick(id);
  } catch (error) {
    if (id!==generation) return;
    stopCamera();
    $("retry").hidden=false;
    $("notice").textContent = error.name==="NotAllowedError"
      ? "Разрешите камеру в настройках сайта в Chrome или Safari, затем нажмите «Открыть камеру снова»."
      : "Камера недоступна. Откройте ссылку HTTPS в Chrome или Safari. Можно также выбрать снимки QR-кодов.";
  }
}

$("receive").onclick = () => {resetSession();show("scanner");startCamera();};
$("stop").onclick = () => {stopCamera();session=null;show("calculator");};
$("replace").onclick = () => {if(session && session.complete) finishTransfer();};
$("retry").onclick = startCamera;
window.addEventListener("pagehide",stopCamera);
document.addEventListener("visibilitychange",()=>{
  if (!session || session.complete) return;
  if (document.hidden) stopCamera();
  else if (!stream) $("retry").hidden=false;
});
$("photos").onchange=async e=>{
  const files=Array.from(e.target.files);
  if(!files.length || !session || session.complete) return;
  stopCamera();
  const id=generation;
  $("retry").hidden=false;
  $("notice").textContent="";
  for(const file of files) {
    if (!session || id!==generation || session.complete) break;
    const src=URL.createObjectURL(file);
    try {
      const photo=new Image();
      photo.src=src;
      await photo.decode();
      if (id===generation) scanImage(photo,photo.naturalWidth,photo.naturalHeight);
    } catch { $("notice").textContent="Не удалось прочитать фотографию. Выберите более чёткий снимок."; }
    finally {URL.revokeObjectURL(src);}
  }
  e.target.value="";
};

if (location.protocol !== "file:" && "serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js").then(()=>navigator.serviceWorker.ready)
    .then(()=>{$("offline").textContent="Доступно без сети";})
    .catch(()=>{$("offline").textContent="Для повторного открытия нужна сеть";});
} else {
  $("offline").textContent="Локальный режим";
}
