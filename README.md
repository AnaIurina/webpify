# webpify

Compress images to WebP with SEO-friendly file names. One small Python script, works on any folder.

[English](#english) · [Русский](#русский)

## English

### What it does

- Converts PNG, JPEG, TIFF, BMP, GIF (first frame) and WebP to WebP.
- Never modifies the sources: results go to a `webp/` folder next to them.
- Downsizes to 1600 px on the longest side (never upscales). Quality 85 by default; lossless on request.
- Both sides of the result are always even.
- Keeps real transparency. A transparency channel that is fully opaque is dropped, which makes the file smaller.
- Keeps the colour profile (ICC) and applies the EXIF rotation. Strips other metadata, such as GPS coordinates.
- Converts CMYK to RGB.
- File names come from a names list, or from the original name: lowercase, hyphens, Cyrillic transliterated (`Страница 7.png` → `stranitsa-7.webp`).
- Checks everything before writing. If a listed file is missing, a name is invalid or two files would end up with one name, nothing is written.

### Install

Requires Python 3.8+ and [Pillow](https://pypi.org/project/Pillow/).

```sh
git clone https://github.com/AnaIurina/webpify.git ~/Tools/webpify
python3 -m pip install --user pillow
ln -s ~/Tools/webpify/webpify.py ~/.local/bin/webpify   # any folder on your PATH
```

### Usage

```sh
webpify photos/                     # whole folder (recursive) -> photos/webp/
webpify a.png b.jpg                 # single files -> webp/ next to them
webpify photos/ -o dist/img         # choose the output folder
webpify photos/ -q 90 --max 2400    # quality and size
webpify logos/ --lossless           # lossless, e.g. for logos and screenshots
webpify photos/ --white             # fill transparency with white
webpify products/ --trim            # crop a flat background around the subject
webpify --names names.tsv -n        # dry run: show the plan, write nothing
```

| Option | Default | Meaning |
|---|---|---|
| `-o DIR` | `webp/` next to the sources | Output folder |
| `-q N` | 85 | Lossy quality, 0–100 |
| `--lossless` | off | Lossless WebP for every file |
| `--max N` | 1600 | Longest side in px; `0` keeps the size |
| `--white` | off | Fill transparency with white instead of keeping it |
| `--trim [PCT]` | off | Crop a flat background (white, any solid colour or transparent) around the subject, keeping PCT % of its size as a margin (3 by default). Images without a flat background are left as they are. |
| `--names TSV` | — | SEO names and per-file options |
| `-n`, `--dry-run` | — | Show the plan, write nothing |

When a folder is searched, hidden folders and folders named `webp` are skipped, so earlier results are never picked up as sources.

### SEO names

A tab-separated file: source path, new name, optional options. Paths are relative to the TSV file. The `.webp` extension in the name is optional. Lines starting with `#` are comments.

```tsv
# source	name	options
shoot/IMG_0412.jpg	red-armchair-living-room
shoot/IMG_0413.jpg	red-armchair-side-view	trim
logo final.png	brand-logo	lossless alpha
export/hero.png	summer-sale-hero	white 3
```

| Per-file option | Meaning |
|---|---|
| `white` | Fill transparency with white for this file |
| `alpha` | Keep transparency even when `--white` is given |
| `lossless` | Lossless for this file |
| `trim`, `trim=N` | Crop a flat background, margin N % (default as in `--trim`) |
| `N`, `edge=N` | Cut N px from every edge, e.g. a semi-transparent border left by an export |

`webpify --names names.tsv` processes only the listed files. With folders as well (`webpify photos/ --names names.tsv`), files missing from the list keep their own names, transliterated.

### License

[MIT](LICENSE)

## Русский

### Что делает

- Переводит PNG, JPEG, TIFF, BMP, GIF (первый кадр) и WebP в WebP.
- Исходники не трогает: результат кладёт в папку `webp/` рядом с ними.
- Уменьшает до 1600 px по длинной стороне (не увеличивает). Качество по умолчанию 85, по запросу — без потерь.
- Стороны результата всегда чётные.
- Настоящую прозрачность сохраняет. Канал прозрачности, в котором нет ни одного прозрачного пикселя, убирает: файл становится легче.
- Сохраняет цветовой профиль (ICC) и поворот из EXIF. Остальные метаданные, например GPS-координаты, убирает.
- Переводит CMYK в RGB.
- Имена файлов берёт из списка имён или делает из исходного имени: строчные буквы, дефисы, кириллица латиницей (`Страница 7.png` → `stranitsa-7.webp`).
- Сначала всё проверяет, потом пишет. Если файла из списка нет, имя некорректное или у двух файлов выходит одно имя, не записывается ничего.

### Установка

Нужны Python 3.8+ и [Pillow](https://pypi.org/project/Pillow/).

```sh
git clone https://github.com/AnaIurina/webpify.git ~/Tools/webpify
python3 -m pip install --user pillow
ln -s ~/Tools/webpify/webpify.py ~/.local/bin/webpify   # любая папка из PATH
```

### Запуск

```sh
webpify photos/                     # вся папка с подпапками -> photos/webp/
webpify a.png b.jpg                 # отдельные файлы -> webp/ рядом с ними
webpify photos/ -o dist/img         # своя папка для результата
webpify photos/ -q 90 --max 2400    # качество и размер
webpify logos/ --lossless           # без потерь, например логотипы и скриншоты
webpify photos/ --white             # залить прозрачность белым
webpify products/ --trim            # обрезать однотонный фон вокруг предмета
webpify --names names.tsv -n        # пробный прогон: показать план, ничего не писать
```

| Параметр | По умолчанию | Что значит |
|---|---|---|
| `-o DIR` | `webp/` рядом с исходниками | Папка для результата |
| `-q N` | 85 | Качество сжатия с потерями, 0–100 |
| `--lossless` | выкл. | Без потерь для всех файлов |
| `--max N` | 1600 | Длинная сторона в px; `0` — не уменьшать |
| `--white` | выкл. | Заливать прозрачность белым вместо того, чтобы сохранять |
| `--trim [PCT]` | выкл. | Обрезать однотонный фон (белый, любой сплошной цвет или прозрачный) вокруг предмета, оставив поле PCT % от его размера (по умолчанию 3). Картинки без однотонного фона не трогаются. |
| `--names TSV` | — | SEO-имена и настройки отдельных файлов |
| `-n`, `--dry-run` | — | Показать план, ничего не писать |

При обходе папки скрытые папки и папки с именем `webp` пропускаются, поэтому прошлые результаты не попадают в исходники.

### SEO-имена

Файл с колонками через табуляцию: путь к исходнику, новое имя, необязательные настройки. Пути — относительно самого TSV-файла. Расширение `.webp` в имени можно не писать. Строки, начинающиеся с `#`, — комментарии.

```tsv
# source	name	options
shoot/IMG_0412.jpg	red-armchair-living-room
shoot/IMG_0413.jpg	red-armchair-side-view	trim
logo final.png	brand-logo	lossless alpha
export/hero.png	summer-sale-hero	white 3
```

| Настройка файла | Что значит |
|---|---|
| `white` | Залить прозрачность белым у этого файла |
| `alpha` | Сохранить прозрачность, даже если указан `--white` |
| `lossless` | Без потерь для этого файла |
| `trim`, `trim=N` | Обрезать однотонный фон, поле N % (по умолчанию как у `--trim`) |
| `N`, `edge=N` | Срезать N px с каждого края, например полупрозрачную рамку от экспорта |

`webpify --names names.tsv` обрабатывает только файлы из списка. Если указать ещё и папки (`webpify photos/ --names names.tsv`), файлы, которых нет в списке, получают своё имя латиницей.

### Лицензия

[MIT](LICENSE)
