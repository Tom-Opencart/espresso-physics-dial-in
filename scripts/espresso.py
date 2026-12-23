import argparse
import csv
import math
import os
import re
import statistics
import sys
from pathlib import Path

SALTS = {
    "khco3": {"kh": 0.499},
    "nahco3": {"kh": 0.595, "na": 0.274},
    "mgso4": {"gh": 0.406, "so4": 0.390},
    "mgcl2": {"gh": 0.492, "cl": 0.349},
    "cacl2": {"gh": 0.679, "cl": 0.482},
}
SALT_NAMES = {
    "khco3": "KHCO3",
    "nahco3": "NaHCO3",
    "mgso4": "MgSO4·7H2O",
    "mgcl2": "MgCl2·6H2O",
    "cacl2": "CaCl2·2H2O",
}


def positive(text):
    value = float(text.replace(",", "."))
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("нужно число больше нуля")
    return value


def non_negative(text):
    value = float(text.replace(",", "."))
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError("нужно число не меньше нуля")
    return value


def number(text):
    value = float(text.replace(",", "."))
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError("нужно конечное число")
    return value


def extraction_yield(dose, beverage, tds):
    return tds * beverage / dose


def flow_for_diameter(flow, from_mm, to_mm):
    return flow * (to_mm / from_mm) ** 2


def puck_resistance(bar, flow):
    return math.sqrt(bar) / flow


def freeze_factor(room, freezer):
    return 2 ** ((room - freezer) / 10)


def mix_water(amounts):
    total = {"kh": 0.0, "gh": 0.0, "cl": 0.0, "so4": 0.0, "na": 0.0}
    for salt, milligrams in amounts.items():
        for key, factor in SALTS[salt].items():
            total[key] += milligrams * factor
    return total


def check_water(ph=None, kh=None, gh=None, cl=None, so4=None, lsi=None, ccpp=None, place="home"):
    problems, unknown = [], []
    if ph is None:
        unknown.append("pH")
    elif not 5 <= ph <= 9:
        problems.append("pH вне 5–9: риск коррозии")
    if kh is None:
        unknown.append("KH")
    elif round(kh) < 40:
        problems.append("KH ниже 40 ppm: pH нестабилен, риск коррозии")
    if cl is not None and so4 is not None:
        if cl + so4 >= 20:
            problems.append("хлориды и сульфаты вместе от 20 мг/л: риск точечной коррозии")
    else:
        unknown.append("хлориды и сульфаты")
        if (cl or 0) + (so4 or 0) >= 20:
            problems.append("хлориды или сульфаты уже от 20 мг/л: риск точечной коррозии")
        if gh is None:
            unknown.append("GH")
        elif gh >= 85:
            problems.append("GH от 85 ppm при неизвестных ионах: нужен полный анализ")
    ccpp_limit, lsi_limit = (15, 0.5) if place == "cafe" else (40, 0.9)
    if ccpp is not None:
        if ccpp >= ccpp_limit:
            problems.append(f"CCPP от {ccpp_limit} мг/л: сильная накипь")
    elif lsi is not None:
        if lsi >= lsi_limit:
            problems.append(f"LSI от {lsi_limit}: склонность к накипи")
    elif gh != 0:
        unknown.append("CCPP или LSI (риск накипи не оценён)")
    return problems, unknown


def t_cdf(t, df):
    if t == 0:
        return 0.5
    steps = 4000
    upper = math.atan(abs(t) / math.sqrt(df))
    width = upper / steps
    total = 1 + math.cos(upper) ** (df - 1)
    for i in range(1, steps):
        total += (4 if i % 2 else 2) * math.cos(i * width) ** (df - 1)
    log_scale = math.lgamma((df + 1) / 2) - math.lgamma(df / 2) - 0.5 * math.log(math.pi)
    area = math.exp(log_scale) * total * width / 3
    return 0.5 + math.copysign(area, t)


