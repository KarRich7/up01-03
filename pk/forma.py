from getpass import getuser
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
