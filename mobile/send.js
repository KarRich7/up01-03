// Два вида кодов: ссылка для входа и записи в формате pk v0.2.2_dev.
qrcode.stringToBytes = qrcode.stringToBytesFuncs["UTF-8"];

function displayCode(canvas, value) {
  const qr = qrcode(0, "M");
  qr.addData(value, "Byte");
  qr.make();
  const count = qr.getModuleCount();
  const margin = 4;
  const scale = Math.max(4, Math.floor(1000 / (count + margin * 2)));
  canvas.width = canvas.height = (count + margin * 2) * scale;
  const pen = canvas.getContext("2d");
  pen.fillStyle = "#fff";
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.fillStyle = "#000";
  for (let y = 0; y < count; ++y) {
    for (let x = 0; x < count; ++x) {
      if (qr.isDark(y, x)) pen.fillRect((x + margin) * scale, (y + margin) * scale, scale, scale);
    }
  }
}

function showHelp(open) {
  $("help").hidden = !open;
  $("help-open").setAttribute("aria-expanded", String(open));
  if (open) requestAnimationFrame(() => $("help").scrollIntoView({block:"nearest"}));
  if (open && !$("site-code").dataset.ready) {
    displayCode($("site-code"), $("site-link").href);
    $("site-code").dataset.ready = "1";
  }
}

$("help-open").onclick = () => showHelp($("help").hidden);

function buildFrames(data) {
  const total = data.history.length + data.journal.length;
  if (total > 100000) throw new Error("Слишком много записей для передачи.");
  const parts = [{type: "start", total}];
  for (const source of ["history", "journal"]) {
    for (const text of data[source]) {
      parts.push({type: "part", index: parts.length, total, source, text});
    }
  }
  parts.push({type: "end", total});
  return parts;
}

let transfer = null;
function stopTransfer() {
  if (!transfer) return;
  clearTimeout(transfer.timer);
  transfer = null;
  $("send-code").getContext("2d").clearRect(0, 0, $("send-code").width, $("send-code").height);
  show("calculator");
  $("send").focus({preventScroll:true});
}

function showPart(index) {
  if (!transfer || !transfer.legacy) return;
  const frames = transfer.frames;
  clearTimeout(transfer.timer);
  transfer.index = (index + frames.length) % frames.length;
  const frame = frames[transfer.index];
  try {
    displayCode($("send-code"), JSON.stringify(frame));
  } catch {
    stopTransfer();
    message("Запись слишком длинная для одного QR-кода. Сократите ввод и начните передачу заново.", true);
    return;
  }
  const caption = frame.type === "start" ? "Начало" : frame.type === "end" ? "Конец"
    : "Кусок " + frame.index + " из " + frame.total;
  $("send-label").textContent = caption;
  $("send-count").textContent = "История: " + transfer.history + " · Журнал: " + transfer.journal;
  $("pause-send").textContent = transfer.paused ? "Продолжить" : "Пауза";
  $("send-speed").textContent = transfer.paused
    ? "Показ остановлен. Можно выбрать нужный код."
    : "Смена каждые 2 секунды. После конца показ повторится.";
  if (!transfer.paused) transfer.timer = setTimeout(() => showPart(transfer.index + 1), 2000);
}

$("send").onclick = () => {
  if (!records.history.length && !records.journal.length) {
    message("Сначала сделайте расчёт. Потом нажмите «Передать на телефон».", true);
    return;
  }
  try {
    transfer = {frames: buildFrames(records), snapshot: records, request: 0, legacy: false, index: 0, paused: false, timer: null,
      history: records.history.length, journal: records.journal.length};
  } catch (e) {
    message(e.message, true);
    return;
  }
  showHelp(false);
  show("sender");
  $("close-send").focus({preventScroll:true});
  selectFormat(false);
};
$("pause-send").onclick = () => {
  transfer.paused = !transfer.paused;
  showPart(transfer.index);
};
function stepBy(step) {
  transfer.paused = true;
  showPart(transfer.index + step);
}
$("previous-code").onclick = () => stepBy(-1);
$("next-code").onclick = () => stepBy(1);
$("close-send").onclick = stopTransfer;
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && transfer) stopTransfer();
});
window.addEventListener("pagehide", stopTransfer);
document.addEventListener("visibilitychange", () => {
  if (transfer && transfer.legacy && document.hidden) {
    transfer.paused = true;
    showPart(transfer.index);
  }
});

