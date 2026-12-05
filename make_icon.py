import math
import struct


def generate_ico_file(filename="app_icon.ico"):
    """Создает настоящий Windows .ico файл (32x32, 32-bit BGRA с прозрачностью) без сторонних библиотек."""
    w, h = 32, 32
    cx, cy = 15.5, 15.5

    def hex_to_bgra(hex_col, alpha=255):
        r = int(hex_col[1:3], 16)
        g = int(hex_col[3:5], 16)
        b = int(hex_col[5:7], 16)
        return bytes([b, g, r, alpha])

    # В формате ICO/BMP строки пикселей записываются снизу вверх (bottom-up)
    xor_Scanlines = bytearray()
    and_Mask = bytearray()

    for y in range(h - 1, -1, -1):
        and_row_bits = 0
        for x in range(w):
            dx = x - cx
            dy = y - cy
            dist = math.hypot(dx, dy)

            # За пределами круга делаем пиксели полностью прозрачными для красивого значка в Windows
            if dist > 15.2:
                xor_Scanlines.extend(b"\x00\x00\x00\x00")
                and_row_bits = (and_row_bits << 1) | 1
                continue

            and_row_bits = (and_row_bits << 1) | 0

            if dx + dy < 0:
                bg = "#1E69DE"
                sd = math.hypot(x - 10.5, y - 10.5)
                if sd <= 5.2:
                    col = "#FFD43B"
                elif sd <= 7.2:
                    col = "#F59F00"
                else:
                    col = bg
            else:
                bg = "#0F172A"
                md1 = math.hypot(x - 20.5, y - 20.5)
                md2 = math.hypot(x - 18.0, y - 18.0)
                if md1 <= 6.2 and md2 > 5.0:
                    col = "#F8FAFC"
                else:
                    col = bg

            if 13.8 <= dist <= 15.2:
                col = "#3B82F6" if (dx + dy < 0) else "#475569"

            xor_Scanlines.extend(hex_to_bgra(col, 255))

        # Маска прозрачности (32 бита = 4 байта на строку)
        and_Mask.extend(struct.pack(">I", and_row_bits))

    # Заголовок BITMAPINFOHEADER (40 байт, высота удвоена для XOR + AND масок)
    bmi_header = struct.pack(
        "<IIIHHIIIIII",
        40,             # biSize
        w,              # biWidth
        h * 2,          # biHeight (32 * 2 = 64)
        1,              # biPlanes
        32,             # biBitCount (BGRA)
        0,              # biCompression (BI_RGB)
        len(xor_Scanlines) + len(and_Mask),
        0, 0, 0, 0
    )

    image_data = bmi_header + xor_Scanlines + and_Mask

    # Заголовок ICONDIR (6 байт) + ICONDIRENTRY (16 байт)
    icondir = struct.pack("<HHH", 0, 1, 1)
    icondirentry = struct.pack(
        "<BBBBHHII",
        w,              # Ширина (32)
        h,              # Высота (32)
        0,              # Палитра (0 для 32-bit)
        0,              # Reserved
        1,              # Color planes
        32,             # Bits per pixel
        len(image_data),# Размер данных изображения
        6 + 16          # Смещение (22 байта от начала файла)
    )

    with open(filename, "wb") as f:
        f.write(icondir + icondirentry + image_data)

    print(f"Иконка успешно создана: {filename}")


if __name__ == "__main__":
    generate_ico_file()