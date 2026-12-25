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
    transfer = {frames: buildFrames(records), index: 0, paused: false, timer: null,
      history: records.history.length, journal: records.journal.length};
  } catch (e) {
    message(e.message, true);
    return;
  }
  showHelp(false);
  show("sender");
  $("close-send").focus({preventScroll:true});
  showPart(0);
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
  if (transfer && document.hidden) {
    transfer.paused = true;
    showPart(transfer.index);
  }
});
