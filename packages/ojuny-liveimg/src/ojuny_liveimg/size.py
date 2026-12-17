from dataclasses import dataclass

GIB = 1024**3
MIB = 1024**2
ESP_SIZE = 4 * GIB
EF02_SIZE = 1 * MIB
MIN_TOTAL = 16 * GIB
ROOT_FLOOR = 8 * GIB
HOME_FLOOR = 2 * GIB

UNITS = {
    "": 1,
    "K": 1024,
    "M": 1024**2,
    "G": 1024**3,
    "T": 1024**4,
    "P": 1024**5,
}


class SizeError(ValueError):
    pass


def parse_size(value) -> int:
    if isinstance(value, int):
        return value
    text = str(value).strip().upper()
    if not text:
        raise SizeError("empty size")
    unit = ""
    if text[-1] in UNITS:
        unit = text[-1]
        text = text[:-1]
    if not text.isdigit():
        raise SizeError(f"invalid size: {value}")
    return int(text) * UNITS[unit]


def format_gib(value: int) -> str:
    return f"{(value + GIB - 1) // GIB}G"


def format_size(value: int) -> str:
    for unit, factor in (("G", GIB), ("M", MIB), ("K", 1024)):
        if value % factor == 0:
            return f"{value // factor}{unit}"
    return str(value)


@dataclass(frozen=True)
class Layout:
    total: int
    root: int
    home: int
    esp: int = ESP_SIZE
    ef02: int = EF02_SIZE
    home_partition: int = 4

    @property
    def image_size(self) -> int:
        return self.root + self.esp + self.ef02

    @property
    def image_size_gib(self) -> str:
        return format_gib(self.image_size)

    @property
    def required_size(self) -> int:
        image_file = parse_size(format_gib(self.image_size))
        return max(image_file, self.image_size + self.home)

    def settings(self) -> dict:
        return {
            "size": format_gib(self.total),
            "rootSize": format_gib(self.root),
            "homeSize": format_gib(self.home),
            "espSize": format_size(self.esp),
            "ef02Size": format_size(self.ef02),
            "imageSize": format_gib(self.image_size),
        }


def compute_layout(size=None, root_size=None, home_size=None) -> Layout:
    if size is None:
        if root_size is None or home_size is None:
            raise SizeError("--size or both --root-size and --home-size are required")
        total = parse_size(root_size) + parse_size(home_size) + ESP_SIZE + EF02_SIZE
    else:
        total = parse_size(size)
        if total < MIN_TOTAL:
            raise SizeError(f"--size must be at least {format_gib(MIN_TOTAL)}")
        usable = total - ESP_SIZE - EF02_SIZE
        if root_size is not None and home_size is not None:
            root = parse_size(root_size)
            home = parse_size(home_size)
            if root + home > usable:
                raise SizeError("--root-size and --home-size exceed --size")
        elif root_size is not None:
            root = parse_size(root_size)
            home = usable - root
        elif home_size is not None:
            home = usable - parse_size(home_size)
        else:
            root = max(ROOT_FLOOR, usable // 2)
            root = parse_size(format_gib(root))
            home = usable - root

    if root < ROOT_FLOOR:
        raise SizeError(f"--root-size must be at least {format_gib(ROOT_FLOOR)}")
    if home < HOME_FLOOR:
        raise SizeError(f"--home-size must be at least {format_gib(HOME_FLOOR)}")
    if total < ESP_SIZE + EF02_SIZE + root + home:
        raise SizeError("the selected sizes exceed --size")
    return Layout(total=total, root=root, home=home)
