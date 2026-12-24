from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path
import re
import sys

from spravochnik import REFERENCE


PROGRAM_PATH = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve()
HISTORY_PATH = PROGRAM_PATH.with_name("Высотин_03_история.txt")
JOURNAL_PATH = PROGRAM_PATH.with_name("Высотин_03_журнал.txt")
OLD_EMPTY_EMPLOYEE = re.compile(r"^(\d{2}:\d{2}), [ \t]*, ")


journal = logging.Logger("contour", level=logging.INFO)
journal_file = logging.FileHandler(JOURNAL_PATH, mode="a", encoding="utf-8", delay=True)
journal_file.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
journal.addHandler(journal_file)


@dataclass(frozen=True)
class RequestResult:
    message: str
    history_line: str | None = None
    status: str | None = None


def clean_line(value):
    return " ".join(value.splitlines())


def request_prefix(employee):
    timestamp = datetime.now().strftime("%H:%M")
    employee = clean_line(employee).strip()
    return f"{timestamp}, {employee}" if employee else timestamp


def build_history(work, volume, mark, employee, result):
    return f"{request_prefix(employee)}, {work}, {volume}, {mark} — {result}"


def inputAccepted(work, volume, mark):
    rates = REFERENCE["rates"]
    if (
        work not in rates
        or volume is None
        or volume <= 0
        or mark not in ("обычно", "высотные")
    ):
        return False

    # Проверяем, что итог можно вывести десятичным числом.
    limit = sys.get_int_max_str_digits() if hasattr(sys, "get_int_max_str_digits") else 0
    rate = abs(rates[work])
    multiplier = abs(REFERENCE["height_multiplier"]) if mark == "высотные" else 1
    bit_bound = volume.bit_length() + rate.bit_length() + multiplier.bit_length()
    if not limit or not rate or not multiplier or bit_bound <= limit:
        return True
    maximum_volume = (10 ** limit - 1) // rate // multiplier
    return volume <= maximum_volume


def priceOfWork(work):
    return REFERENCE["rates"][work]


def isHigh(mark):
    return mark == "высотные"


def doubleRate(rate):
    return rate * REFERENCE["height_multiplier"]


def lineTotal(volume, rate):
    return volume * rate


def write_journal(level, message):
    try:
        journal.log(level, message)
    except OSError:
        return "Не удалось записать журнал"
    return None


def calculate_request(work, raw_volume, mark, employee):
    try:
        volume = int(raw_volume)
    except ValueError:
        volume = None

    history_fields = tuple(clean_line(field) for field in (work, raw_volume, mark, employee))
    if not inputAccepted(work, volume, mark):
        result = "Ввод не принят"
        rejected_line = build_history(*history_fields, result)
        return RequestResult(result, status=write_journal(logging.ERROR, rejected_line))

    rate = priceOfWork(work)
    if isHigh(mark):
        rate = doubleRate(rate)
    result = f"Строка сметы: {lineTotal(volume, rate)}"
    history_line = build_history(*history_fields, result)

    try:
        with HISTORY_PATH.open("a", encoding="utf-8") as file:
            file.write(history_line + "\n")
    except OSError:
        return RequestResult(result, status="Не удалось сохранить историю")
    return RequestResult(result, history_line, write_journal(logging.INFO, history_line))


def load_history():
    try:
        lines = HISTORY_PATH.read_text(encoding="utf-8").splitlines()
        # Отображаем записи предыдущей версии без пустого поля сотрудника.
        return [OLD_EMPTY_EMPLOYEE.sub(r"\1, ", line, count=1) for line in lines], None
    except FileNotFoundError:
        return [], None
    except (OSError, UnicodeError):
        return [], "Не удалось открыть историю"


def clear_history(employee):
    try:
        HISTORY_PATH.write_text("", encoding="utf-8")
    except OSError:
        return False, "Не удалось очистить историю"

    status = write_journal(logging.INFO, f"{request_prefix(employee)} — История очищена")
    return True, status


def transfer_frames():
    """Один цикл передачи. Снимок файлов не меняется до остановки."""
    records = []
    for source, path in (("history", HISTORY_PATH), ("journal", JOURNAL_PATH)):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            continue
        records.extend((source, line) for line in lines if line)

    count = len(records)
    yield "Начало", {"type": "start", "total": count}
    for number, (source, text) in enumerate(records, start=1):
        yield f"Кусок {number} из {count}", {
            "type": "part", "index": number, "total": count, "source": source, "text": text
        }
    yield "Конец", {"type": "end", "total": count}