// Ссылка передаёт обе коллекции только в части после #.
// Форматы: z — zlib/deflate, u — UTF-8 для браузеров без CompressionStream.
const shareBase = $("site-link").href + "#s=";
const packedLimit = 1200;
const rawLimit = 262144;

function readSnapshot(data) {
  if (!Array.isArray(data) || data.length !== 2 ||
      data.some(list => !Array.isArray(list) || !list.every(s => typeof s === "string" &&
        s.trim() && s.length <= 4096 && !/[\u0000\r\n]/.test(s)))) {
    throw new Error("Проверьте записи. Код содержит недопустимые строки.");
  }
  if (!(data[0].length + data[1].length)) throw new Error("Нет записей для передачи.");
  return {history: data[0], journal: data[1]};
}

async function transformBytes(bytes, transform) {
  const reader = new Blob([bytes]).stream().pipeThrough(transform).getReader();
  const chunks = [];
  let length = 0;
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      length += value.length;
      if (length > rawLimit) {
        await reader.cancel();
        throw new Error("Набор записей слишком большой.");
      }
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  const output = new Uint8Array(length);
  let offset = 0;
  for (const chunk of chunks) {
    output.set(chunk, offset);
    offset += chunk.length;
  }
  return output;
}

async function snapshotURL(snapshot) {
  const data = [snapshot.history, snapshot.journal];
  readSnapshot(data);
  const plain = new TextEncoder().encode(JSON.stringify(data));
  if (plain.length > rawLimit) return null;
  let bytes = plain, format = "u";
  if (typeof CompressionStream === "function") {
    const packed = await transformBytes(plain, new CompressionStream("deflate"));
    if (packed.length < plain.length) {
      bytes = packed;
      format = "z";
    }
  }
  if (bytes.length > packedLimit) return null;
  const encoded = btoa(String.fromCharCode(...bytes)).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
  return shareBase + format + encoded;
}

async function decodeSnapshot(key) {
  if (!/^[zu][A-Za-z0-9_-]{1,1600}$/.test(key)) throw new Error("Код повреждён. Считайте его ещё раз.");
  const text = atob(key.slice(1).replace(/-/g,"+").replace(/_/g,"/"));
  let bytes = Uint8Array.from(text, ch => ch.charCodeAt(0));
  if (key[0] === "z") {
    if (typeof DecompressionStream !== "function") {
      throw new Error("Откройте ссылку в обновлённом браузере или выберите «По частям» на ПК.");
    }
    bytes = await transformBytes(bytes, new DecompressionStream("deflate"));
  }
  const json = new TextDecoder("utf-8",{fatal:true}).decode(bytes);
  return readSnapshot(JSON.parse(json));
}

let pendingImport = null;
let importID = 0;
async function previewSnapshot(key) {
  const id = ++importID;
  const originalSession = session;
  let incoming;
  try { incoming = await decodeSnapshot(key); }
  catch (error) {
    if (id !== importID || originalSession !== session) return;
    if (session) $("notice").textContent = "Не удалось открыть данные. Повторите сканирование.";
    else message(error.message.startsWith("Откройте ссылку") ? error.message :
      "Код не прочитан. Откройте ссылку заново или отсканируйте код ещё раз.", true);
    return;
  }
  if (id !== importID || originalSession !== session) return;
  stopCamera();
  session = null;
  stopTransfer();
  showHelp(false);
  pendingImport = incoming;
  show("import");
  $("import-count").textContent = "История: " + incoming.history.length + " · Журнал: " + incoming.journal.length;
  const entries = incoming.history.length ? incoming.history : incoming.journal;
  $("import-lines").replaceChildren(...entries.slice(0,8).map(text => {
    const li = document.createElement("li");
    li.textContent = text;
    return li;
  }));
  $("import-more").textContent = entries.length > 8 ? "Показаны первые 8 записей." : "";
  const replacing = !!(records.history.length || records.journal.length);
  $("import-warning").hidden = !replacing;
  $("import-save").textContent = replacing ? $("replace").textContent : "Сохранить на телефоне";
}