def t_critical(df):
    low, high = 0.0, 1000.0
    for _ in range(60):
        middle = (low + high) / 2
        if t_cdf(middle, df) < 0.975:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def compare_groups(first, second):
    if len(first) < 2 or len(second) < 2:
        raise ValueError("нужно минимум два шота в каждой группе")
    a = statistics.variance(first) / len(first)
    b = statistics.variance(second) / len(second)
    difference = statistics.mean(second) - statistics.mean(first)
    if a + b == 0:
        return difference, None, None
    df = (a + b) ** 2 / (a ** 2 / (len(first) - 1) + b ** 2 / (len(second) - 1))
    margin = t_critical(df) * math.sqrt(a + b)
    return difference, difference - margin, difference + margin


def read_groups(path, group, value):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        header = handle.readline()
        delimiter = ";" if header.count(";") > header.count(",") else ","
        handle.seek(0)
        reader = csv.DictReader(handle, delimiter=delimiter)
        names = reader.fieldnames or []
        for column in (group, value):
            if column not in names:
                raise ValueError(f"нет столбца «{column}», есть: {', '.join(names)}")
        groups = {}
        for line, row in enumerate(reader, 2):
            raw = (row[value] or "").strip()
            if not raw:
                raise ValueError(f"строка {line}: пустое значение")
            try:
                parsed = number(raw)
            except (ValueError, argparse.ArgumentTypeError):
                raise ValueError(f"строка {line}: «{raw}» не число") from None
            groups.setdefault((row[group] or "").strip(), []).append(parsed)
    if len(groups) != 2:
        raise ValueError(f"нужны ровно две группы, найдено: {len(groups)}")
    return groups


def book_path():
    custom = os.environ.get("ESPRESSO_BOOK_TXT")
    if custom:
        return Path(custom) if Path(custom).is_file() else None
    for root in sorted(Path.home().glob("Мой диск*")):
        path = root / "Физика эспрессо — части" / "Физика эспрессо — весь текст.txt"
        if path.is_file():
            return path
    return None


def find_in_book(text, query, limit):
    words = [word.casefold() for word in query.split()]
    found = []
    for page, body in re.findall(r"--- PDF-страница (\d+) ---\n(.*?)(?=--- PDF-страница |\Z)", text, re.S):
        flat = re.sub(r"\s+", " ", body)
        low = flat.casefold()
        if words and all(word in low for word in words):
            score = sum(low.count(word) for word in words)
            at = low.find(" ".join(words))
            if at < 0:
                at = low.find(words[0])
            found.append((score, int(page), flat[max(0, at - 120):at + 180].strip()))
    found.sort(key=lambda item: (-item[0], item[1]))
    return found[:limit]


def build_parser():
    parser = argparse.ArgumentParser(description="Расчёты для эспрессо")
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("ey", help="выход экстракции")
    p.add_argument("--dose", type=positive, required=True)
    p.add_argument("--bev", type=positive, required=True)
    p.add_argument("--tds", type=positive, required=True)
    p = commands.add_parser("yield", help="масса напитка по соотношению")
    p.add_argument("--dose", type=positive, required=True)
    p.add_argument("--ratio", type=positive, required=True)
    p = commands.add_parser("flow", help="расход при другом диаметре рабочей зоны")
    p.add_argument("--from-mm", type=positive, required=True)
    p.add_argument("--to-mm", type=positive, required=True)
    p.add_argument("--flow", type=positive, required=True)
    p = commands.add_parser("resistance", help="условное сопротивление таблетки")
    p.add_argument("--bar", type=positive, required=True)
    p.add_argument("--flow", type=positive, required=True)
    p = commands.add_parser("mix", help="вода из дистиллята и солей, мг/л")
    for salt in SALTS:
        p.add_argument(f"--{salt}", type=non_negative, default=0.0)
    p = commands.add_parser("water", help="проверка воды для машины")
    for name in ("ph", "kh", "gh", "cl", "so4"):
        p.add_argument(f"--{name}", type=non_negative)
    p.add_argument("--lsi", type=number)
    p.add_argument("--ccpp", type=number)
    p.add_argument("--place", choices=("home", "cafe"), default="home")
    p = commands.add_parser("freeze", help="во сколько раз дольше хранится зерно")
    p.add_argument("--room", type=number, default=22.0)
    p.add_argument("--freezer", type=number, default=-18.0)
    p = commands.add_parser("compare", help="сравнение двух серий шотов")
    p.add_argument("file")
    p.add_argument("--group", required=True)
    p.add_argument("--value", required=True)
    p = commands.add_parser("find", help="поиск по тексту книги")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=5)
    return parser


