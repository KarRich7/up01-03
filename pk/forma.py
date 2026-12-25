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


def qr_picture(frame, parent):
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
    return code.zoom(max(2, 400 // size))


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


def transfer_to_phone():
    try:
        frames = tuple(raschet.transfer_frames())
    except (OSError, UnicodeError):
        history_status.config(text="Не удалось прочитать историю или журнал")
        return

    dialog = tk.Toplevel(window)
    dialog.title("Контур — передача на телефон")
    dialog.resizable(False, False)
    dialog.transient(window)
    dialog.configure(bg="white")
    tk.Label(dialog, text="Передать на телефон", font=("Segoe UI", 15, "bold"), bg="white").pack(pady=(13, 1))
    tk.Label(dialog, text="Код меняется каждые 2 секунды", font=("Segoe UI", 10), bg="white").pack()
    blank = tk.PhotoImage(master=dialog, width=410, height=410)
    image_label = tk.Label(dialog, bg="white", image=blank, borderwidth=0, width=410, height=410)
    image_label.pack(padx=18, pady=(6, 2))
    part_label = tk.Label(dialog, font=("Segoe UI", 15, "bold"), fg="#084f45", bg="white")
    part_label.pack()
    timer = None

    def stop():
        if timer is not None:
            dialog.after_cancel(timer)
        dialog.destroy()
        transfer_button.config(state="normal")

    def show_frame(index):
        nonlocal timer
        label, frame = frames[index]
        try:
            image = qr_picture(frame, dialog)
        except (RuntimeError, ValueError) as error:
            stop()
            history_status.config(text=str(error))
            return
        image_label.config(image=image)
        image_label.image = image
        part_label.config(text=label)
        timer = dialog.after(2000, show_frame, (index + 1) % len(frames))

    transfer_button.config(state="disabled")
    dialog.protocol("WM_DELETE_WINDOW", stop)
    tk.Button(dialog, text="Остановить передачу", command=stop).pack(pady=(11, 16))
    show_frame(0)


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