function readIncomingLink() {
  if (!location.hash.startsWith("#s=")) return;
  const key = location.hash.slice(3);
  try { history.replaceState(null, "", location.pathname + location.search); }
  catch { /* Для локального файла некоторые браузеры запрещают замену адреса. */ }
  previewSnapshot(key);
}

$("import-save").onclick = () => {
  if (!pendingImport) return;
  save(pendingImport);
  pendingImport = null;
  $("import-lines").replaceChildren();
  show("calculator");
  $("history").scrollTop = 0;
  message(storageAvailable ? "Передача завершена" : "Записи доступны до закрытия страницы.");
};
$("import-cancel").onclick = () => {
  ++importID;
  pendingImport = null;
  $("import-lines").replaceChildren();
  show("calculator");
};
window.addEventListener("hashchange", readIncomingLink);
readIncomingLink();

async function selectFormat(legacy, recent = false) {
  const active = transfer;
  clearTimeout(active.timer);
  const number = ++active.request;
  active.legacy = legacy;
  active.recent = recent;
  $("one-mode").setAttribute("aria-pressed", String(!legacy));
  $("series-mode").setAttribute("aria-pressed", String(legacy));
  $("extra-controls").hidden = !legacy;
  $("recent-send").hidden = true;
  $("send-code").hidden = false;
  $("send-speed").textContent = "";
  $("send-label").textContent = "";
  $("send-count").textContent = "";
  if (legacy) {
    $("send-tip").textContent = "На телефоне откройте сайт и нажмите «Принять с компьютера». Держите камеру наведённой до конца.";
    active.paused = false;
    showPart(0);
    return;
  }
  $("send-tip").textContent = "На iPhone откройте обычную Камеру, наведите на код и нажмите на ссылку.";
  const subset = recent ? latestCalculation(active.snapshot) : active.snapshot;
  $("send-count").textContent = "История: " + subset.history.length + " · Журнал: " + subset.journal.length;
  $("send-code").hidden = true;
  $("send-code").width = 1;
  $("send-label").textContent = "Готовим QR-код…";
  try {
    const url = await snapshotURL(subset);
    if (transfer !== active || active.request !== number) return;
    if (!url) throw new RangeError();
    displayCode($("send-code"), url);
    $("send-code").hidden = false;
    $("send-label").textContent = recent ? "Последний расчёт" : "Один QR-код";
    $("send-speed").textContent = "На телефоне проверьте записи и нажмите кнопку сохранения.";
  } catch {
    if (transfer !== active || active.request !== number) return;
    $("send-label").textContent = "Все записи не помещаются в один код";
    $("send-speed").textContent = "Для всей истории и журнала выберите «По частям».";
  }
  $("recent-send").hidden = active.snapshot.history.length < 1 ||
    (active.snapshot.history.length === 1 && active.snapshot.journal.length <= 1);
  $("recent-send").textContent = recent ? "Показать все записи" : "Только последний расчёт";
}

function latestCalculation(snapshot) {
  const last = snapshot.history[snapshot.history.length - 1];
  const journal = snapshot.journal.filter(line => line === "[INFO] " + last).slice(-1);
  return {history:[last],journal};
}

$("one-mode").onclick = () => selectFormat(false);
$("series-mode").onclick = () => selectFormat(true);
$("recent-send").onclick = () => selectFormat(false,!transfer.recent);