def run(args):
    if args.command == "ey":
        value = extraction_yield(args.dose, args.bev, args.tds)
        print(f"Экстракция {value:.1f} %, соотношение 1:{args.bev / args.dose:.2f}")
        if value > 32:
            print("Выше растворимой доли зерна (28–32 %): проверь измерения.")
    elif args.command == "yield":
        print(f"Масса напитка {args.dose * args.ratio:.1f} г")
    elif args.command == "flow":
        value = flow_for_diameter(args.flow, args.from_mm, args.to_mm)
        print(f"Расход {value:.2f} (в {value / args.flow:.2f} раза), та же скорость на площадь")
    elif args.command == "resistance":
        print(f"Сопротивление {puck_resistance(args.bar, args.flow):.2f} бар^0,5·с/мл")
    elif args.command == "mix":
        amounts = {salt: getattr(args, salt) for salt in SALTS if getattr(args, salt)}
        if not amounts:
            raise ValueError("укажи хотя бы одну соль")
        total = mix_water(amounts)
        print("На литр дистиллята: " + ", ".join(f"{SALT_NAMES[s]} {v:g} мг" for s, v in amounts.items()))
        print(f"KH {total['kh']:.0f} ppm, GH {total['gh']:.0f} ppm, хлориды {total['cl']:.1f}, "
              f"сульфаты {total['so4']:.1f}, натрий {total['na']:.1f} мг/л")
        problems, unknown = check_water(kh=total["kh"], gh=total["gh"], cl=total["cl"], so4=total["so4"])
        report(problems, unknown)
    elif args.command == "water":
        report(*check_water(args.ph, args.kh, args.gh, args.cl, args.so4, args.lsi, args.ccpp, args.place))
    elif args.command == "freeze":
        print(f"Примерно в {freeze_factor(args.room, args.freezer):.0f} раз дольше (оценка по модели)")
    elif args.command == "compare":
        groups = read_groups(args.file, args.group, args.value)
        for name, values in groups.items():
            spread = f"{statistics.stdev(values):.2f}" if len(values) > 1 else "—"
            print(f"{name}: n={len(values)}, среднее {statistics.mean(values):.2f}, разброс {spread}")
        (first_name, first), (second_name, second) = groups.items()
        difference, low, high = compare_groups(first, second)
        print(f"Разница «{second_name}» − «{first_name}»: {difference:+.2f}")
        if low is None:
            print("Разброса нет, интервал не рассчитать: проверь точность записи.")
        else:
            verdict = "разница не доказана" if low <= 0 <= high else "разница статистически значима"
            print(f"95 % интервал: {low:+.2f} … {high:+.2f} — {verdict}")
        if min(len(first), len(second)) < 5:
            print("Шотов мало: для вывода нужно хотя бы 5 на вариант.")
    elif args.command == "find":
        path = book_path()
        if path is None:
            raise ValueError("текст книги не найден; задай ESPRESSO_BOOK_TXT")
        found = find_in_book(path.read_text(encoding="utf-8-sig"), args.query, max(1, args.limit))
        if not found:
            print("Не найдено. Попробуй одно слово или основу слова.")
        for _, page, snippet in found:
            print(f"[с. {page}] …{snippet}…")


def report(problems, unknown):
    if problems:
        print("Проблемы:")
        for item in problems:
            print(f"- {item}")
    else:
        print("По указанным данным нарушений границ нет.")
    if unknown:
        print("Не проверено: " + ", ".join(unknown))
    print("Требования производителя машины важнее.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args()
    try:
        run(args)
    except (ValueError, OSError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
