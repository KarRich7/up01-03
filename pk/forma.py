import base64
import zlib
from getpass import getuser
import json
import tkinter as tk

import raschet


def employee_name():
    try:
        return getuser()
    except (OSError, ImportError):
        return ""


def start():
    result = raschet.calculate_request(
        work_field.get(), volume_field.get(), mark_field.get(), employee_field.get()
    )
    result_label.config(text=result.message)
    if result.history_line is not None:
        history_list.insert("end", result.history_line)
        history_list.see("end")
        history_status.config(text="")
    if result.status:
        history_status.config(text=result.status)


def clear_history():
    cleared, status = raschet.clear_history(employee_field.get())
    if cleared:
        history_list.delete(0, "end")
        history_status.config(text="История пуста")
    if status:
        history_status.config(text=status)


def load_history():
    history_lines, status = raschet.load_history()
    if history_lines:
        history_list.insert("end", *history_lines)
        history_status.config(text="")
    if status:
        history_status.config(text=status)


def qr_picture(frame, parent, max_size=400):
    try:
        import qrcode
    except ImportError as error:
        raise RuntimeError("Установите qrcode командой python -m pip install qrcode") from error

    text = frame if isinstance(frame, str) else json.dumps(frame, ensure_ascii=False, separators=(",", ":"))
    payload = text.encode("utf-8")
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(payload, optimize=0)
    try:
        qr.make(fit=True)
    except qrcode.exceptions.DataOverflowError as error:
        raise ValueError("Запись слишком длинная для одного QR-кода") from error

    matrix = qr.get_matrix()
    size = len(matrix)
    code = tk.PhotoImage(master=parent, width=size, height=size)
    rows = ["{" + " ".join("#000000" if bit else "#ffffff" for bit in row) + "}" for row in matrix]
    code.put(" ".join(rows))
    return code.zoom(max(2, max_size // size))


def open_phone_site():
    address = "https://karrich7.github.io/up01-03/"
    popup = tk.Toplevel(window)
    popup.withdraw()
    popup.title("Открыть сайт на телефоне")
    popup.transient(window)
    popup.configure(bg="white")
    popup.resizable(False, False)
    try:
        code = qr_picture(address, popup)
    except (RuntimeError, ValueError) as error:
        popup.destroy()
        history_status.config(text=str(error))
        return
    tk.Label(popup, text="Откройте камеру телефона", font=("Segoe UI", 15, "bold"), bg="white").pack(pady=(15, 2))
    tk.Label(popup, text="Наведите на код и нажмите на ссылку.", font=("Segoe UI", 11), bg="white").pack()
    label = tk.Label(popup, image=code, bg="white", borderwidth=0)
    label.image = code
    label.pack(padx=16)
    tk.Label(popup, text=address, bg="white", fg="#084f45", font=("Segoe UI", 11)).pack(pady=(1, 10))
    tk.Button(popup, text="Закрыть", command=popup.destroy).pack(pady=(0, 15))
    popup.bind("<Escape>", lambda event: popup.destroy())
    popup.deiconify()


def estimate_link(hist, log):
    text = json.dumps([hist, log], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(text) > 262144:
        return None
    content = zlib.compress(text, level=9)
    if len(content) > 1200:
        return None
    token = base64.urlsafe_b64encode(content).decode("ascii").rstrip("=")
    return "https://karrich7.github.io/up01-03/#s=z" + token


def transfer_to_phone():
    try:
        frames = tuple(raschet.transfer_frames())
    except (OSError, UnicodeError):
        history_status.config(text="Не удалось прочитать историю или журнал")
        return

    rows = {"history": [], "journal": []}
    for _, piece in frames[1:-1]:
        rows[piece["source"]].append(piece["text"])
    history, journal = rows["history"], rows["journal"]
    if not history and not journal:
        history_status.config(text="Сначала выполните расчёт, затем начните передачу.")
        return

    dialog = tk.Toplevel(window)
    dialog.title("Контур — передача на телефон")
    dialog.transient(window)
    dialog.resizable(False, False)
    dialog.configure(bg="white")
    switch = tk.Frame(dialog, bg="white")
    switch.pack(pady=(13, 6))
    hint = tk.Label(dialog, text="", bg="white", font=("Segoe UI", 10), wraplength=480)
    hint.pack()
    side = max(270, min(470, window.winfo_screenheight() - 320))
    screen = tk.Label(dialog, bg="white", borderwidth=0, width=side, height=side)
    blank = tk.PhotoImage(master=dialog, width=side, height=side)
    screen.configure(image=blank)
    screen.pack(padx=20, pady=4)
    subtitle = tk.Label(dialog, text="", font=("Segoe UI", 14, "bold"), fg="#084f45", bg="white", wraplength=470)
    subtitle.pack()
    summary = tk.Label(dialog, text="", bg="white", font=("Segoe UI", 10))
    summary.pack()
    options = tk.Frame(dialog, bg="white")
    options.pack(pady=(9, 15))
    timer = None

    def cancel_timer():
        nonlocal timer
        if timer is not None:
            dialog.after_cancel(timer)
            timer = None

    def stop():
        cancel_timer()
        dialog.destroy()
        transfer_button.config(state="normal")

    def draw(value):
        try:
            code = qr_picture(value, dialog, side)
        except (RuntimeError, ValueError) as error:
            screen.config(image=blank)
            screen.image = blank
            subtitle.config(text=str(error))
            return False
        screen.config(image=code)
        screen.image = code
        return True

    def choose(split):
        cancel_timer()
        single_button.config(state="normal" if split else "disabled")
        loop_button.config(state="disabled" if split else "normal")
        limited.pack_forget()

    def single(last_only=False):
        choose(False)
        selected = history
        notes = journal
        if last_only and history:
            selected = history[-1:]
            notes = [x for x in journal if x == "[INFO] " + selected[0]][-1:]
        hint.config(text="На iPhone откройте обычную Камеру. Наведите её на код и нажмите ссылку.")
        link = estimate_link(selected, notes)
        if link is None:
            screen.config(image=blank)
            screen.image = blank
            subtitle.config(text="Все записи не помещаются в один код")
            summary.config(text="Для всей истории и журнала выберите «По частям».")
        elif draw(link):
            subtitle.config(text="Последний расчёт" if last_only else "Один QR-код")
            summary.config(text=f"История: {len(selected)} · Журнал: {len(notes)}")
        if history and (len(history) > 1 or len(journal) > 1):
            limited.config(text="Показать все записи" if last_only else "Только последний расчёт",
                           command=lambda: single(not last_only))
            limited.pack(side="left", before=close, padx=4)

    def repeat(index=0):
        nonlocal timer
        if index == 0:
            choose(True)
            hint.config(text="На телефоне откройте сайт и нажмите «Принять с компьютера».")
            summary.config(text="Код меняется каждые 2 секунды. После конца показ повторится.")
        label, frame = frames[index]
        if draw(frame):
            subtitle.config(text=label)
            timer = dialog.after(2000, repeat, (index + 1) % len(frames))

    transfer_button.config(state="disabled")
    dialog.protocol("WM_DELETE_WINDOW", stop)
    dialog.bind("<Escape>", lambda event: stop())
    single_button = tk.Button(switch, text="Один QR", command=single, width=16)
    single_button.pack(side="left", padx=4)
    loop_button = tk.Button(switch, text="По частям", command=repeat, width=16)
    loop_button.pack(side="left", padx=4)
    limited = tk.Button(options)
    close = tk.Button(options, text="Закрыть", command=stop)
    close.pack(side="left", padx=4)
    single()


window = tk.Tk()
window.title("Строительная компания Контур")
window.geometry("780x440")
window.minsize(680, 390)

tk.Label(window, text="Строка сметы").pack(pady=(8, 0))

tk.Label(window, text="Сотрудник").pack()
employee_field = tk.Entry(window)
employee_field.insert(0, employee_name())
employee_field.pack()

tk.Label(window, text="Работа").pack()
work_field = tk.Entry(window)
work_field.pack()

tk.Label(window, text="Объём").pack()
volume_field = tk.Entry(window)
volume_field.pack()

tk.Label(window, text="Пометка").pack()
mark_field = tk.Entry(window)
mark_field.pack()

buttons = tk.Frame(window)
buttons.pack(pady=(8, 2))
calculate_button = tk.Button(buttons, text="Рассчитать", command=start)
calculate_button.pack(side="left", padx=4)
clear_button = tk.Button(buttons, text="Очистить", command=clear_history)
clear_button.pack(side="left", padx=4)
transfer_button = tk.Button(buttons, text="Передать на телефон", command=transfer_to_phone)
transfer_button.pack(side="left", padx=4)
site_button = tk.Button(buttons, text="Открыть сайт на телефоне", command=open_phone_site)
site_button.pack(side="left", padx=4)

result_label = tk.Label(window, text="")
result_label.pack()

tk.Label(window, text="История").pack(pady=(6, 0))
history_status = tk.Label(window, text="История пуста")
history_status.pack()

history_box = tk.Frame(window)
history_box.pack(fill="both", expand=True, padx=16, pady=(0, 12))
history_box.columnconfigure(0, weight=1)
history_box.rowconfigure(0, weight=1)

history_list = tk.Listbox(history_box, height=5, font="TkFixedFont")
history_list.grid(row=0, column=0, sticky="nsew")
vertical_scroll = tk.Scrollbar(history_box, orient="vertical", command=history_list.yview)
vertical_scroll.grid(row=0, column=1, sticky="ns")
horizontal_scroll = tk.Scrollbar(history_box, orient="horizontal", command=history_list.xview)
horizontal_scroll.grid(row=1, column=0, sticky="ew")
history_list.config(yscrollcommand=vertical_scroll.set, xscrollcommand=horizontal_scroll.set)

load_history()


if __name__ == "__main__":
    window.mainloop()
